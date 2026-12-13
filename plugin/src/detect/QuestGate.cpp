#include "detect/QuestGate.h"

#include "detect/QuestCompletedDetector.h"

namespace detect
{
	bool QuestGate::Resolve(const generated::CheckRow& a_row, QuestGate& a_out)
	{
		a_out = {};
		if (a_row.afterPlugin.empty()) {
			return true;
		}
		auto* dataHandler = RE::TESDataHandler::GetSingleton();
		a_out.quest = dataHandler ? dataHandler->LookupForm<RE::TESQuest>(a_row.afterLocalId, a_row.afterPlugin) : nullptr;
		if (!a_out.quest) {
			REX::WARN("Check {}: gate quest {}:0x{:06X} not found, skipped", a_row.key, a_row.afterPlugin, a_row.afterLocalId);
			return false;
		}
		a_out.stage = a_row.afterStage;
		return true;
	}

	bool QuestGate::Open() const
	{
		if (!quest) {
			return true;
		}
		if (stage < 0) {
			return (quest->data.flags & QuestCompletedDetector::kCompletedFlag) != 0;
		}
		return quest->currentStage >= stage;
	}
}
