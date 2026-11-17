#pragma once

#include "deliver/Handler.h"

#include <unordered_map>

namespace deliver
{
	// "progressive_perk": each copy of a Progressive <Perk> item raises that perk's global (a GLOB in
	// FO4Archipelago.esp) by 1. The ESP gates rank N of the perk on GetGlobalValue >= N
	// (tools/xedit/FO4AP_ApplyPerkGates.pas), so the Nth copy opens rank N; the player still spends perk
	// points and meets the level and SPECIAL requirements. Global values are stored in the game's save,
	// and the received-item index keeps a copy from counting twice.
	class ProgressivePerkHandler final : public Handler
	{
	public:
		[[nodiscard]] std::string_view Kind() const override { return "progressive_perk"sv; }

		bool AddRow(const generated::ItemRow& a_row) override;
		void Deliver(const generated::ItemRow& a_row) override;

	private:
		std::unordered_map<std::string_view, RE::TESGlobal*> m_globals;  // row key -> the perk's global
	};
}
