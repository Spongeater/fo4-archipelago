#pragma once

// Plugin settings read from Data/F4SE/Plugins/FO4Archipelago.ini.
// Phase 0 has one setting. Connection settings arrive in phase 2.
namespace core::Settings
{
	struct Values
	{
		std::string logLevel{ "info" };  // trace, debug, info, warn, error
	};

	// Reads the INI and logs which file was used (MO2 can shadow it from overwrite/).
	void Load();

	const Values& Get();
}
