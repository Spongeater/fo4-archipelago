#pragma once

#include "detect/Detector.h"

#include <atomic>
#include <mutex>

namespace detect
{
	// Rule kind "check_sent": fires when another check (rule.check, the row's text) has fired, for checks
	// that die with it: Banished from the Institute takes the Institute's quests down. Honors
	// rule.unless_faction and rule.unless_goal (detect/FactionGate). Listens to state::CheckQueue; on load, and whenever any new
	// check fires, it rescans, so a trigger blocked while the faction was unknown fires later.
	class CheckSentDetector final : public Detector
	{
	public:
		explicit CheckSentDetector(Emit a_emit) :
			Detector(std::move(a_emit))
		{}

		[[nodiscard]] std::string_view Kind() const override { return "check_sent"sv; }

		bool AddRow(const generated::CheckRow& a_row) override;
		void Start() override;
		void OnPreLoad() override { m_inGame = false; }
		void OnGameLoaded() override;

	private:
		struct Watch
		{
			std::string_view key;     // the check this row sends
			std::string_view source;  // the check whose sending fires it
			std::string_view unless;      // rule.unless_faction, '|'-separated
			bool             unlessGoal;  // rule.unless_goal
		};
		void Scan();

		std::vector<Watch> m_watches;  // filled at data ready, read-only afterwards
		std::atomic<bool>  m_inGame{ false };
		std::mutex         m_scanLock;  // one scan at a time; emitting re-enters through the queue's sink
		bool               m_scanning{ false };
	};
}
