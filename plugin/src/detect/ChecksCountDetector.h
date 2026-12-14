#pragma once

#include "detect/Detector.h"

#include <atomic>
#include <mutex>

namespace detect
{
	// Rule kind "checks_count": fires once rule.count of the checks in rule.checks (the row's text, '|'-separated)
	// have fired, for achievements made of other checks (Push Back the Fog: 3 of the 4 Far Harbor workshops).
	// Checks fire whether or not they are locations in this seed, so the count does not depend on options.
	// Listens to state::CheckQueue and rescans on load, like CheckSentDetector.
	class ChecksCountDetector final : public Detector
	{
	public:
		explicit ChecksCountDetector(Emit a_emit) :
			Detector(std::move(a_emit))
		{}

		[[nodiscard]] std::string_view Kind() const override { return "checks_count"sv; }

		bool AddRow(const generated::CheckRow& a_row) override;
		void Start() override;
		void OnPreLoad() override { m_inGame = false; }
		void OnGameLoaded() override;

	private:
		struct Watch
		{
			std::string_view              key;      // the check this row sends
			std::vector<std::string_view> sources;  // the checks it counts
			std::int32_t                  needed;   // how many of them must have fired
		};
		void Scan();

		std::vector<Watch> m_watches;  // filled at data ready, read-only afterwards
		std::atomic<bool>  m_inGame{ false };
		std::mutex         m_scanLock;  // one scan at a time; emitting re-enters through the queue's sink
		bool               m_scanning{ false };
	};
}
