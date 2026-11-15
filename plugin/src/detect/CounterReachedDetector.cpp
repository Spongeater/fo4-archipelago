#include "detect/CounterReachedDetector.h"

#include "generated/Counters.gen.h"
#include "state/CheckQueue.h"
#include "state/Counters.h"

#include <charconv>
#include <set>

namespace detect
{
	CounterReachedDetector::CounterReachedDetector(Emit a_emit) :
		Detector(std::move(a_emit))
	{
		s_instance = this;
	}

	CounterReachedDetector::~CounterReachedDetector()
	{
		s_instance = nullptr;
	}

	bool CounterReachedDetector::AddRow(const generated::CheckRow& a_row)
	{
		if (a_row.text.empty() || a_row.value < 1) {
			REX::WARN("Check {}: counter_reached row needs a counter and a count, skipped", a_row.key);
			return false;
		}
		m_goals.push_back({ a_row.key, a_row.text, static_cast<std::uint32_t>(a_row.value) });
		return true;
	}

	void CounterReachedDetector::Start()
	{
		auto* dataHandler = RE::TESDataHandler::GetSingleton();
		for (const auto& row : generated::kCounterSources) {
			auto* quest = dataHandler ? dataHandler->LookupForm<RE::TESQuest>(row.localId, row.plugin) : nullptr;
			if (!quest) {
				REX::WARN("Counter {}: quest {}:0x{:06X} ({}) not found, skipped", row.counter, row.plugin, row.localId, row.edid);
				continue;
			}
			Source source{ row.counter, row.edid, {} };
			for (const auto part : std::views::split(row.stages, '|')) {
				std::int32_t stage = -1;
				std::from_chars(part.data(), part.data() + part.size(), stage);  // like int(str), without allocating
				if (stage >= 0) {
					source.stages.push_back(stage);
				}
			}
			m_sources[quest->GetFormID()] = std::move(source);
		}
		if (!m_goals.empty()) {
			REX::INFO("CounterReached: {} counted checks, {} quests feeding counters", m_goals.size(), m_sources.size());
		}
	}

	void CounterReachedDetector::OnPreLoad()
	{
		m_inGame = false;
		std::scoped_lock lock(m_lock);
		m_counted.clear();  // a quest mid-run in the next save is treated as not yet counted
	}

	void CounterReachedDetector::OnGameLoaded()
	{
		m_inGame = true;
		// Catch-up: counters come back from the co-save; send any goal they already reach.
		std::set<std::string_view> counters;
		for (const auto& goal : m_goals) {
			counters.insert(goal.counter);
		}
		for (const auto counter : counters) {
			const auto value = state::Counters::Get(counter);
			REX::INFO("CounterReached: {} = {}", counter, value);
			EmitReached(counter, value);
		}
	}

	std::vector<std::int32_t> CounterReachedDetector::CountedQuestIDs()
	{
		std::vector<std::int32_t> out;
		const auto*               self = s_instance.load();
		if (!self || !self->m_inGame || self->m_goals.empty()) {
			return out;
		}
		for (const auto& [formID, source] : self->m_sources) {
			out.push_back(static_cast<std::int32_t>(formID));
		}
		return out;
	}

	void CounterReachedDetector::ReportStageSet(std::uint32_t a_questFormID, std::int32_t a_stage)
	{
		auto* self = s_instance.load();
		if (!self || !self->m_inGame) {
			return;
		}
		const auto it = self->m_sources.find(a_questFormID);
		if (it == self->m_sources.end()) {
			return;
		}
		const auto& source = it->second;
		const bool  completion = std::ranges::find(source.stages, a_stage) != source.stages.end();
		{
			std::scoped_lock lock(self->m_lock);
			auto&            counted = self->m_counted[a_questFormID];
			REX::INFO("CounterReached: {} [0x{:08X}] stage {}{}", source.edid, a_questFormID, a_stage,
				completion ? (counted ? " (completion, already counted this run)" : " (completion)") : "");
			if (!completion) {
				counted = false;  // a new run has started
				return;
			}
			if (counted) {
				return;
			}
			counted = true;
		}
		const auto value = state::Counters::Add(source.counter);
		REX::INFO("CounterReached: {} is now {}", source.counter, value);
		self->EmitReached(source.counter, value);
	}

	void CounterReachedDetector::EmitReached(std::string_view a_counter, std::uint32_t a_value)
	{
		for (const auto& goal : m_goals) {
			if (goal.counter == a_counter && a_value >= goal.target && !state::CheckQueue::Contains(goal.key)) {
				emit(goal.key);
			}
		}
	}
}
