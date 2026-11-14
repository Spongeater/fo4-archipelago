#pragma once

#include "detect/Detector.h"

#include <atomic>
#include <thread>

namespace detect
{
	// Rule kind "location_cleared": fires when the row's location (an LCTN record) has been cleared.
	// BGSLocation keeps two flags: cleared (now) and everCleared (at least once; a respawned location
	// resets cleared but not everCleared). Either one fires the check. No event source is wired, so a timer
	// posts a poll to the game thread, like QuestWatcher. Polling also covers catch-up: locations cleared
	// before the mod report on the first poll after a load.
	class LocationClearedDetector final : public Detector
	{
	public:
		explicit LocationClearedDetector(Emit a_emit);
		~LocationClearedDetector() override;

		[[nodiscard]] std::string_view Kind() const override { return "location_cleared"sv; }

		bool AddRow(const generated::CheckRow& a_row) override;
		void Start() override;
		void Stop() override;
		void OnPreLoad() override { m_inGame = false; }
		void OnGameLoaded() override { m_inGame = true; }

	private:
		struct Entry
		{
			RE::BGSLocation* location;
			std::string_view key;
			std::string_view edid;  // from the row: the game does not keep editor IDs at runtime
		};

		void Poll();  // game thread only

		std::vector<Entry> m_entries;  // filled at data ready, read-only afterwards
		std::jthread       m_thread;   // joins itself on destruction
		std::atomic_bool   m_inGame{ false };
		std::atomic_bool   m_taskPending{ false };
	};
}
