#include "detect/ItemNamedDetector.h"

#include "deliver/OwnDelivery.h"
#include "state/DeliveredCopies.h"

namespace detect
{
	namespace
	{
		constexpr std::uint32_t kPlayerRefID = 0x00000014;

		// Calls a_fn(name, uniqueID) for every inventory copy of the player (or only copies of one base form).
		// Reads the inventory under its read lock.
		template <class F>
		void ForEachCopy(RE::PlayerCharacter* a_player, std::uint32_t a_baseFormID, F&& a_fn)
		{
			auto* list = a_player ? a_player->inventoryList : nullptr;
			if (!list) {
				return;
			}
			RE::BSAutoReadLock lock(list->rwLock);
			list->ForEachStack(
				[&](RE::BGSInventoryItem& a_item) {
					return a_item.object && (a_baseFormID == 0 || a_item.object->GetFormID() == a_baseFormID);
				},
				[&](RE::BGSInventoryItem& a_item, RE::BGSInventoryItem::Stack& a_stack) {
					auto*        extra = a_stack.extra.get();
					const auto*  uid = extra ? extra->GetByType<RE::ExtraUniqueID>() : nullptr;
					const char*  name = a_item.GetDisplayFullName(extra);
					a_fn(std::string_view(name ? name : ""), uid ? uid->uniqueID : std::uint16_t{ 0 });
					return true;
				});
		}
	}

	bool ItemNamedDetector::AddRow(const generated::CheckRow& a_row)
	{
		if (a_row.text.empty()) {
			REX::WARN("Check {}: item_named without a name, skipped", a_row.key);
			return false;
		}
		m_keysByName[std::string(a_row.text)].push_back(a_row.key);
		return true;
	}

	void ItemNamedDetector::Start()
	{
		if (m_keysByName.empty()) {
			return;
		}
		if (auto* source = RE::TESContainerChangedEvent::GetEventSource()) {
			source->RegisterSink(this);
			REX::INFO("ItemNamed: watching {} item name(s)", m_keysByName.size());
		}
	}

	void ItemNamedDetector::OnGameLoaded()
	{
		m_inGame = true;
		if (m_keysByName.empty()) {
			return;
		}
		F4SE::GetTaskInterface()->AddTask([this] {
			auto* player = RE::PlayerCharacter::GetSingleton();
			if (!player || !m_inGame) {
				return;
			}
			std::size_t found = 0;
			ForEachCopy(player, 0, [&](std::string_view a_name, std::uint16_t a_uid) {
				const auto it = m_keysByName.find(std::string(a_name));
				if (it == m_keysByName.end()) {
					return;
				}
				for (const auto key : it->second) {
					if (!state::DeliveredCopies::Contains(key, a_uid)) {
						emit(key);
						++found;
					}
				}
			});
			REX::INFO("ItemNamed: catch-up scan found {} listed item(s)", found);
		});
	}

	RE::BSEventNotifyControl ItemNamedDetector::ProcessEvent(const RE::TESContainerChangedEvent& a_event, RE::BSTEventSource<RE::TESContainerChangedEvent>*)
	{
		if (m_inGame && a_event.newContainerFormID == kPlayerRefID && a_event.itemCount > 0) {
			const auto base = a_event.baseObjectFormID;
			const auto uid = a_event.uniqueID;
			// Read the copy on a game task: the inventory may not show it yet while the event is sent.
			F4SE::GetTaskInterface()->AddTask([this, base, uid] { Check(base, uid); });
		}
		return RE::BSEventNotifyControl::kContinue;
	}

	void ItemNamedDetector::Check(std::uint32_t a_baseFormID, std::uint16_t a_uniqueID)
	{
		auto* player = RE::PlayerCharacter::GetSingleton();
		if (!player || !m_inGame) {
			return;
		}
		ForEachCopy(player, a_baseFormID, [&](std::string_view a_name, std::uint16_t a_uid) {
			if (a_uid != a_uniqueID) {
				return;
			}
			const auto it = m_keysByName.find(std::string(a_name));
			if (it == m_keysByName.end()) {
				return;
			}
			if (deliver::OwnDelivery::ConsumeNamed(a_name)) {
				for (const auto key : it->second) {
					state::DeliveredCopies::Add(key, a_uid);
				}
				REX::INFO("ItemNamed: delivered {} has unique ID {}", a_name, a_uid);
				return;
			}
			for (const auto key : it->second) {
				if (state::DeliveredCopies::Contains(key, a_uid)) {
					REX::INFO("ItemNamed: {} is a delivered copy (unique ID {}); no check", a_name, a_uid);
					return;
				}
			}
			for (const auto key : it->second) {
				emit(key);
			}
		});
	}
}
