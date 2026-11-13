#pragma once

#include "detect/Detector.h"

#include <memory>
#include <vector>

// Owns every detector and routes data rows and game lifecycle events to them.
namespace detect::Registry
{
	// Builds the detector list (see Detectors.cpp). Call once from F4SEPlugin_Load.
	void Build(Emit a_emit);

	// kGameDataReady: hand each generated row to the detector for its rule kind, then start them.
	void OnDataReady();

	void OnPreLoad();
	void OnGameLoaded();
	void Shutdown();
}

namespace detect
{
	// Defined in Detectors.cpp: the one list of detectors. Add new kinds there.
	std::vector<std::unique_ptr<Detector>> CreateDetectors(const Emit& a_emit);
}
