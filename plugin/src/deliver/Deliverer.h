#pragma once

// Gives received items to the player. A timer posts a game task that delivers the next items
// from the Inbox when it is safe (game loaded, no blocking menu, player alive) and waits otherwise.
namespace deliver::Deliverer
{
	void Start();   // kGameDataReady
	void Stop();
	void Pause();   // a save starts loading
	void Resume();  // a save loaded or a new game started
}
