#pragma once

#include <atomic>
#include <functional>
#include <thread>
#include <vector>

namespace detect
{
	// Shared service for quest-based detectors. Polls tracked quests on the game thread
	// and logs every stage and raw flag change, which is how phase 1 learns what each quest
	// does when it ends.
	//
	// Polling, because CommonLibF4 has no event source for quest changes. Detectors only see
	// Track() and the callback, so the inside can later become a SetStage hook or OnStageSet.
	class QuestWatcher
	{
	public:
		struct Snapshot
		{
			std::uint16_t flags{ 0 };  // TESQuest::data.flags, raw
			std::uint16_t stage{ 0 };  // TESQuest::currentStage
		};

		// Called on the game thread on every poll with the quest's current values.
		using Callback = std::function<void(const Snapshot&)>;

		explicit QuestWatcher(std::chrono::milliseconds a_interval);
		~QuestWatcher();

		// Only before Start() (rows are added at kGameDataReady, before any game loads).
		void Track(RE::TESQuest* a_quest, std::string a_label, Callback a_callback);

		void Start();  // idempotent
		void Stop();
		void Pause();   // a save is loading
		void Resume();  // new game or save loaded; the next poll logs a full snapshot

	private:
		struct Entry
		{
			RE::TESQuest* quest;
			std::string   label;
			Callback      callback;
			Snapshot      last;
			bool          seen{ false };
		};

		void Poll();  // game thread only

		std::chrono::milliseconds m_interval;
		std::vector<Entry>        m_entries;
		std::jthread              m_thread;  // joins itself on destruction
		std::atomic_bool          m_inGame{ false };
		std::atomic_bool          m_snapshotNext{ false };
		std::atomic_bool          m_taskPending{ false };
	};
}
