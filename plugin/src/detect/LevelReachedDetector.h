#pragma once

#include "detect/Detector.h"

#include <atomic>

namespace detect
{
	// Rule kind "level_reached": fires when the player reaches the row's level (rule.level).
	// Listens to the game's level-up event; on load, compares against the current level (catch-up).
	class LevelReachedDetector final :
		public Detector,
		public RE::BSTEventSink<RE::LevelIncrease::Event>
	{
	public:
		explicit LevelReachedDetector(Emit a_emit) :
			Detector(std::move(a_emit))
		{}

		[[nodiscard]] std::string_view Kind() const override { return "level_reached"sv; }

		bool AddRow(const generated::CheckRow& a_row) override;
		void Start() override;
		void OnPreLoad() override { m_inGame = false; }
		void OnGameLoaded() override;

		RE::BSEventNotifyControl ProcessEvent(const RE::LevelIncrease::Event& a_event, RE::BSTEventSource<RE::LevelIncrease::Event>*) override;

	private:
		void FireUpTo(std::int32_t a_level);

		struct Goal
		{
			std::int32_t     level;
			std::string_view key;
		};
		std::vector<Goal> m_goals;  // filled at data ready, read-only afterwards
		std::atomic<bool> m_inGame{ false };
	};
}
