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

		constexpr auto kNamedExpiry = std::chrono::seconds(30);

		std::mutex                                  g_lock;
		std::vector<std::pair<std::string, std::chrono::steady_clock::time_point>> g_named;  // name, when announced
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

	void ExpectNamed(std::string_view a_name)
	{
		std::scoped_lock lock(g_lock);
		g_named.emplace_back(std::string(a_name), std::chrono::steady_clock::now());
	}

	bool ConsumeNamed(std::string_view a_name)
	{
		std::scoped_lock lock(g_lock);
		const auto now = std::chrono::steady_clock::now();
		std::erase_if(g_named, [&](const auto& a_entry) { return now - a_entry.second > kNamedExpiry; });
		const auto it = std::ranges::find_if(g_named, [&](const auto& a_entry) { return a_entry.first == a_name; });
		if (it == g_named.end()) {
			return false;
		}
		g_named.erase(it);
		return true;
	}

	void Clear()
	{
		std::scoped_lock lock(g_lock);
		g_pending.clear();
		g_named.clear();
	}
}
