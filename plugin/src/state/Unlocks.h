#pragma once

#include "state/CoSave.h"

#include <string>

// Saved per save (co-save record UNLK): which unlock items have arrived (companion items, by their check key),
// and the slot options the DLL acts on (companion_mode). Options are copied from slot data once the save is
// verified, so they still apply when playing offline.
namespace state::Unlocks
{
	void Add(std::string_view a_key);
	bool Has(std::string_view a_key);

	// Counters per key: how many copies of a unique weapon the multiworld has delivered.
	void          AddCount(std::string_view a_key);
	std::uint32_t Count(std::string_view a_key);

	void        SetOption(std::string_view a_name, std::string_view a_value);
	std::string Option(std::string_view a_name);  // empty if never set (not connected to this seed yet)

	// Co-save hooks, called by state::CoSave.
	void Revert();
	void Save(const F4SE::SerializationInterface* a_intfc);
	bool Load(const CoSave::Reader* a_intfc, std::uint32_t a_type, std::uint32_t a_version, std::uint32_t a_length);
}
