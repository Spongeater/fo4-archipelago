#pragma once

#include <optional>

// Items received from the server, in server order. The network thread fills it;
// the game-side Deliverer reads from it. All functions are thread-safe.
namespace deliver::Inbox
{
	struct Inbound
	{
		std::uint32_t index;     // server's item index (0, 1, 2, ...)
		std::int64_t  apId;      // AP item ID
		std::string   itemName;  // from the data package, for items this DLL does not know
		std::string   sender;    // player alias of the finder
		std::string   location;  // where it was found
		bool          own;       // found in our own world
	};

	// Network thread: a new slot connection. Empties and closes the inbox.
	void Reset();

	// Network thread: store an item at its index. Returns false on a gap (an index is missing).
	bool Put(Inbound a_item);

	// Open = the loaded save is verified against the connected seed and slot.
	// Closed on every load and new game, so nothing is delivered to the wrong save.
	void SetOpen(bool a_open);

	// Game side: the item at this index, or nothing if the inbox is closed or it has not arrived.
	std::optional<Inbound> Get(std::uint32_t a_index);

	std::uint32_t Size();
}
