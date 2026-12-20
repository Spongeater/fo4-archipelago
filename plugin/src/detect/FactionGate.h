#pragma once

#include "state/Unlocks.h"

#include <ranges>

// rule.unless_faction (data): a trigger that must not fire while the seed's base_game_faction is one of the
// listed values, so a faction's own checks are never sent for the player when that faction is their goal
// (8h: Banished from the Institute and the Brotherhood's fail stages send the other factions' checks).
// rule.unless_goal: a trigger that must not fire while this check is one the seed's goal needs, so failing a
// quest never counts as finishing it (Lady Luck, when Overseer Barstow is gone).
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

	// The same for rule.unless_goal. goal_keys is the saved "a|b" list of checks the goal needs; empty means this
	// save was never connected.
	inline bool BlockedByGoal(bool a_unlessGoal, std::string_view a_key)
	{
		if (!a_unlessGoal) {
			return false;
		}
		const auto goalKeys = state::Unlocks::Option("goal_keys");
		if (goalKeys.empty()) {
			return true;
		}
		for (const auto part : std::views::split(std::string_view{ goalKeys }, '|')) {
			if (std::string_view(part.data(), part.size()) == a_key) {
				return true;
			}
		}
		return false;
	}
}
