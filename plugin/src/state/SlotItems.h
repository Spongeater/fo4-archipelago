#pragma once

#include "state/CoSave.h"

#include <optional>
#include <string>
#include <vector>

// What each perk-chart slot holds in the multiworld, from LocationScouts (co-save record SCOU), so the slot
// names still show when playing offline. Written by the network thread, read on the game thread.
namespace state::SlotItems
{
	struct Entry
	{
		std::string   key;     // slot check key, e.g. "perk.gunslinger.2"
		std::string   item;    // item name in its own game
		std::string   player;  // receiving player's alias
		std::uint32_t flags;   // AP item flags: 1 progression, 2 useful, 4 trap
	};

	void                 Set(std::vector<Entry> a_entries);  // replaces everything
	std::optional<Entry> Get(std::string_view a_key);
	std::size_t          Size();

	// Co-save hooks, called by state::CoSave.
	void Revert();
	void Save(const F4SE::SerializationInterface* a_intfc);
	bool Load(const CoSave::Reader* a_intfc, std::uint32_t a_type, std::uint32_t a_version, std::uint32_t a_length);
}
