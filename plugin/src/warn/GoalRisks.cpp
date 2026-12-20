#include "warn/GoalRisks.h"

#include "generated/GoalRisks.gen.h"
#include "state/CheckQueue.h"
#include "state/Unlocks.h"

#include <mutex>

namespace warn::GoalRisks
{
	namespace
	{
		std::mutex  g_lock;
		bool        g_shown{ false };  // a notice was shown since the last load
		std::string g_pending;         // message waiting for TakeNotice

		// Is a_value one of the parts of a saved option like "Base Game|Far Harbor"?
		bool OptionHas(std::string_view a_option, std::string_view a_value)
		{
			const auto saved = state::Unlocks::Option(a_option);
			for (const auto part : std::views::split(std::string_view{ saved }, '|')) {
				if (std::string_view{ part.begin(), part.end() } == a_value) {
					return true;
				}
			}
			return false;
		}

		RE::TESQuest* Quest(std::string_view a_plugin, std::uint32_t a_localId)
		{
			auto* dataHandler = RE::TESDataHandler::GetSingleton();
			return dataHandler ? dataHandler->LookupForm<RE::TESQuest>(a_localId, a_plugin) : nullptr;
		}

		// Rows that can still warn: their goal is chosen (and needs goalCheck, if the row names one), and the
		// check that makes them moot has not fired.
		bool Active(const generated::GoalRiskRow& a_row)
		{
			return OptionHas("goals", a_row.goal) && !state::CheckQueue::Contains(a_row.unlessCheck) &&
			       (a_row.goalCheck.empty() || OptionHas("goal_keys", a_row.goalCheck));
		}

		// The player got here the normal way: unlessQuest is at or past its stage.
		bool Excused(const generated::GoalRiskRow& a_row)
		{
			if (a_row.unlessPlugin.empty()) {
				return false;
			}
			const auto* quest = Quest(a_row.unlessPlugin, a_row.unlessLocalId);
			return quest && quest->currentStage >= a_row.unlessStage;
		}

		std::uint32_t QuestID(const generated::GoalRiskRow& a_row)
		{
			const auto* quest = Quest(a_row.plugin, a_row.localId);
			return quest ? quest->GetFormID() : 0;  // 0: the DLC is not loaded
		}

		template <class F>
		void ForStages(const generated::GoalRiskRow& a_row, F&& a_each)
		{
			for (const auto part : std::views::split(a_row.stages, '|')) {
				std::int32_t stage = -1;
				std::from_chars(std::to_address(part.begin()), std::to_address(part.begin()) + std::ranges::distance(part), stage);
				if (stage >= 0) {
					a_each(stage);
				}
			}
		}
	}

	std::vector<std::int32_t> PendingPairs()
	{
		std::vector<std::int32_t> out;
		{
			std::scoped_lock lock(g_lock);
			if (g_shown) {
				return out;
			}
		}
		for (const auto& row : generated::kGoalRisks) {
			const auto questID = Active(row) && !Excused(row) ? QuestID(row) : 0;
			if (questID == 0) {
				continue;
			}
			ForStages(row, [&](std::int32_t a_stage) {
				out.push_back(static_cast<std::int32_t>(questID));
				out.push_back(a_stage);
			});
		}
		return out;
	}

	void ReportStageDone(std::uint32_t a_questFormID, std::int32_t a_stage)
	{
		for (const auto& row : generated::kGoalRisks) {
			if (!Active(row) || Excused(row) || QuestID(row) != a_questFormID) {
				continue;
			}
			bool match = false;
			ForStages(row, [&](std::int32_t a_stage2) { match = match || a_stage2 == a_stage; });
			if (!match) {
				continue;
			}
			std::scoped_lock lock(g_lock);
			if (!g_shown) {
				g_shown = true;
				g_pending = std::string(row.message);
				REX::WARN("GoalRisk: {} ({} stage {}); goal {} may not be finishable on this save", row.key, row.edid, a_stage, row.goal);
			}
			return;
		}
	}

	std::string TakeNotice()
	{
		std::scoped_lock lock(g_lock);
		return std::exchange(g_pending, {});  // std::exchange: return the old value and leave "" behind
	}

	void OnPreLoad()
	{
		std::scoped_lock lock(g_lock);
		g_shown = false;
		g_pending.clear();
	}
}
