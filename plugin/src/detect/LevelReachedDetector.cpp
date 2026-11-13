#include "detect/LevelReachedDetector.h"

namespace detect
{
	bool LevelReachedDetector::AddRow(const generated::CheckRow& a_row)
	{
		if (a_row.value < 1) {
			REX::WARN("Check {}: level_reached row has no level, skipped", a_row.key);
			return false;
		}
		m_goals.push_back({ a_row.value, a_row.key });
		return true;
	}

	void LevelReachedDetector::Start()
	{
		if (m_goals.empty()) {
			return;
		}
		auto* source = RE::LevelIncrease::GetEventSource();
		if (!source) {
			REX::ERROR("LevelReached: level-up event source not found; level checks only fire on load");
			return;
		}
		source->RegisterSink(this);
		REX::INFO("LevelReached: watching {} level goals", m_goals.size());
	}

	void LevelReachedDetector::OnGameLoaded()
	{
		m_inGame = true;
		if (m_goals.empty()) {
			return;
		}
		// Reading the player's level touches game state, so it runs as a game task.
		F4SE::GetTaskInterface()->AddTask([this] {
			auto* player = RE::PlayerCharacter::GetSingleton();
			if (!player || !m_inGame) {
				return;
			}
			const std::int32_t level = player->GetLevel();
			REX::INFO("LevelReached: catch-up scan, player is level {}", level);
			FireUpTo(level);
		});
	}

	RE::BSEventNotifyControl LevelReachedDetector::ProcessEvent(const RE::LevelIncrease::Event& a_event, RE::BSTEventSource<RE::LevelIncrease::Event>*)
	{
		if (m_inGame) {
			REX::INFO("LevelReached: level up to {}", a_event.newLevel);
			FireUpTo(static_cast<std::int32_t>(a_event.newLevel));
		}
		return RE::BSEventNotifyControl::kContinue;
	}

	void LevelReachedDetector::FireUpTo(std::int32_t a_level)
	{
		for (const auto& goal : m_goals) {
			if (a_level >= goal.level) {
				emit(goal.key);
			}
		}
	}
}
