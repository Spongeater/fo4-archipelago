#pragma once

// Names the perk-chart slots after the item they hold: "Item (Player)" (state::SlotItems, from scouting).
// A slot without known contents keeps its own name (the real perk's). Run-time names are not saved by the
// game, so they are applied after every load and whenever new scout results arrive.
//
// Descriptions (by the item's classification, traps shown as filler) need a hook on
// TESDescription::GetDescription; until that is designed, Apply() logs the function's first bytes once so
// the hook can be built from the real code.
namespace deliver::SlotNames
{
	void OnDataReady();  // resolve the slot placeholders (generated tables), remember their own names
	void Apply();        // game thread: rename every slot from state::SlotItems
	void ApplyLater();   // any thread: post Apply() as a game task

	// The description a slot should show, by the item's classification (for the future hook).
	std::string DescriptionFor(std::string_view a_player, std::uint32_t a_flags);
}
