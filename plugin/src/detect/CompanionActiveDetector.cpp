#include "detect/CompanionActiveDetector.h"

namespace detect
{
	CompanionActiveDetector::CompanionActiveDetector(Emit a_emit) :
		Detector(std::move(a_emit))
	{
		s_instance = this;
	}

	CompanionActiveDetector::~CompanionActiveDetector()
	{
		s_instance = nullptr;
	}

	bool CompanionActiveDetector::AddRow(const generated::CheckRow& a_row)
	{
		auto* dataHandler = RE::TESDataHandler::GetSingleton();
		auto* npc = dataHandler ? dataHandler->LookupForm<RE::TESNPC>(a_row.localId, a_row.plugin) : nullptr;
		if (!npc) {
			REX::WARN("Check {}: companion {}:0x{:06X} ({}) not found or not an NPC, skipped", a_row.key, a_row.plugin, a_row.localId, a_row.edid);
			return false;
		}
		m_keysByBase[npc->GetFormID()].push_back(a_row.key);
		return true;
	}

	void CompanionActiveDetector::Start()
	{
		if (!m_keysByBase.empty()) {
			REX::INFO("CompanionActive: {} companion record(s) for the Papyrus shim to watch", m_keysByBase.size());
		}
	}

	std::vector<std::uint32_t> CompanionActiveDetector::WatchedBases()
	{
		std::vector<std::uint32_t> out;
		if (const auto* self = s_instance.load()) {
			for (const auto& [base, keys] : self->m_keysByBase) {
				out.push_back(base);
			}
		}
		return out;
	}

	void CompanionActiveDetector::ReportCurrent(std::uint32_t a_baseFormID)
	{
		auto* self = s_instance.load();
		if (!self || !self->m_inGame || a_baseFormID == 0) {
			return;
		}
		if (const auto it = self->m_keysByBase.find(a_baseFormID); it != self->m_keysByBase.end()) {
			for (const auto key : it->second) {
				self->emit(key);  // CheckQueue ignores repeats, so reporting every poll is fine
			}
		}
	}
}
