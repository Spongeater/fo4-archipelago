#include "detect/WorkshopOwnedDetector.h"

#include "state/CheckQueue.h"

namespace detect
{
	WorkshopOwnedDetector::WorkshopOwnedDetector(Emit a_emit) :
		Detector(std::move(a_emit))
	{
		s_instance = this;
	}

	WorkshopOwnedDetector::~WorkshopOwnedDetector()
	{
		s_instance = nullptr;
	}

	bool WorkshopOwnedDetector::AddRow(const generated::CheckRow& a_row)
	{
		auto* dataHandler = RE::TESDataHandler::GetSingleton();
		auto* form = dataHandler ? dataHandler->LookupForm(a_row.localId, a_row.plugin) : nullptr;
		auto* workshop = form ? form->As<RE::TESObjectREFR>() : nullptr;
		if (!workshop) {
			REX::WARN("Check {}: workshop {}:0x{:06X} not found or not a placed reference, skipped", a_row.key, a_row.plugin, a_row.localId);
			return false;
		}
		QuestGate gate;
		if (!QuestGate::Resolve(a_row, gate)) {
			return false;
		}
		m_keysByFormID[workshop->GetFormID()].push_back({ a_row.key, gate });
		return true;
	}

	void WorkshopOwnedDetector::Start()
	{
		if (!m_keysByFormID.empty()) {
			REX::INFO("WorkshopOwned: {} workshops for the Papyrus shim to watch", m_keysByFormID.size());
		}
	}

	std::vector<std::uint32_t> WorkshopOwnedDetector::PendingWorkshopIDs()
	{
		std::vector<std::uint32_t> out;
		const auto*                self = s_instance.load();
		if (!self || !self->m_inGame) {
			return out;
		}
		for (const auto& [formID, keys] : self->m_keysByFormID) {
			// std::ranges::any_of: true if the lambda is true for any key, like GDScript's Array.any().
			if (std::ranges::any_of(keys, [](const Key& a_key) { return a_key.gate.Open() && !state::CheckQueue::Contains(a_key.key); })) {
				out.push_back(formID);
			}
		}
		return out;
	}

	void WorkshopOwnedDetector::ReportOwned(std::uint32_t a_formID)
	{
		auto* self = s_instance.load();
		if (!self || !self->m_inGame) {
			return;
		}
		const auto it = self->m_keysByFormID.find(a_formID);
		if (it == self->m_keysByFormID.end()) {
			REX::WARN("WorkshopOwned: shim reported 0x{:08X}, which is not on the list", a_formID);
			return;
		}
		for (const auto& key : it->second) {
			if (key.gate.Open()) {
				REX::INFO("WorkshopOwned: 0x{:08X} owned by the player ({})", a_formID, key.key);
				self->emit(key.key);
			}
		}
	}
}
