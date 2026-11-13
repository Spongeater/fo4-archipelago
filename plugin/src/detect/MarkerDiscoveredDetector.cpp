#include "detect/MarkerDiscoveredDetector.h"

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
		auto& entry = m_byFormID[marker->GetFormID()];
		entry.marker = marker;
		entry.keys.push_back(a_row.key);
		return true;
	}

	void MarkerDiscoveredDetector::Start()
	{
		if (!m_byFormID.empty()) {
			REX::INFO("MarkerDiscovered: {} map markers for the Papyrus shim to watch", m_byFormID.size());
		}
	}

	std::vector<RE::TESObjectREFR*> MarkerDiscoveredDetector::PendingMarkers()
	{
		std::vector<RE::TESObjectREFR*> out;
		const auto*                     self = s_instance.load();
		if (!self || !self->m_inGame) {
			return out;
		}
		for (const auto& [formID, entry] : self->m_byFormID) {
			for (const auto key : entry.keys) {
				if (!state::CheckQueue::Contains(key)) {
					out.push_back(entry.marker);
					break;
				}
			}
		}
		return out;
	}

	void MarkerDiscoveredDetector::ReportDiscovered(RE::TESObjectREFR* a_marker)
	{
		auto* self = s_instance.load();
		if (!self || !self->m_inGame || !a_marker) {
			return;
		}
		const auto it = self->m_byFormID.find(a_marker->GetFormID());
		if (it == self->m_byFormID.end()) {
			REX::WARN("MarkerDiscovered: shim reported 0x{:08X}, which is not on the list", a_marker->GetFormID());
			return;
		}
		for (const auto key : it->second.keys) {
			REX::INFO("MarkerDiscovered: 0x{:08X} discovered ({})", a_marker->GetFormID(), key);
			self->emit(key);
		}
	}
}
