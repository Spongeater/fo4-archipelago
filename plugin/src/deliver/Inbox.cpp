#include "deliver/Inbox.h"

#include <mutex>

namespace deliver::Inbox
{
	namespace
	{
		std::mutex           g_lock;
		std::vector<Inbound> g_items;
		bool                 g_open = false;
	}

	void Reset()
	{
		std::scoped_lock lock(g_lock);
		g_items.clear();
		g_open = false;
	}

	bool Put(Inbound a_item)
	{
		std::scoped_lock lock(g_lock);
		if (a_item.index > g_items.size()) {
			return false;
		}
		if (a_item.index == g_items.size()) {
			g_items.push_back(std::move(a_item));
		} else {
			g_items[a_item.index] = std::move(a_item);  // resent after a sync: same item again
		}
		return true;
	}

	void SetOpen(bool a_open)
	{
		std::scoped_lock lock(g_lock);
		g_open = a_open;
	}

	std::optional<Inbound> Get(std::uint32_t a_index)
	{
		std::scoped_lock lock(g_lock);
		if (!g_open || a_index >= g_items.size()) {
			return std::nullopt;
		}
		return g_items[a_index];
	}

	std::uint32_t Size()
	{
		std::scoped_lock lock(g_lock);
		return static_cast<std::uint32_t>(g_items.size());
	}
}
