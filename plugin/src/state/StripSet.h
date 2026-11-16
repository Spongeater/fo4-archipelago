#pragma once

#include <string>
#include <vector>

// Which collectible checks (bobbleheads, perk magazines) are AP items in this seed, so picking one up
// must not keep the game's bonus (co-save record STRP). Filled from the server's location list after the
// save is verified; saved so it still applies while playing offline.
namespace state::StripSet
{
	void Set(std::vector<std::string> a_keys);  // replaces the whole set
	bool Contains(std::string_view a_key);
	bool Known();  // false until the first connect of this save: nothing is stripped then

	// Co-save hooks, called by state::CoSave.
	void Revert();
	void Save(const F4SE::SerializationInterface* a_intfc);
	bool Load(const F4SE::SerializationInterface* a_intfc, std::uint32_t a_type, std::uint32_t a_version, std::uint32_t a_length);
}
