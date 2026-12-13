#pragma once

#include "state/CoSave.h"

// Named counters saved in the co-save (record CNTR), keyed by check key (e.g. kill counts).
// Thread-safe.
namespace state::Counters
{
	std::uint32_t Get(std::string_view a_key);
	std::uint32_t Add(std::string_view a_key, std::uint32_t a_amount = 1);  // returns the new value

	// Co-save hooks, called by state::CoSave. Revert also serves a new game.
	void Revert();
	void Save(const F4SE::SerializationInterface* a_intfc);
	bool Load(const CoSave::Reader* a_intfc, std::uint32_t a_type, std::uint32_t a_version, std::uint32_t a_length);
}
