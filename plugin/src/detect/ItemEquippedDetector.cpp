#include "detect/ItemEquippedDetector.h"

namespace detect
{
	namespace
	{
		constexpr int kEventsToLog = 10;  // first player equip events after each load, to see what playing a holotape sends
	}

	bool ItemEquippedDetector::AddRow(const generated::CheckRow& a_row)
	{
		auto* dataHandler = RE::TESDataHandler::GetSingleton();
		auto* form = dataHandler ? dataHandler->LookupForm(a_row.localId, a_row.plugin) : nullptr;
		if (!form) {
			REX::WARN("Check {}: form {}:0x{:06X} ({}) not found, skipped", a_row.key, a_row.plugin, a_row.localId, a_row.edid);
			return false;
		}
		m_byFormID[form->GetFormID()].push_back(a_row.key);
		return true;
	}

	void ItemEquippedDetector::Start()
	{
		if (m_byFormID.empty()) {
			return;
		}
		auto* source = RE::TESEquipEvent::GetEventSource();
		if (!source) {
			REX::ERROR("ItemEquipped: equip event source not found; equip checks are disabled");
			return;
		}
		source->RegisterSink(this);
		REX::INFO("ItemEquipped: watching {} forms", m_byFormID.size());
	}

	RE::BSEventNotifyControl ItemEquippedDetector::ProcessEvent(const RE::TESEquipEvent& a_event, RE::BSTEventSource<RE::TESEquipEvent>*)
	{
		if (!m_inGame || !a_event.actor || !a_event.actor->IsPlayerRef()) {
			return RE::BSEventNotifyControl::kContinue;
		}
		if (m_eventsLogged.fetch_add(1) < kEventsToLog) {
			REX::INFO("ItemEquipped: player {} 0x{:08X}", a_event.equipped ? "equipped" : "unequipped", a_event.baseObject);
		}
		if (!a_event.equipped) {
			return RE::BSEventNotifyControl::kContinue;
		}
		if (const auto it = m_byFormID.find(a_event.baseObject); it != m_byFormID.end()) {
			for (const auto key : it->second) {
				emit(key);
			}
		}
		return RE::BSEventNotifyControl::kContinue;
	}
}
