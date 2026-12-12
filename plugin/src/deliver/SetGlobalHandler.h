#pragma once

#include "deliver/Handler.h"

#include <unordered_map>

namespace deliver
{
	// "set_global" (unlocks such as "Best Friends"): set a global variable (GLOB) to the row's count. Scripts and
	// ESP conditions read it (FollowersScript's FO4AP_BothCompanionsAllowed). Globals are saved with the game, so
	// an older save simply gets the item again when the server resends it.
	class SetGlobalHandler final : public Handler
	{
	public:
		[[nodiscard]] std::string_view Kind() const override { return "set_global"sv; }

		bool AddRow(const generated::ItemRow& a_row) override;
		void Deliver(const generated::ItemRow& a_row) override;

	private:
		std::unordered_map<std::string_view, RE::TESGlobal*> m_globals;  // row key -> global
	};
}
