#include "warn/Kickouts.h"

#include "generated/Kickouts.gen.h"
#include "state/Unlocks.h"

#include <atomic>

namespace warn::Kickouts
{
	namespace
	{
		std::atomic<bool> g_shown{ false };  // a notice was shown since the last load
	}

	std::string Check()
	{
		if (g_shown) {
			return {};
		}
		auto* dataHandler = RE::TESDataHandler::GetSingleton();
		if (!dataHandler) {
			return {};
		}
		for (const auto& row : generated::kKickouts) {
			// Empty until this save has been connected once: then we do not know the faction yet.
			if (state::Unlocks::Option(row.option) != row.value) {
				continue;
			}
			auto* global = dataHandler->LookupForm<RE::TESGlobal>(row.localId, row.plugin);
			if (!global) {
				continue;
			}
			if (global->GetValue() >= 1.0f && !g_shown.exchange(true)) {
				REX::WARN("Kickout: {} is set ({}={}); goal cannot be finished on this save", row.edid, row.option, row.value);
				return std::string(row.message);
			}
		}
		return {};
	}

	void OnPreLoad()
	{
		g_shown = false;
	}
}
