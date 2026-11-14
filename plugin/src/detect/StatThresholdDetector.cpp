#include "detect/StatThresholdDetector.h"

#include "state/CheckQueue.h"

namespace detect
{
	StatThresholdDetector::StatThresholdDetector(Emit a_emit) :
		Detector(std::move(a_emit))
	{
		s_instance = this;
	}

	StatThresholdDetector::~StatThresholdDetector()
	{
		s_instance = nullptr;
	}

	bool StatThresholdDetector::AddRow(const generated::CheckRow& a_row)
	{
		if (a_row.text.empty() || a_row.value < 1) {
			REX::WARN("Check {}: stat_threshold row needs stats and a count, skipped", a_row.key);
			return false;
		}
		Goal goal{ a_row.key, {}, a_row.value };
		// The generator joins the labels with '|'. std::views::split walks the pieces between separators.
		for (const auto part : std::views::split(a_row.text, '|')) {
			goal.stats.emplace_back(part.begin(), part.end());
		}
		m_goals.push_back(std::move(goal));
		return true;
	}

	void StatThresholdDetector::Start()
	{
		if (!m_goals.empty()) {
			REX::INFO("StatThreshold: {} stat goals for the Papyrus shim to poll", m_goals.size());
		}
	}

	void StatThresholdDetector::OnPreLoad()
	{
		m_inGame = false;
		std::scoped_lock lock(m_lock);
		m_values.clear();  // the next save has its own stats
		m_logged.clear();
	}

	std::vector<std::string> StatThresholdDetector::StatsToWatch()
	{
		const auto* self = s_instance.load();
		if (!self || !self->m_inGame) {
			return {};
		}
		std::set<std::string> names;  // each label once, even if several rows use it
		for (const auto& goal : self->m_goals) {
			if (!state::CheckQueue::Contains(goal.key)) {
				names.insert(goal.stats.begin(), goal.stats.end());
			}
		}
		return { names.begin(), names.end() };
	}

	void StatThresholdDetector::ReportStat(std::string_view a_name, std::int32_t a_value)
	{
		auto* self = s_instance.load();
		if (!self || !self->m_inGame) {
			return;
		}
		std::vector<std::string_view> reached;
		{
			std::scoped_lock lock(self->m_lock);
			self->m_values[std::string(a_name)] = a_value;
			for (const auto& goal : self->m_goals) {
				if (std::ranges::find(goal.stats, a_name) == goal.stats.end() || state::CheckQueue::Contains(goal.key)) {
					continue;  // this report does not change the goal, or it already fired
				}
				std::int64_t sum = 0;
				bool         complete = true;  // every stat of the goal has been reported at least once
				for (const auto& stat : goal.stats) {
					const auto it = self->m_values.find(stat);
					if (it == self->m_values.end()) {
						complete = false;
						break;
					}
					sum += it->second;
				}
				if (!complete) {
					continue;
				}
				if (sum >= goal.target) {
					REX::INFO("StatThreshold: {} reached {}/{}", goal.key, sum, goal.target);
					reached.push_back(goal.key);
				} else if (self->m_logged.insert(goal.key).second) {  // .second: true only the first time
					REX::INFO("StatThreshold: {} at {}/{}", goal.key, sum, goal.target);
				}
			}
		}
		for (const auto key : reached) {
			self->emit(key);  // outside the lock: emit runs the queue's sinks
		}
	}
}
