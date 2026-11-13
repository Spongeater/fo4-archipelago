#include "detect/Registry.h"

namespace detect::Registry
{
	namespace
	{
		// unique_ptr owns the object and deletes it automatically; no manual free needed.
		std::vector<std::unique_ptr<Detector>> g_detectors;
		bool                                   g_started = false;

		Detector* Find(std::string_view a_kind)
		{
			for (auto& d : g_detectors) {
				if (d->Kind() == a_kind) {
					return d.get();
				}
			}
			return nullptr;
		}
	}

	void Build(Emit a_emit)
	{
		g_detectors = CreateDetectors(a_emit);
		for (const auto& d : g_detectors) {
			REX::INFO("Detector registered: {}", d->Kind());
		}
	}

	void OnDataReady()
	{
		if (g_started) {
			return;  // kGameDataReady can repeat; rows are resolved once
		}
		g_started = true;

		std::size_t added = 0, skipped = 0;
		for (const auto& row : generated::kChecks) {
			auto* detector = Find(row.rule);
			if (!detector) {
				REX::WARN("Check {}: no detector for rule '{}', skipped", row.key, row.rule);
				++skipped;
			} else if (detector->AddRow(row)) {
				++added;
			} else {
				++skipped;  // the detector logged the reason
			}
		}
		REX::INFO("Checks: {} active, {} skipped, {} in table", added, skipped, generated::kChecks.size());

		for (auto& d : g_detectors) {
			d->Start();
		}
	}

	void OnPreLoad()
	{
		for (auto& d : g_detectors) {
			d->OnPreLoad();
		}
	}

	void OnGameLoaded()
	{
		for (auto& d : g_detectors) {
			d->OnGameLoaded();
		}
	}

	void Shutdown()
	{
		for (auto& d : g_detectors) {
			d->Stop();
		}
	}
}
