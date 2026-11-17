#pragma once

// Names the perk-chart slots after the item they hold: "Item (Player)" (state::SlotItems, from scouting).
// A slot without known contents keeps its own name (the real perk's). Run-time names are not saved by the
// game, so they are applied after every load and whenever new scout results arrive.
//
// Descriptions (by the item's classification, traps shown as filler) come from a detour on
// TESDescription::GetDescription: the game reads descriptions from the plugin file each time they are shown,
// so the hook lets the game fill the text and then replaces it for slot placeholders only.
namespace deliver::SlotNames
{
	// At plugin load: install the description detour. Checks the function's first bytes first and leaves the
	// game untouched (logged) if they are not the ones the detour was built for.
	void InstallDescriptionHook();

	void OnDataReady();  // resolve the slot placeholders (generated tables), remember their own names
	void Apply();        // game thread: rename every slot from state::SlotItems
	void ApplyLater();   // any thread: post Apply() as a game task

	// The description a slot shows, by the item's classification (traps as filler).
	std::string DescriptionFor(std::string_view a_player, std::uint32_t a_flags);
}
