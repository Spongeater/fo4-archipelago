#pragma once

#include "detect/Detector.h"

#include <atomic>
#include <unordered_map>

namespace detect
{
	// Rule kind "quest_stage_done": fires when any of the row's stages has been done (set at least once)
	// on its quest. For quests that are not run-once (their completed flag resets) and quests with several
	// endings; unlike currentStage >= N, a later fail stage never counts. CommonLibF4 does not lay out quest
	// stages, so the Papyrus shim polls Quest.IsStageDone on the pairs this detector hands it.
	// Polling also covers catch-up: quests finished before the mod report on the first poll.
	// Honors rule.unless_faction and rule.unless_goal (detect/FactionGate): a blocked row is not handed to the shim.
	class QuestStageDoneDetector final : public Detector
	{
	public:
		explicit QuestStageDoneDetector(Emit a_emit);
		~QuestStageDoneDetector() override;

		[[nodiscard]] std::string_view Kind() const override { return "quest_stage_done"sv; }

		bool AddRow(const generated::CheckRow& a_row) override;
		void Start() override;
		void OnPreLoad() override { m_inGame = false; }
		void OnGameLoaded() override { m_inGame = true; }

		// For the Papyrus natives (any thread). Flat pairs: quest form ID, stage, quest form ID, stage, ...
		// for every row that has not fired. Empty until a game is loaded.
		static std::vector<std::int32_t> PendingPairs();
		static void                      ReportStageDone(std::uint32_t a_questFormID, std::int32_t a_stage);

	private:
		struct Goal
		{
			std::string_view          key;
			std::uint32_t             questFormID;
			std::vector<std::int32_t> stages;  // any one of them completes the check
			std::string_view          unless;      // rule.unless_faction, '|'-separated; empty = none
			bool                      unlessGoal;  // rule.unless_goal
		};
		std::vector<Goal> m_goals;  // filled at data ready, read-only afterwards
		std::atomic<bool> m_inGame{ false };

		static inline std::atomic<QuestStageDoneDetector*> s_instance{ nullptr };
	};
}
