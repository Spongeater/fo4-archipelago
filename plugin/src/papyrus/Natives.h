#pragma once

// Native functions for the Papyrus shim (script FO4AP in esp/scripts/FO4AP.psc).
// Papyrus only reports what it sees; every decision stays in the DLL.
namespace papyrus::Natives
{
	// Call from F4SEPlugin_Load. F4SE calls back once the script VM exists.
	bool Register();
}
