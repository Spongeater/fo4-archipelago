#pragma once

#include <functional>
#include <mutex>
#include <vector>

// Every time the player picks up a listed collectible (from the world or a container, but not an item the
// DLL itself delivered), the item detector reports the check key here, whether or not the check is new.
// The collectible handler listens to take back a bonus the game's pickup script hands out. Runtime only.
namespace state::Pickups
{
	using Sink = std::function<void(std::string_view a_key)>;

	namespace detail
	{
		inline std::mutex        lock;
		inline std::vector<Sink> sinks;
	}

	inline void AddSink(Sink a_sink)
	{
		std::scoped_lock l(detail::lock);
		detail::sinks.push_back(std::move(a_sink));
	}

	// Called on the thread that saw the pickup (the game's event thread); sinks run there too.
	inline void Notify(std::string_view a_key)
	{
		std::vector<Sink> sinks;
		{
			std::scoped_lock l(detail::lock);
			sinks = detail::sinks;
		}
		for (const auto& sink : sinks) {
			sink(a_key);
		}
	}
}
