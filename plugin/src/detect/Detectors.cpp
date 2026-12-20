// The one list of detectors. A new rule kind = a new Detector subclass + one line here.

#include "detect/ItemNamedDetector.h"
#include "detect/CheckSentDetector.h"
#include "detect/ChecksCountDetector.h"
#include "detect/CompanionActiveDetector.h"
#include "detect/ActorKilledDetector.h"
#include "detect/CounterReachedDetector.h"
#include "detect/ItemAcquiredDetector.h"
#include "detect/ItemEquippedDetector.h"
#include "detect/KillCountDetector.h"
#include "detect/LevelReachedDetector.h"
#include "detect/LocationClearedDetector.h"
#include "detect/MarkerDiscoveredDetector.h"
#include "detect/PerkOwnedDetector.h"
#include "detect/StatThresholdDetector.h"
#include "detect/QuestCompletedDetector.h"
#include "detect/QuestStageDetector.h"
#include "detect/QuestStageDoneDetector.h"
#include "detect/Registry.h"
#include "detect/ScriptFlagDetector.h"
#include "detect/WorkshopOwnedDetector.h"

#include "core/Settings.h"

namespace detect
{
	std::vector<std::unique_ptr<Detector>> CreateDetectors(const Emit& a_emit)
	{
		// Both quest detectors share one watcher, so each quest is polled once per tick.
		auto questWatcher = std::make_shared<QuestWatcher>(std::chrono::milliseconds(core::Settings::Get().questPollMs));

		std::vector<std::unique_ptr<Detector>> list;
		list.push_back(std::make_unique<QuestCompletedDetector>(a_emit, questWatcher));
		list.push_back(std::make_unique<QuestStageDetector>(a_emit, questWatcher));
		list.push_back(std::make_unique<ItemAcquiredDetector>(a_emit));
		list.push_back(std::make_unique<LevelReachedDetector>(a_emit));
		list.push_back(std::make_unique<KillCountDetector>(a_emit));
		list.push_back(std::make_unique<ActorKilledDetector>(a_emit));
		list.push_back(std::make_unique<ItemEquippedDetector>(a_emit));
		list.push_back(std::make_unique<MarkerDiscoveredDetector>(a_emit));
		list.push_back(std::make_unique<StatThresholdDetector>(a_emit));
		list.push_back(std::make_unique<WorkshopOwnedDetector>(a_emit));
		list.push_back(std::make_unique<LocationClearedDetector>(a_emit));
		list.push_back(std::make_unique<QuestStageDoneDetector>(a_emit));
		list.push_back(std::make_unique<CounterReachedDetector>(a_emit));
		list.push_back(std::make_unique<PerkOwnedDetector>(a_emit));
		list.push_back(std::make_unique<CompanionActiveDetector>(a_emit));
		list.push_back(std::make_unique<ItemNamedDetector>(a_emit));
		list.push_back(std::make_unique<CheckSentDetector>(a_emit));
		list.push_back(std::make_unique<ChecksCountDetector>(a_emit));
		list.push_back(std::make_unique<ScriptFlagDetector>(a_emit));
		return list;
	}
}
