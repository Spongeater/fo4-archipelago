#include "deliver/ProgressivePerkHandler.h"

namespace deliver
{
	bool ProgressivePerkHandler::AddRow(const generated::ItemRow& a_row)
	{
		auto* dataHandler = RE::TESDataHandler::GetSingleton();
		auto* global = dataHandler ? dataHandler->LookupForm<RE::TESGlobal>(a_row.localId, a_row.plugin) : nullptr;
		if (!global) {
			REX::WARN("Item {}: perk global {}:0x{:06X} not found (run FO4AP_ApplyPerkGates on the ESP), skipped",
				a_row.key, a_row.plugin, a_row.localId);
			return false;
		}
		m_globals.emplace(a_row.key, global);
		return true;
	}

	void ProgressivePerkHandler::Deliver(const generated::ItemRow& a_row)
	{
		const auto it = m_globals.find(a_row.key);
		if (it == m_globals.end()) {
			return;
		}
		auto*       global = it->second;
		const float before = global->GetValue();
		global->value = before + 1.0F;  // the perk chart reads it through the rank's GetGlobalValue condition
		REX::INFO("Perk: {}: global 0x{:08X} {} -> {} (ranks up to {} unlocked)", a_row.name, global->GetFormID(),
			before, global->GetValue(), static_cast<int>(global->GetValue()));
	}
}
