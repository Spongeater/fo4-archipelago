#pragma once

#include "detect/Detector.h"

#include <atomic>
#include <mutex>
#include <set>
#include <unordered_map>

namespace detect
{
	// Rule kind "stat_threshold": fires when the sum of one or more Pip-Boy stats reaches rule.count
	// (Masshole: People Killed; Animal Control: Animals Killed + Creatures Killed).
	// CommonLibF4 cannot read the stats from C++, so the Papyrus shim polls Game.QueryStat for the names
	// this detector hands it and reports the values (phase 4 spike C: they match the Pip-Boy 1:1).
	// The stats include everything done before the mod, so the first poll after a load is the catch-up.
	class StatThresholdDetector final : public Detector
	{
	public:
		explicit StatThresholdDetector(Emit a_emit);
		~StatThresholdDetector() override;

		[[nodiscard]] std::string_view Kind() const override { return "stat_threshold"sv; }

		bool AddRow(const generated::CheckRow& a_row) override;
		void Start() override;
		void OnPreLoad() override;
		void OnGameLoaded() override { m_inGame = true; }

		// For the Papyrus natives (any thread). Only plain strings and ints cross the bridge.
		static std::vector<std::string> StatsToWatch();  // stat labels used by rows that have not fired
		static void                     ReportStat(std::string_view a_name, std::int32_t a_value);

	private:
		struct Goal
		{
			std::string_view         key;
			std::vector<std::string> stats;   // labels summed
			std::int64_t             target;  // rule.count
		};
		std::vector<Goal> m_goals;  // filled at data ready, read-only afterwards

		std::mutex                                     m_lock;    // guards m_values
		std::unordered_map<std::string, std::int64_t>  m_values;  // latest reported value per stat, this save only
		std::set<std::string_view>                     m_logged;  // goals whose progress was logged since the load
		std::atomic<bool>                              m_inGame{ false };

		static inline std::atomic<StatThresholdDetector*> s_instance{ nullptr };
	};
}
