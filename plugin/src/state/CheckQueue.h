#pragma once

#include "state/CoSave.h"

#include <functional>
#include <vector>

// De-duplicated set of check keys that have fired, saved in the co-save (record CHKS).
// Detectors call Add(); sinks (the log, the network) hear about each new key once.
// Keys stay forever: the network resends any the server has not confirmed.
namespace state::CheckQueue
{
	// std::function is a callable value, like a GDScript Callable.
	using Sink = std::function<void(std::string_view a_key)>;

	void AddSink(Sink a_sink);

	// Returns true if the key was new. Safe to call every poll: repeats are ignored.
	bool Add(std::string_view a_key);

	bool                     Contains(std::string_view a_key);
	std::size_t              Size();
	std::vector<std::string> Snapshot();  // copy of all keys, for the network thread
	void                     Clear();

	// Co-save hooks, called by state::CoSave.
	void Revert();
	void Save(const F4SE::SerializationInterface* a_intfc);
	bool Load(const CoSave::Reader* a_intfc, std::uint32_t a_type, std::uint32_t a_version, std::uint32_t a_length);
}
