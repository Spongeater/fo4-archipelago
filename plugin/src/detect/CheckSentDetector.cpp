#include "detect/CheckSentDetector.h"

#include "detect/FactionGate.h"
#include "state/CheckQueue.h"

namespace detect
{
	bool CheckSentDetector::AddRow(const generated::CheckRow& a_row)
	{
		if (a_row.text.empty()) {
			REX::WARN("Check {}: check_sent row names no check, skipped", a_row.key);
			return false;
		}
		m_watches.push_back({ a_row.key, a_row.text, a_row.unlessFaction, a_row.unlessGoal });
		return true;
	}

	void CheckSentDetector::Start()
	{
		if (m_watches.empty()) {
			return;
		}
		REX::INFO("CheckSent: {} trigger(s)", m_watches.size());
		state::CheckQueue::AddSink([this](std::string_view) { Scan(); });
	}

	void CheckSentDetector::OnGameLoaded()
	{
		m_inGame = true;
		Scan();  // checks loaded from the co-save do not reach the queue's sinks
	}

	void CheckSentDetector::Scan()
	{
		if (!m_inGame) {
			return;
		}
		std::vector<std::string_view> fire;
		{
			std::scoped_lock lock(m_scanLock);
			if (m_scanning) {
				return;  // a scan is emitting; its own keys arrive here through the sink
			}
			m_scanning = true;
			for (const auto& w : m_watches) {
				if (state::CheckQueue::Contains(w.source) && !state::CheckQueue::Contains(w.key) &&
					!FactionGate::Blocked(w.unless) && !FactionGate::BlockedByGoal(w.unlessGoal, w.key)) {
					fire.push_back(w.key);
				}
			}
		}
		for (const auto key : fire) {
			REX::INFO("CheckSent: {} goes with an already sent check", key);
			emit(key);
		}
		std::scoped_lock lock(m_scanLock);
		m_scanning = false;
	}
}
