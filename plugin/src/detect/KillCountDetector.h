#pragma once

#include "detect/Detector.h"

#include <atomic>
#include <unordered_map>

namespace detect
{
	// Rule kind "kill_count": counts actors the player kills whose race is one of the row's races
	// (game.form plus every game.also entry), and fires when the count reaches rule.count.
	// The count is saved in the co-save (state::Counters). Kills from before the mod are not known.
	class KillCountDetector final :
		public Detector,
		public RE::BSTEventSink<RE::TESDeathEvent>
	{
	public:
		explicit KillCountDetector(Emit a_emit) :
			Detector(std::move(a_emit))
		{}

		[[nodiscard]] std::string_view Kind() const override { return "kill_count"sv; }

		bool AddRow(const generated::CheckRow& a_row) override;
		void Start() override;
		void OnPreLoad() override { m_inGame = false; }
		void OnGameLoaded() override;

		RE::BSEventNotifyControl ProcessEvent(const RE::TESDeathEvent& a_event, RE::BSTEventSource<RE::TESDeathEvent>*) override;

	private:
		// All filled at data ready, read-only afterwards.
		std::unordered_map<std::string_view, std::uint32_t>                 m_targets;  // key -> kills needed
		std::unordered_map<RE::TESRace*, std::vector<std::string_view>>      m_byRace;   // race -> keys it counts for
		std::atomic<bool>                                                   m_inGame{ false };
		std::atomic<int>                                                    m_eventsLogged{ 0 };
	};
}
