#include "detect/QuestCompletedDetector.h"

#include "detect/QuestLookup.h"

namespace detect
{
	QuestCompletedDetector::QuestCompletedDetector(Emit a_emit, std::shared_ptr<QuestWatcher> a_watcher) :
		Detector(std::move(a_emit)),
		m_watcher(std::move(a_watcher))
	{}

	bool QuestCompletedDetector::AddRow(const generated::CheckRow& a_row)
	{
		auto* quest = LookupQuest(a_row);
		if (!quest) {
			return false;
		}
		// The [key = ..., emit = ...] part copies those values into the lambda, like binding arguments to a Callable.
		m_watcher->Track(quest, QuestLabel(a_row), [key = a_row.key, emit = emit](const QuestWatcher::Snapshot& a_now) {
			if (a_now.flags & kCompletedFlag) {
				emit(key);
			}
		});
		return true;
	}
}
