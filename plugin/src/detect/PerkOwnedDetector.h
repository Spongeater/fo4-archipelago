#pragma once

#include "detect/Detector.h"

#include <atomic>
#include <thread>

namespace detect
{
	// Rule kind "perk_owned": fires when the player has at least one rank of the row's perk (a PERK record;
	// game.also adds more perks to the same check, so "any companion perk" is one row). No event source is
	// wired for perks being added, so a timer posts a poll to the game thread, like LocationClearedDetector.
	// Polling also covers catch-up: perks owned before the mod report on the first poll after a load.
	class PerkOwnedDetector final : public Detector
	{
	public:
		explicit PerkOwnedDetector(Emit a_emit);
		~PerkOwnedDetector() override;

		[[nodiscard]] std::string_view Kind() const override { return "perk_owned"sv; }

		bool AddRow(const generated::CheckRow& a_row) override;
		void Start() override;
		void Stop() override;
		void OnPreLoad() override { m_inGame = false; }
		void OnGameLoaded() override { m_inGame = true; }

	private:
		struct Entry
		{
			RE::BGSPerk*     perk;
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
