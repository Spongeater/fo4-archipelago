#include "detect/KillCountDetector.h"

#include "state/Counters.h"

namespace detect
{
	namespace
	{
		constexpr int kEventsToLog = 5;  // first death events after each load, for checking the event's fields

		const char* RaceName(const RE::TESRace* a_race)
		{
			return a_race ? a_race->GetFormEditorID() : "(none)";
		}
	}

	bool KillCountDetector::AddRow(const generated::CheckRow& a_row)
	{
		if (a_row.value < 1) {
			REX::WARN("Check {}: kill_count row has no count, skipped", a_row.key);
			return false;
		}
		auto* dataHandler = RE::TESDataHandler::GetSingleton();
		auto* race = dataHandler ? dataHandler->LookupForm<RE::TESRace>(a_row.localId, a_row.plugin) : nullptr;
		if (!race) {
			REX::WARN("Check {}: race {}:0x{:06X} ({}) not found, skipped", a_row.key, a_row.plugin, a_row.localId, a_row.edid);
			return false;
		}
		// One row per race; rows of the same key share one target and one counter.
		m_targets[a_row.key] = static_cast<std::uint32_t>(a_row.value);
		m_byRace[race].push_back(a_row.key);
		return true;
	}

	void KillCountDetector::Start()
	{
		if (m_targets.empty()) {
			return;
		}
		auto* source = RE::TESDeathEvent::GetEventSource();
		if (!source) {
			REX::ERROR("KillCount: death event source not found; kill checks are disabled");
			return;
		}
		source->RegisterSink(this);
		REX::INFO("KillCount: watching {} kill goals over {} races", m_targets.size(), m_byRace.size());
	}

	void KillCountDetector::OnGameLoaded()
	{
		m_eventsLogged = 0;
		m_inGame = true;
		// Counters come from the co-save, so a goal reached earlier fires again here (the queue ignores repeats).
		for (const auto& [key, target] : m_targets) {
			const auto count = state::Counters::Get(key);
			REX::INFO("KillCount: {} at {}/{}", key, count, target);
			if (count >= target) {
				emit(key);
			}
		}
	}

	RE::BSEventNotifyControl KillCountDetector::ProcessEvent(const RE::TESDeathEvent& a_event, RE::BSTEventSource<RE::TESDeathEvent>*)
	{
		if (!m_inGame) {
			return RE::BSEventNotifyControl::kContinue;
		}
		auto*      victim = a_event.actorDying ? a_event.actorDying->As<RE::Actor>() : nullptr;
		const bool byPlayer = a_event.actorKiller && a_event.actorKiller->IsPlayerRef();
		const auto race = victim ? victim->race : nullptr;

		if (m_eventsLogged.fetch_add(1) < kEventsToLog) {
			REX::INFO("KillCount: death event, race {}, dead={}, killed by player={}", RaceName(race), a_event.dead, byPlayer);
		}
		// The game sends one event when an actor starts dying (dead=false) and one when it is dead.
		// Count only the second, so each kill counts once.
		if (!a_event.dead || !byPlayer || !race) {
			return RE::BSEventNotifyControl::kContinue;
		}
		const auto it = m_byRace.find(race);
		if (it == m_byRace.end()) {
			return RE::BSEventNotifyControl::kContinue;
		}
		for (const auto key : it->second) {
			const auto count = state::Counters::Add(key);
			const auto target = m_targets.at(key);  // at(): read-only lookup, never inserts
			REX::INFO("KillCount: {} {}/{} ({})", key, count, target, RaceName(race));
			if (count >= target) {
				emit(key);
			}
		}
		return RE::BSEventNotifyControl::kContinue;
	}
}
