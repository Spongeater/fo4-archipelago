#pragma once

#include "state/CoSave.h"

// How many received items this save has already been given (co-save record ITEM).
// The server numbers items 0, 1, 2, ... and resends all of them on every connect,
// so item N is delivered only when N == Get(). Loading an older save rewinds it.
namespace state::ReceivedIndex
{
	std::uint32_t Get();
	void          Set(std::uint32_t a_next);

	// Co-save hooks, called by state::CoSave. Revert also serves a new game.
	void Revert();
	void Save(const F4SE::SerializationInterface* a_intfc);
	bool Load(const CoSave::Reader* a_intfc, std::uint32_t a_type, std::uint32_t a_version, std::uint32_t a_length);
}
