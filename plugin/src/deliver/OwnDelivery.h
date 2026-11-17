#pragma once

// Items the DLL itself puts into the player's inventory (a received bobblehead) must not look like a
// pickup: no check, no stripped bonus. A handler announces the form before adding it; the item detector
// consumes the announcement when the container-changed event for it arrives. Runtime only, not saved.
namespace deliver::OwnDelivery
{
	// Before AddObjectToContainer: the next `a_count` of this form entering the player's inventory are ours.
	void Expect(std::uint32_t a_formID, std::int32_t a_count);

	// From the container-changed event: true (and used up) if this arrival was announced.
	bool Consume(std::uint32_t a_formID, std::int32_t a_count);

	// The same by in-game name, for items the shim builds (unique weapons), where the DLL does not know the base
	// form: the next copy with this name entering the inventory is ours. Expires like the above, but later
	// (30 s), since the shim builds on its next timer tick.
	void ExpectNamed(std::string_view a_name);
	bool ConsumeNamed(std::string_view a_name);

	void Clear();  // a save starts loading
}
