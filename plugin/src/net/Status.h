#pragma once

// What the player can see of the connection: the state, the last error, and short on-screen notices when it
// changes. Written by the network thread, read by the MCM status button (Papyrus thread). Runtime only.
namespace net::Status
{
	enum class State
	{
		kOffline,     // no server in the INI
		kConnecting,  // socket not up yet (apclientpp retries with backoff)
		kConnected,   // slot connected, save verified: checks and items flow
		kWaiting,     // slot connected, waiting for a save to load
		kRefused,     // the server refused the slot (wrong name, password, ...)
		kWrongSeed,   // the loaded save belongs to another seed or slot
		kNewerSave,   // the loaded save was made by a newer FO4 Archipelago (state/SaveFormat.h)
	};

	// Change the state. a_notice: shown on screen (HUD) when the state really changed; empty = no notice.
	void Set(State a_state, std::string a_detail = {}, std::string_view a_notice = {});
	void SetError(std::string a_error);  // the last socket or server error, shown in the status text
	State Get();

	// Several lines for a message box: state, server, slot, checks, items, last error.
	std::string Text();

	// A HUD notice (any thread may call). Queued in ui::Notices until the HUD can show it.
	void Notify(std::string a_text);
}
