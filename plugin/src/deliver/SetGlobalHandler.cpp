#include "deliver/SetGlobalHandler.h"

namespace deliver
{
	bool SetGlobalHandler::AddRow(const generated::ItemRow& a_row)
	{
		auto* dataHandler = RE::TESDataHandler::GetSingleton();
		auto* global = dataHandler ? dataHandler->LookupForm<RE::TESGlobal>(a_row.localId, a_row.plugin) : nullptr;
		if (!global) {
			REX::WARN("Item {}: global {}:0x{:06X} not found, skipped", a_row.key, a_row.plugin, a_row.localId);
			return false;
		}
		m_globals.emplace(a_row.key, global);
		return true;
	}

	void SetGlobalHandler::Deliver(const generated::ItemRow& a_row)
	{
		const auto it = m_globals.find(a_row.key);
		if (it == m_globals.end()) {
			return;
		}
		it->second->value = static_cast<float>(a_row.count);  // Deliver runs on the game thread
		REX::INFO("Unlock: {} set global 0x{:08X} to {}", a_row.name, it->second->GetFormID(), a_row.count);
	}
}
