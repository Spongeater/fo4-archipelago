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

	void Clear();  // a save starts loading
}
