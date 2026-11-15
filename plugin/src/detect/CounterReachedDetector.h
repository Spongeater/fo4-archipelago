#pragma once

#include "detect/Detector.h"

#include <atomic>
#include <mutex>
#include <unordered_map>

namespace detect
{
	// Rule kind "counter_reached": fires when a named counter (rule text, e.g. "radiant.minutemen") reaches
	// the row's count. Counters count completions of the quests listed in generated::kCounterSources
	// (data/counter_sources/): the Papyrus shim registers for OnStageSet on those quests and reports every
	// stage set; reaching one of a quest's completion stages adds one to its counter, saved in the co-save.
	// A quest counts once per run: after a completion it is ignored until a stage that is not a completion
	// stage is set (its next run). Completions before the mod are not counted.
	class CounterReachedDetector final : public Detector
	{
	public:
		explicit CounterReachedDetector(Emit a_emit);
		~CounterReachedDetector() override;

		[[nodiscard]] std::string_view Kind() const override { return "counter_reached"sv; }

		bool AddRow(const generated::CheckRow& a_row) override;
		void Start() override;
		void OnPreLoad() override;
		void OnGameLoaded() override;

		// For the Papyrus natives (any thread). Form IDs of every counted quest; empty until a game is loaded.
		static std::vector<std::int32_t> CountedQuestIDs();
		static void                      ReportStageSet(std::uint32_t a_questFormID, std::int32_t a_stage);

	private:
		struct Goal
		{
			std::string_view key;
			std::string_view counter;
			std::uint32_t    target;
		};
		struct Source
		{
			std::string_view          counter;
			std::string_view          edid;
			std::vector<std::int32_t> stages;
		};

		void EmitReached(std::string_view a_counter, std::uint32_t a_value);

		std::vector<Goal>                          m_goals;    // filled at data ready, read-only afterwards
		std::unordered_map<std::uint32_t, Source>  m_sources;  // quest form ID -> source; read-only after Start
		std::mutex                                 m_lock;     // guards m_counted
		std::unordered_map<std::uint32_t, bool>    m_counted;  // quest form ID -> completion counted this run
		std::atomic<bool>                          m_inGame{ false };

		static inline std::atomic<CounterReachedDetector*> s_instance{ nullptr };
	};
}
