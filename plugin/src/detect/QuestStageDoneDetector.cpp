#include "detect/QuestStageDoneDetector.h"

#include "detect/FactionGate.h"
#include "detect/QuestLookup.h"
#include "state/CheckQueue.h"

#include <charconv>

namespace detect
{
	QuestStageDoneDetector::QuestStageDoneDetector(Emit a_emit) :
		Detector(std::move(a_emit))
	{
		s_instance = this;
	}

	QuestStageDoneDetector::~QuestStageDoneDetector()
	{
		s_instance = nullptr;
	}

	bool QuestStageDoneDetector::AddRow(const generated::CheckRow& a_row)
	{
		auto* quest = LookupQuest(a_row);
		if (!quest) {
			return false;
		}
		Goal goal{ a_row.key, quest->GetFormID(), {}, a_row.unlessFaction, a_row.unlessGoal };
		// The generator joins the stages with '|'. from_chars parses a number without allocating, like int(str).
		for (const auto part : std::views::split(a_row.text, '|')) {
			std::int32_t stage = -1;
			std::from_chars(part.data(), part.data() + part.size(), stage);
			if (stage >= 0) {
				goal.stages.push_back(stage);
			}
		}
		if (goal.stages.empty()) {
			REX::WARN("Check {}: quest_stage_done row has no stages, skipped", a_row.key);
			return false;
		}
		m_goals.push_back(std::move(goal));
		return true;
	}

	void QuestStageDoneDetector::Start()
	{
		if (!m_goals.empty()) {
			REX::INFO("QuestStageDone: {} quests for the Papyrus shim to poll", m_goals.size());
		}
	}

	std::vector<std::int32_t> QuestStageDoneDetector::PendingPairs()
	{
		std::vector<std::int32_t> out;
		const auto*               self = s_instance.load();
		if (!self || !self->m_inGame) {
			return out;
		}
		for (const auto& goal : self->m_goals) {
			if (state::CheckQueue::Contains(goal.key) || FactionGate::Blocked(goal.unless) ||
				FactionGate::BlockedByGoal(goal.unlessGoal, goal.key)) {
				continue;
			}
			for (const auto stage : goal.stages) {
				out.push_back(static_cast<std::int32_t>(goal.questFormID));
				out.push_back(stage);
			}
		}
		return out;
	}

	void QuestStageDoneDetector::ReportStageDone(std::uint32_t a_questFormID, std::int32_t a_stage)
	{
		auto* self = s_instance.load();
		if (!self || !self->m_inGame) {
			return;
		}
		for (const auto& goal : self->m_goals) {
			if (goal.questFormID == a_questFormID && std::ranges::find(goal.stages, a_stage) != goal.stages.end() &&
				!state::CheckQueue::Contains(goal.key) && !FactionGate::Blocked(goal.unless) &&
				!FactionGate::BlockedByGoal(goal.unlessGoal, goal.key)) {
				REX::INFO("QuestStageDone: quest 0x{:08X} stage {} done ({})", a_questFormID, a_stage, goal.key);
				self->emit(goal.key);
			}
		}
	}
}
