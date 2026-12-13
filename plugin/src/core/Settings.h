#pragma once

// Plugin settings read from Data/F4SE/Plugins/FO4Archipelago.ini.
namespace core::Settings
{
	struct Values
	{
		std::string   logLevel{ "info" };  // trace, debug, info, warn, error
		std::uint32_t questPollMs{ 1000 };  // how often tracked quests are checked

		// [Archipelago]. An empty server turns the network off.
		std::string server;    // "host:port"; no ws:// or wss:// means try secure first, then plain
		std::string slot;      // slot (player) name
		std::string password;  // room password, often empty
	};

	// Reads the INI and logs which file was used (MO2 can shadow it from overwrite/).
	// Not while the network thread runs: it reads Values without a lock (net::Client::Reconnect stops it first).
	void Load();

	const Values& Get();

	// [Debug] bDebugMode. A save bound to another seed or slot is rebound to the server's instead of refused,
	// and item delivery starts again from the server's first item. For testing with throwaway seeds.
	// Any thread may read it; SetDebugMode (the MCM switch) also writes it to the INI.
	bool DebugMode();
	void SetDebugMode(bool a_on);

	// [Archipelago] as the MCM text fields see it: the INI's current values, including edits not yet used by a
	// connection (Values above only changes on Load, when Reconnect runs). Fields: "server", "slot", "password".
	// SetConnection trims the text and writes it to the INI; returns false for an unknown field or a failed write.
	// Any thread.
	std::string GetConnection(std::string_view a_field);
	bool        SetConnection(std::string_view a_field, std::string_view a_value);
}
