#pragma once

#include "detect/Detector.h"
#include "detect/QuestWatcher.h"

#include <memory>

namespace detect
{
	// Rule kind "quest_completed": fires when the quest's completed flag is set.
	class QuestCompletedDetector final : public Detector
	{
	public:
		// UNVERIFIED in-game: CommonLibF4 leaves the quest flags unnamed. Skyrim's layout puts
		// "completed" at 0x0002. The watcher logs raw flags so the phase 1 test can confirm it.
		static constexpr std::uint16_t kCompletedFlag = 0x0002;

		QuestCompletedDetector(Emit a_emit, std::shared_ptr<QuestWatcher> a_watcher);

		[[nodiscard]] std::string_view Kind() const override { return "quest_completed"sv; }

		bool AddRow(const generated::CheckRow& a_row) override;
		void Start() override { m_watcher->Start(); }
		void OnPreLoad() override { m_watcher->Pause(); }
		void OnGameLoaded() override { m_watcher->Resume(); }
		void Stop() override { m_watcher->Stop(); }

	private:
		std::shared_ptr<QuestWatcher> m_watcher;  // shared with the other quest detectors
	};
}
