#pragma once

#include "detect/Detector.h"

#include <atomic>
#include <unordered_map>

namespace detect
{
	// Rule kind "companion_active": fires when the row's companion (an NPC_ record; game.also adds more records
	// of the same companion, like Curie's two bodies) is the player's current companion. Followers live in
	// FollowersScript, which C++ cannot read, so the Papyrus shim reports the current companion and the current
	// Dogmeat slot every few seconds (base NPC form IDs, through papyrus::Natives).
	class CompanionActiveDetector final : public Detector
	{
	public:
		explicit CompanionActiveDetector(Emit a_emit);
		~CompanionActiveDetector() override;

		[[nodiscard]] std::string_view Kind() const override { return "companion_active"sv; }

		bool AddRow(const generated::CheckRow& a_row) override;
		void Start() override;
		void OnPreLoad() override { m_inGame = false; }
		void OnGameLoaded() override { m_inGame = true; }

		// For the Papyrus natives (any thread).
		static std::vector<std::uint32_t> WatchedBases();  // every listed companion record
		static void                       ReportCurrent(std::uint32_t a_baseFormID);

	private:
		std::unordered_map<std::uint32_t, std::vector<std::string_view>> m_keysByBase;  // filled at data ready, read-only afterwards
		std::atomic<bool>                                                m_inGame{ false };

		static inline std::atomic<CompanionActiveDetector*> s_instance{ nullptr };
	};
}
