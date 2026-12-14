#include "detect/ChecksCountDetector.h"

#include "state/CheckQueue.h"

namespace detect
{
	bool ChecksCountDetector::AddRow(const generated::CheckRow& a_row)
	{
		Watch watch{ a_row.key, {}, a_row.value };
		// std::views::split cuts "a|b|c" lazily, like GDScript's "a|b|c".split("|").
		for (const auto part : std::views::split(a_row.text, '|')) {
			watch.sources.emplace_back(std::to_address(part.begin()), static_cast<std::size_t>(std::ranges::distance(part)));
		}
		if (watch.sources.empty() || watch.needed <= 0) {
			REX::WARN("Check {}: checks_count row needs checks and a count, skipped", a_row.key);
			return false;
		}
		m_watches.push_back(std::move(watch));
		return true;
	}

	void ChecksCountDetector::Start()
	{
		if (m_watches.empty()) {
			return;
		}
		REX::INFO("ChecksCount: {} row(s)", m_watches.size());
		state::CheckQueue::AddSink([this](std::string_view) { Scan(); });
	}

	void ChecksCountDetector::OnGameLoaded()
	{
		m_inGame = true;
		Scan();  // checks loaded from the co-save do not reach the queue's sinks
	}

	void ChecksCountDetector::Scan()
	{
		if (!m_inGame) {
			return;
		}
		std::vector<std::string_view> fire;
		{
			std::scoped_lock lock(m_scanLock);
			if (m_scanning) {
				return;  // a scan is emitting; its own keys arrive here through the sink
			}
			m_scanning = true;
			for (const auto& w : m_watches) {
				if (state::CheckQueue::Contains(w.key)) {
					continue;
				}
				const auto done = std::ranges::count_if(w.sources, [](std::string_view a_key) { return state::CheckQueue::Contains(a_key); });
				if (done >= w.needed) {
					fire.push_back(w.key);
				}
			}
		}
		for (const auto key : fire) {
			REX::INFO("ChecksCount: {} reached its count", key);
			emit(key);
		}
		std::scoped_lock lock(m_scanLock);
		m_scanning = false;
	}
}
