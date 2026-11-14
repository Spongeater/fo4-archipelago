#include "detect/MarkerDiscoveredDetector.h"

#include "detect/QuestCompletedDetector.h"
#include "state/CheckQueue.h"

namespace detect
{
	MarkerDiscoveredDetector::MarkerDiscoveredDetector(Emit a_emit) :
		Detector(std::move(a_emit))
	{
		s_instance = this;
	}

	MarkerDiscoveredDetector::~MarkerDiscoveredDetector()
	{
		s_instance = nullptr;
	}

	bool MarkerDiscoveredDetector::AddRow(const generated::CheckRow& a_row)
	{
		auto* dataHandler = RE::TESDataHandler::GetSingleton();
		auto* form = dataHandler ? dataHandler->LookupForm(a_row.localId, a_row.plugin) : nullptr;
		auto* marker = form ? form->As<RE::TESObjectREFR>() : nullptr;
		if (!marker) {
			REX::WARN("Check {}: map marker {}:0x{:06X} not found or not a placed reference, skipped", a_row.key, a_row.plugin, a_row.localId);
			return false;
		}
		RE::TESQuest* gate = nullptr;
		if (!a_row.afterPlugin.empty()) {
			gate = dataHandler->LookupForm<RE::TESQuest>(a_row.afterLocalId, a_row.afterPlugin);
			if (!gate) {
				REX::WARN("Check {}: gate quest {}:0x{:06X} not found, skipped", a_row.key, a_row.afterPlugin, a_row.afterLocalId);
				return false;
			}
		}
		auto& entry = m_byFormID[marker->GetFormID()];
		entry.marker = marker;
		entry.keys.push_back({ a_row.key, gate, a_row.afterStage });
		return true;
	}

	bool MarkerDiscoveredDetector::GateOpen(const Key& a_key)
	{
		if (!a_key.gate) {
			return true;
		}
		// Plain reads of two quest fields from the script thread; a stale value only delays the check one poll.
		if (a_key.gateStage < 0) {
			return (a_key.gate->data.flags & QuestCompletedDetector::kCompletedFlag) != 0;
		}
		return a_key.gate->currentStage >= a_key.gateStage;
	}

	void MarkerDiscoveredDetector::Start()
	{
		if (!m_byFormID.empty()) {
			REX::INFO("MarkerDiscovered: {} map markers for the Papyrus shim to watch", m_byFormID.size());
		}
	}

	std::vector<std::uint32_t> MarkerDiscoveredDetector::PendingMarkerIDs()
	{
		std::vector<std::uint32_t> out;
		const auto*                     self = s_instance.load();
		if (!self || !self->m_inGame) {
			return out;
		}
		for (const auto& [formID, entry] : self->m_byFormID) {
			for (const auto& key : entry.keys) {
				if (GateOpen(key) && !state::CheckQueue::Contains(key.key)) {
					out.push_back(formID);
					break;
				}
			}
		}
		return out;
	}

	void MarkerDiscoveredDetector::ReportDiscovered(std::uint32_t a_formID)
	{
		auto* self = s_instance.load();
		if (!self || !self->m_inGame) {
			return;
		}
		const auto it = self->m_byFormID.find(a_formID);
		if (it == self->m_byFormID.end()) {
			REX::WARN("MarkerDiscovered: shim reported 0x{:08X}, which is not on the list", a_formID);
			return;
		}
		for (const auto& key : it->second.keys) {
			if (GateOpen(key)) {
				REX::INFO("MarkerDiscovered: 0x{:08X} discovered ({})", a_formID, key.key);
				self->emit(key.key);
			}
		}
	}
}
