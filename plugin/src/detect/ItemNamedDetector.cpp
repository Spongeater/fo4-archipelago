#include "detect/ItemNamedDetector.h"

#include "state/CheckQueue.h"
#include "state/Unlocks.h"

namespace detect
{
	namespace
	{
		constexpr std::uint32_t kPlayerRefID = 0x00000014;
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
		if (!m_keysByName.empty()) {
			F4SE::GetTaskInterface()->AddTask([this] { Count(0); });
		}
	}

	RE::BSEventNotifyControl ItemNamedDetector::ProcessEvent(const RE::TESContainerChangedEvent& a_event, RE::BSTEventSource<RE::TESContainerChangedEvent>*)
	{
		if (m_inGame && a_event.newContainerFormID == kPlayerRefID && a_event.itemCount > 0) {
			const auto base = a_event.baseObjectFormID;
			// Count on a game task: the inventory may not show the new copy yet while the event is sent.
			F4SE::GetTaskInterface()->AddTask([this, base] { Count(base); });
		}
		return RE::BSEventNotifyControl::kContinue;
	}

	void ItemNamedDetector::Count(std::uint32_t a_baseFormID)
	{
		auto* player = RE::PlayerCharacter::GetSingleton();
		auto* list = player ? player->inventoryList : nullptr;
		if (!list || !m_inGame) {
			return;
		}
		// Copies held per listed name (only of the arrived base form, or of everything for the catch-up scan).
		std::unordered_map<std::string_view, std::uint32_t> held;
		{
			RE::BSAutoReadLock lock(list->rwLock);
			list->ForEachStack(
				[&](RE::BGSInventoryItem& a_item) {
					return a_item.object && (a_baseFormID == 0 || a_item.object->GetFormID() == a_baseFormID);
				},
				[&](RE::BGSInventoryItem& a_item, RE::BGSInventoryItem::Stack& a_stack) {
					const char* name = a_item.GetDisplayFullName(a_stack.extra.get());
					if (name) {
						if (const auto it = m_keysByName.find(name); it != m_keysByName.end()) {
							held[it->first] += a_stack.GetCount();  // it->first: the map's own string outlives this scan
						}
					}
					return true;
				});
		}
		for (const auto& [name, count] : held) {
			for (const auto key : m_keysByName.find(std::string(name))->second) {
				const auto delivered = state::Unlocks::Count(key);
				if (count > delivered) {
					if (!state::CheckQueue::Contains(key)) {
						REX::INFO("ItemNamed: {} held {}, delivered {}: an original", name, count, delivered);
					}
					emit(key);
				}
			}
		}
	}
}
