#include "detect/QuestWatcher.h"

#include <condition_variable>
#include <mutex>

namespace detect
{
	QuestWatcher::QuestWatcher(std::chrono::milliseconds a_interval) :
		m_interval(a_interval)
	{}

	QuestWatcher::~QuestWatcher()
	{
		Stop();
	}

	void QuestWatcher::Track(RE::TESQuest* a_quest, std::string a_label, Callback a_callback)
	{
		m_entries.push_back({ a_quest, std::move(a_label), std::move(a_callback) });
	}

	void QuestWatcher::Start()
	{
		if (m_thread.joinable() || m_entries.empty()) {
			return;
		}
		REX::INFO("QuestWatcher: tracking {} quests, polling every {} ms", m_entries.size(), m_interval.count());

		// Timer thread. It never touches game data: it only posts Poll() to the game thread.
		m_thread = std::jthread([this](std::stop_token a_stop) {
			std::mutex                  mutex;
			std::condition_variable_any wake;
			while (!a_stop.stop_requested()) {
				std::unique_lock lock(mutex);
				// Sleeps for the interval, or wakes at once when Stop() is called.
				wake.wait_for(lock, a_stop, m_interval, [] { return false; });
				if (a_stop.stop_requested()) {
					break;
				}
				// exchange(true) returns the old value: skip if the last poll has not run yet.
				if (m_inGame && !m_taskPending.exchange(true)) {
					F4SE::GetTaskInterface()->AddTask([this] {
						Poll();
						m_taskPending = false;
					});
				}
			}
		});
	}

	void QuestWatcher::Stop()
	{
		if (m_thread.joinable()) {
			m_thread.request_stop();
			m_thread.join();
		}
	}

	void QuestWatcher::Pause()
	{
		m_inGame = false;
	}

	void QuestWatcher::Resume()
	{
		m_snapshotNext = true;
		m_inGame = true;
	}

	void QuestWatcher::Poll()
	{
		if (!m_inGame) {
			return;  // a load started after this task was posted
		}
		const bool snapshot = m_snapshotNext.exchange(false);
		if (snapshot) {
			REX::INFO("QuestWatcher: catch-up scan of {} quests", m_entries.size());
		}

		for (auto& e : m_entries) {
			const Snapshot now{ e.quest->data.flags, e.quest->currentStage };

			if (snapshot) {
				REX::INFO("Quest {}: stage {}, flags 0x{:04X}", e.label, now.stage, now.flags);
			} else if (e.seen && (now.stage != e.last.stage || now.flags != e.last.flags)) {
				REX::INFO("Quest {}: stage {} -> {}, flags 0x{:04X} -> 0x{:04X}",
					e.label, e.last.stage, now.stage, e.last.flags, now.flags);
			}
			e.last = now;
			e.seen = true;

			e.callback(now);
		}
	}
}
