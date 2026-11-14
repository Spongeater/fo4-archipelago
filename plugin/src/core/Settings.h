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

		// [Debug]. A save bound to another seed or slot is rebound to the server's instead of refused,
		// and item delivery starts again from the server's first item. For testing with throwaway seeds.
		bool debugMode{ false };
	};

	// Reads the INI and logs which file was used (MO2 can shadow it from overwrite/).
	void Load();

	const Values& Get();
}
