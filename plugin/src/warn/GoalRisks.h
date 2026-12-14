#pragma once

// Goal-risk notice (phase 9d). The rows come from data/logic/goal_risks.json (generated::kGoalRisks): something
// the player did that may make a chosen goal impossible on this save, with no kick-out global to watch (for
// example the Brotherhood wiping out Acadia before Far Harbor's main quest ends). The Papyrus shim polls the
// rows' quest stages with the other IsStageDone pairs; when one is done, the seed's goals include the row's goal
// and its unlessCheck has not fired, the message is shown once per loaded save. Nothing is undone or sent.
namespace warn::GoalRisks
{
	// Flat (quest form ID, stage, ...) pairs for the shim to check, appended to the detectors' pairs.
	// Empty until this save has been connected once (the goals are not known before).
	std::vector<std::int32_t> PendingPairs();

	// The shim saw IsStageDone turn true for a pair (any pair: those of other rows are ignored).
	void ReportStageDone(std::uint32_t a_questFormID, std::int32_t a_stage);

	// The message to show now, or "" (nothing new). Papyrus thread.
	std::string TakeNotice();

	// A save starts loading: the next save may show its notice again.
	void OnPreLoad();
}
