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

	// Diagnostic (6g): every copy of the arrived base form, if any copy has a listed name. Shows what tells a
	// delivered copy from the original: unique ID, the ID's baseID, and the copy's extra data types.
	void ItemNamedDetector::LogCopies(RE::PlayerCharacter* a_player, std::uint32_t a_baseFormID, std::uint16_t a_eventUniqueID) const
	{
		auto* list = a_player->inventoryList;
		if (!list) {
			return;
		}
		RE::BSAutoReadLock lock(list->rwLock);
		bool listed = false;
		std::vector<std::string> lines;
		list->ForEachStack(
			[&](RE::BGSInventoryItem& a_item) { return a_item.object && a_item.object->GetFormID() == a_baseFormID; },
			[&](RE::BGSInventoryItem& a_item, RE::BGSInventoryItem::Stack& a_stack) {
				auto*       extra = a_stack.extra.get();
				const auto* uid = extra ? extra->GetByType<RE::ExtraUniqueID>() : nullptr;
				const char* name = a_item.GetDisplayFullName(extra);
				listed = listed || (name && m_keysByName.contains(name));
				std::string types;
				for (std::uint32_t t = 0; extra && t < 0xFF; ++t) {
					if (extra->HasType(static_cast<RE::EXTRA_DATA_TYPE>(t))) {
						types += std::format("{:02X} ", t);
					}
				}
				lines.push_back(std::format("'{}' count {} uniqueID {} baseID 0x{:08X} extra [{}]", name ? name : "",
					a_stack.GetCount(), uid ? uid->uniqueID : 0, uid ? uid->baseID : 0, types));
				return true;
			});
		if (!listed) {
			return;
		}
		REX::INFO("ItemNamed: arrival base 0x{:08X} event uniqueID {} ({}); copies:", a_baseFormID, a_eventUniqueID, m_lastEvent);
		for (const auto& line : lines) {
			REX::INFO("ItemNamed:   {}", line);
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
			REX::DEBUG("ItemNamed: event base 0x{:08X} from 0x{:08X} ref 0x{:08X} uniqueID {}", base, a_event.oldContainerFormID,
				a_event.referenceFormID, uid);
			m_lastEvent = std::format("from 0x{:08X} ref 0x{:08X}", a_event.oldContainerFormID, a_event.referenceFormID);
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
		LogCopies(player, a_baseFormID, a_uniqueID);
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
