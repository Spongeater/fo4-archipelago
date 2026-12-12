#pragma once

// Faction kick-out notice (phase 7a). The rows come from data/logic/kickouts.json (generated::kKickouts).
// When the slot option names a faction (base_game_faction, saved per save by state::Unlocks) and the game's
// kick-out global for that faction is set, the goal can no longer be finished on this save: the player is
// told once per loaded save to load an earlier one. Nothing is undone or sent.
namespace warn::Kickouts
{
	// Called by the shim's timer (Papyrus thread). Returns the message to show now, or "" (nothing new).
	std::string Check();

	// A save starts loading: the next save may show its notice again.
	void OnPreLoad();
}
