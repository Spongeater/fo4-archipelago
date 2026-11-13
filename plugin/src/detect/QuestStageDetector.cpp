#include "detect/QuestStageDetector.h"

#include "detect/QuestLookup.h"

namespace detect
{
	QuestStageDetector::QuestStageDetector(Emit a_emit, std::shared_ptr<QuestWatcher> a_watcher) :
		Detector(std::move(a_emit)),
		m_watcher(std::move(a_watcher))
	{}

	bool QuestStageDetector::AddRow(const generated::CheckRow& a_row)
	{
		if (a_row.value < 0) {
			REX::WARN("Check {}: quest_stage row has no stage, skipped", a_row.key);
			return false;
		}
		auto* quest = LookupQuest(a_row);
		if (!quest) {
			return false;
		}
		m_watcher->Track(quest, QuestLabel(a_row), [key = a_row.key, target = a_row.value, emit = emit](const QuestWatcher::Snapshot& a_now) {
			if (a_now.stage >= target) {
				emit(key);
			}
		});
		return true;
	}
}
