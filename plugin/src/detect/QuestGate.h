#pragma once

#include "generated/Checks.gen.h"

namespace detect
{
	// rule.after in the data: a check may only fire once a quest is completed or has reached a stage (for
	// example Home Plate's workbench counts as the player's from the start; it only matters once the house is
	// bought). Detectors that support it resolve the gate in AddRow and test Open() before they fire.
	struct QuestGate
	{
		RE::TESQuest* quest{ nullptr };  // nullptr: no gate, always open
		std::int32_t  stage{ 0 };        // -1: the quest must be completed; otherwise the stage it must reach

		// False (and a warning logged) when the row names a gate quest that does not resolve.
		static bool Resolve(const generated::CheckRow& a_row, QuestGate& a_out);

		// Plain reads of two quest fields, safe from the script thread: a stale value only delays one poll.
		[[nodiscard]] bool Open() const;
	};
}
