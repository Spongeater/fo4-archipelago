#pragma once

// On-screen notices (the HUD messages in the top-left corner). Every notice of the mod goes through this queue.
//
// Why a queue: a HUD message sent while the HUD is hidden (Pip-Boy, a terminal, a workbench, a loading screen)
// can be lost, and in 1.0.0 notices sometimes stopped until a save was loaded. So notices wait here until the
// HUD is open and nothing hides it, then go out a few at a time. Runtime only; a load drops what is waiting.
namespace ui::Notices
{
	// Queue a notice. Any thread.
	void Push(std::string a_text);

	// Show what is waiting, if the HUD can show it. Game thread only (the delivery tick calls it).
	void Flush();

	// A save starts loading: notices of the old game are dropped.
	void Clear();
}
