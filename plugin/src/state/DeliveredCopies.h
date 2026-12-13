#pragma once

#include "state/CoSave.h"

// Copies of collectibles the DLL put into the inventory (a received bobblehead), by check key and the
// inventory entry's unique ID (co-save record COPY). The unique ID stays with the copy when it is dropped,
// stored in a container and picked up again, while the original from the world gets a new one (6c test),
// so a pickup with a recorded ID is never the collectible's check.
namespace state::DeliveredCopies
{
	void Add(std::string_view a_key, std::uint16_t a_uniqueID);
	bool Contains(std::string_view a_key, std::uint16_t a_uniqueID);
	bool Any(std::string_view a_key);  // true once the DLL has delivered at least one copy for this key

	// Co-save hooks, called by state::CoSave.
	void Revert();
	void Save(const F4SE::SerializationInterface* a_intfc);
	bool Load(const CoSave::Reader* a_intfc, std::uint32_t a_type, std::uint32_t a_version, std::uint32_t a_length);
}
