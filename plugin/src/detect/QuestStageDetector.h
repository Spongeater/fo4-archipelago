#pragma once

#include "detect/Detector.h"
#include "detect/QuestWatcher.h"

#include <memory>

namespace detect
{
	// Rule kind "quest_stage": fires when the quest's current stage reaches the row's stage.
	// For quests with no clean completion (Shattered). v1 compares currentStage >= target,
	// which assumes the quest's stages only move forward. Phase 5 may switch to GetStageDone.
	class QuestStageDetector final : public Detector
	{
	public:
		QuestStageDetector(Emit a_emit, std::shared_ptr<QuestWatcher> a_watcher);

		[[nodiscard]] std::string_view Kind() const override { return "quest_stage"sv; }

		bool AddRow(const generated::CheckRow& a_row) override;
		void Start() override { m_watcher->Start(); }
		void OnPreLoad() override { m_watcher->Pause(); }
		void OnGameLoaded() override { m_watcher->Resume(); }
		void Stop() override { m_watcher->Stop(); }

	private:
		std::shared_ptr<QuestWatcher> m_watcher;
	};
}
