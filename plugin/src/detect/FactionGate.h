#pragma once

#include "state/Unlocks.h"

#include <ranges>

// rule.unless_faction (data): a trigger that must not fire while the seed's base_game_faction is one of the
// listed values, so a faction's own checks are never sent for the player when that faction is their goal
// (8h: Banished from the Institute and the Brotherhood's fail stages send the other factions' checks).
namespace detect::FactionGate
{
	// a_unless: '|'-separated faction values from the generated row; empty = no condition.
	// Blocked too while the faction is unknown (this save was never connected): the trigger retries later.
	inline bool Blocked(std::string_view a_unless)
	{
		if (a_unless.empty()) {
			return false;
		}
		const auto faction = state::Unlocks::Option("base_game_faction");
		if (faction.empty()) {
			return true;
		}
		// std::views::split cuts the text at each '|', like GDScript's String.split("|").
		for (const auto part : std::views::split(a_unless, '|')) {
			if (std::string_view(part.data(), part.size()) == faction) {
				return true;
			}
		}
		return false;
	}
}
