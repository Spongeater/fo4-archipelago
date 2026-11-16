#include "deliver/OwnDelivery.h"

#include <mutex>
#include <unordered_map>

namespace deliver::OwnDelivery
{
	namespace
	{
		// An announcement older than this is dropped: the event for it was missed or never came.
		constexpr auto kExpiry = std::chrono::seconds(10);

		struct Pending
		{
			std::int32_t                          count;
			std::chrono::steady_clock::time_point at;
		};

		std::mutex                                  g_lock;
		std::unordered_map<std::uint32_t, Pending> g_pending;  // runtime form ID -> announced arrivals
	}

	void Expect(std::uint32_t a_formID, std::int32_t a_count)
	{
		std::scoped_lock lock(g_lock);
		auto& p = g_pending[a_formID];
		p.count += a_count;
		p.at = std::chrono::steady_clock::now();
	}

	bool Consume(std::uint32_t a_formID, std::int32_t a_count)
	{
		std::scoped_lock lock(g_lock);
		const auto it = g_pending.find(a_formID);
		if (it == g_pending.end()) {
			return false;
		}
		if (std::chrono::steady_clock::now() - it->second.at > kExpiry) {
			g_pending.erase(it);
			return false;
		}
		it->second.count -= a_count;
		if (it->second.count <= 0) {
			g_pending.erase(it);
		}
		return true;
	}

	void Clear()
	{
		std::scoped_lock lock(g_lock);
		g_pending.clear();
	}
}
