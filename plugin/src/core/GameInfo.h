#pragma once

// Startup diagnostics: runtime version and which masters are active.
namespace core::GameInfo
{
	// Call from F4SEPlugin_Load. Logs a warning if the runtime is not the target version.
	void LogRuntime(const F4SE::LoadInterface* a_f4se);

	// Call at kGameDataReady, when TESDataHandler knows the load order.
	void LogLoadedMasters();
}
