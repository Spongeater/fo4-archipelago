#pragma once

#include "state/CoSave.h"

#include <string>
#include <vector>

// Which linked checks (bobbleheads, perk magazines, story items) are AP items in this seed, so picking one up
// must not keep the game's bonus or the item itself (co-save record STRP). Filled from the server's location list after the
// save is verified; saved so it still applies while playing offline.
namespace state::StripSet
{
	void Set(std::vector<std::string> a_keys);  // replaces the whole set
	bool Contains(std::string_view a_key);
	bool Known();  // false until the first connect of this save: nothing is stripped then

	// Co-save hooks, called by state::CoSave.
	void Revert();
	void Save(const F4SE::SerializationInterface* a_intfc);
	bool Load(const CoSave::Reader* a_intfc, std::uint32_t a_type, std::uint32_t a_version, std::uint32_t a_length);
}
