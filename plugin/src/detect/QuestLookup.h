#pragma once

#include "generated/Checks.gen.h"

// Helpers shared by the quest detectors.
namespace detect
{
	// Resolves plugin + local ID to a quest. Logs and returns nullptr on a miss (fail soft).
	inline RE::TESQuest* LookupQuest(const generated::CheckRow& a_row)
	{
		auto* dataHandler = RE::TESDataHandler::GetSingleton();
		auto* quest = dataHandler ? dataHandler->LookupForm<RE::TESQuest>(a_row.localId, a_row.plugin) : nullptr;
		if (!quest) {
			REX::WARN("Check {}: quest {}:0x{:06X} ({}) not found, skipped", a_row.key, a_row.plugin, a_row.localId, a_row.edid);
		}
		return quest;
	}

	// "MQ102 [Fallout4.esm:0x01CC2A] mq.out_of_time"
	inline std::string QuestLabel(const generated::CheckRow& a_row)
	{
		return std::format("{} [{}:0x{:06X}] {}", a_row.edid, a_row.plugin, a_row.localId, a_row.key);
	}
}
