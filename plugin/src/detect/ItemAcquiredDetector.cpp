#include "detect/ItemAcquiredDetector.h"

#include "deliver/OwnDelivery.h"
#include "generated/Items.gen.h"
#include "state/DeliveredCopies.h"
#include "state/Pickups.h"

namespace detect
{
	namespace
	{
		constexpr std::uint32_t kPlayerRefID = 0x00000014;  // the player's reference; fixed in every game

		// True if an item row gives this check's form to the player (a received bobblehead).
		bool GivenByAP(std::string_view a_checkKey)
		{
			for (const auto& item : generated::kItems) {
				if (item.link == a_checkKey && item.count > 0) {
					return true;
				}
			}
			return false;
		}
	}

	bool ItemAcquiredDetector::AddRow(const generated::CheckRow& a_row)
	{
		auto* dataHandler = RE::TESDataHandler::GetSingleton();
		auto* form = dataHandler ? dataHandler->LookupForm(a_row.localId, a_row.plugin) : nullptr;
		if (!form || !form->IsBoundObject()) {
			REX::WARN("Check {}: item {}:0x{:06X} ({}) not found or not an inventory object, skipped",
				a_row.key, a_row.plugin, a_row.localId, a_row.edid);
			return false;
		}
		// TESBoundObject derives from TESForm through single inheritance, so a static_cast is safe here.
		auto& entry = m_byFormID[form->GetFormID()];
		entry.object = static_cast<RE::TESBoundObject*>(form);
		entry.keys.push_back(a_row.key);
		entry.givenByAP = entry.givenByAP || GivenByAP(a_row.key);
		return true;
	}

	void ItemAcquiredDetector::Start()
	{
		if (m_byFormID.empty()) {
			return;
		}
		auto* source = RE::TESContainerChangedEvent::GetEventSource();
		if (!source) {
			REX::ERROR("ItemAcquired: container-changed event source not found; item checks are disabled");
			return;
		}
		source->RegisterSink(this);
		REX::INFO("ItemAcquired: watching {} item forms", m_byFormID.size());
	}

	void ItemAcquiredDetector::OnGameLoaded()
	{
		m_inGame = true;
		if (m_byFormID.empty()) {
			return;
		}
		// Catch-up reads the inventory, so it runs as a game task.
		F4SE::GetTaskInterface()->AddTask([this] {
			auto* player = RE::PlayerCharacter::GetSingleton();
			if (!player || !m_inGame) {
				return;
			}
			std::size_t held = 0;
			for (const auto& [formID, entry] : m_byFormID) {
				// A held copy may be one the DLL delivered, so it proves nothing.
				if (!entry.givenByAP && player->GetInventoryObjectCount(entry.object) > 0) {
					++held;
					for (const auto key : entry.keys) {
						emit(key);
					}
				}
			}
			REX::INFO("ItemAcquired: catch-up scan, player holds {} of {} listed items", held, m_byFormID.size());
		});
	}

	RE::BSEventNotifyControl ItemAcquiredDetector::ProcessEvent(const RE::TESContainerChangedEvent& a_event, RE::BSTEventSource<RE::TESContainerChangedEvent>*)
	{
		// Only reads the event's own fields, so no game task is needed here.
		if (m_inGame && a_event.newContainerFormID == kPlayerRefID && a_event.itemCount > 0) {
			if (const auto it = m_byFormID.find(a_event.baseObjectFormID); it != m_byFormID.end()) {
				const auto& entry = it->second;
				if (deliver::OwnDelivery::Consume(a_event.baseObjectFormID, a_event.itemCount)) {
					// The DLL delivered it: not a pickup. Remember the copy by its unique ID.
					for (const auto key : entry.keys) {
						state::DeliveredCopies::Add(key, a_event.uniqueID);
					}
					REX::INFO("ItemAcquired: delivered copy of 0x{:08X} has unique ID {}", a_event.baseObjectFormID, a_event.uniqueID);
					return RE::BSEventNotifyControl::kContinue;
				}
				bool copy = false;
				for (const auto key : entry.keys) {
					copy = copy || (entry.givenByAP && state::DeliveredCopies::Contains(key, a_event.uniqueID));
				}
				for (const auto key : entry.keys) {
					state::Pickups::Notify(key);  // every pickup, copy or not: the game's script may add a bonus
					if (!copy) {
						emit(key);
					}
				}
				if (copy) {
					REX::INFO("ItemAcquired: 0x{:08X} is a delivered copy (unique ID {}); no check", a_event.baseObjectFormID, a_event.uniqueID);
				}
			}
		}
		return RE::BSEventNotifyControl::kContinue;  // let other listeners see the event too
	}
}
