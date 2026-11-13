#pragma once

#include <functional>

// De-duplicated set of check keys that have fired, saved in the F4SE co-save.
// Detectors call Add(); sinks (the log now, the network in phase 2) hear about new keys once.
namespace state::CheckQueue
{
	// std::function is a callable value, like a GDScript Callable.
	using Sink = std::function<void(std::string_view a_key)>;

	void AddSink(Sink a_sink);

	// Returns true if the key was new. Safe to call every poll: repeats are ignored.
	bool Add(std::string_view a_key);

	bool        Contains(std::string_view a_key);
	std::size_t Size();
	void        Clear();

	// Registers the co-save callbacks. Call from F4SEPlugin_Load.
	bool RegisterSerialization();
}
