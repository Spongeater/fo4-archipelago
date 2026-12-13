#pragma once

#include "state/CoSave.h"

#include <optional>

// Which Archipelago seed and slot this save belongs to (co-save record SLOT).
// Set on the first successful connect of a save; afterwards a different seed or slot is refused.
namespace state::SlotBinding
{
	struct Binding
	{
		std::string seed;
		std::string slot;
	};

	std::optional<Binding> Get();  // empty: this save is not bound yet
	void                   Set(Binding a_binding);

	// Co-save hooks, called by state::CoSave.
	void Revert();
	void Save(const F4SE::SerializationInterface* a_intfc);
	bool Load(const CoSave::Reader* a_intfc, std::uint32_t a_type, std::uint32_t a_version, std::uint32_t a_length);
}
