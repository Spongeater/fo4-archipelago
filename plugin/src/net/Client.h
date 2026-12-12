#pragma once

// The Archipelago connection. One thread owns the apclientpp client and nothing else
// touches it; other threads talk to it only through the functions below.
namespace net::Client
{
	// Start the network thread (no-op when [Archipelago] sServer is empty).
	void Start();
	void Stop();

	// Drop the connection, re-read FO4Archipelago.ini and connect again (the MCM button). Any thread but the
	// network thread; blocks until the old connection is closed.
	void Reconnect();

	// CheckQueue sink: a new check fired (any thread).
	void OnCheck(std::string_view a_key);

	// Game lifecycle (any thread).
	void OnPreLoad();    // a save starts loading: stop sending until it is ready
	void OnGameReady();  // a save loaded or a new game started: verify the seed, resend everything, reopen delivery
}
