#include "detect/ActorKilledDetector.h"

namespace detect
{
	bool ActorKilledDetector::AddRow(const generated::CheckRow& a_row)
	{
		auto* dataHandler = RE::TESDataHandler::GetSingleton();
		auto* npc = dataHandler ? dataHandler->LookupForm<RE::TESNPC>(a_row.localId, a_row.plugin) : nullptr;
		if (!npc) {
			REX::WARN("Check {}: NPC {}:0x{:06X} ({}) not found, skipped", a_row.key, a_row.plugin, a_row.localId, a_row.edid);
			return false;
		}
		m_byNPC[npc].push_back(a_row.key);
		return true;
	}

	void ActorKilledDetector::Start()
	{
		if (m_byNPC.empty()) {
			return;
		}
		auto* source = RE::TESDeathEvent::GetEventSource();
		if (!source) {
			REX::ERROR("ActorKilled: death event source not found; kill checks are disabled");
			return;
		}
		source->RegisterSink(this);
		REX::INFO("ActorKilled: watching {} actors", m_byNPC.size());
	}

	RE::BSEventNotifyControl ActorKilledDetector::ProcessEvent(const RE::TESDeathEvent& a_event, RE::BSTEventSource<RE::TESDeathEvent>*)
	{
		if (!m_inGame || !a_event.dead || !a_event.actorDying) {
			return RE::BSEventNotifyControl::kContinue;
		}
		const auto it = m_byNPC.find(a_event.actorDying->GetObjectReference());
		if (it != m_byNPC.end()) {
			for (const auto key : it->second) {
				REX::INFO("ActorKilled: {} died", key);
				emit(key);
			}
		}
		return RE::BSEventNotifyControl::kContinue;
	}
}
