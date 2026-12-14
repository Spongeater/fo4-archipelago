#pragma once

// Startup diagnostics: runtime version and which masters are active.
namespace core::GameInfo
{
	// Call from F4SEPlugin_Load. Logs a warning if the runtime is not the target version.
	void LogRuntime(const F4SE::LoadInterface* a_f4se);

	// Call at kGameDataReady, when TESDataHandler knows the load order.
	void LogLoadedMasters();

	// The content packs (data/packs.json keys, e.g. "far_harbor") among a_packs whose game plugins are not all
	// loaded, as "Far Harbor (DLCCoast.esm)". Unknown keys are reported too. Any thread, after kGameDataReady:
	// the load order does not change once the game data is loaded.
	std::vector<std::string> MissingPacks(const std::vector<std::string>& a_packs);
}
