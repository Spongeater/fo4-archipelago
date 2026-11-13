#pragma once

// F4SE messaging listener: lifecycle events (data ready, new game, game loaded).
// Later phases hook their startup here (detector registry, co-save, network thread).
namespace core::Messaging
{
	bool Register();

	// The game state was cleared (co-save revert): before a load, or on quitting to the main menu.
	void OnGameUnloaded();
}
