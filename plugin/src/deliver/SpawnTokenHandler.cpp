#include "deliver/SpawnTokenHandler.h"

#include "deliver/SpawnActorHandler.h"
#include "generated/SpawnPools.gen.h"

#include <random>

namespace deliver
{
	bool SpawnTokenHandler::AddRow(const generated::ItemRow& a_row)
	{
		auto* dataHandler = RE::TESDataHandler::GetSingleton();
		if (!dataHandler) {
			return false;
		}
		auto* form = dataHandler->LookupForm(a_row.localId, a_row.plugin);
		if (!form || !form->IsBoundObject()) {
			REX::WARN("Item {}: token {}:0x{:06X} not found or not an inventory object, skipped", a_row.key, a_row.plugin, a_row.localId);
			return false;
		}
		Token token{ a_row.name, {} };
		for (const auto& spawn : generated::kSpawnPools) {
			if (spawn.pool != a_row.text) {
				continue;
			}
			auto* actor = dataHandler->LookupForm(spawn.localId, spawn.plugin);
			if (actor && (actor->Is(RE::ENUM_FORM_ID::kLVLN) || actor->Is(RE::ENUM_FORM_ID::kNPC_))) {
				token.pool.push_back(actor);
			} else {
				REX::WARN("Item {}: spawn {} ({}:0x{:06X}) not found or not an actor, left out", a_row.key, spawn.edid, spawn.plugin, spawn.localId);
			}
		}
		if (token.pool.empty()) {
			REX::WARN("Item {}: spawn pool {} has nothing to spawn, skipped", a_row.key, a_row.text);
			return false;
		}
		REX::INFO("Item {}: token 0x{:08X} spawns one of {} from pool {}", a_row.key, form->GetFormID(), token.pool.size(), a_row.text);
		m_objects.emplace(a_row.key, static_cast<RE::TESBoundObject*>(form));
		m_byFormID.insert_or_assign(form->GetFormID(), std::move(token));
		if (!m_sinkAdded) {
			if (auto* source = RE::TESEquipEvent::GetEventSource()) {
				source->RegisterSink(this);
				m_sinkAdded = true;
			} else {
				REX::ERROR("SpawnToken: equip event source not found; tokens cannot be spent");
			}
		}
		return true;
	}

	void SpawnTokenHandler::Deliver(const generated::ItemRow& a_row)
	{
		const auto it = m_objects.find(a_row.key);
		auto*      player = RE::PlayerCharacter::GetSingleton();
		if (it == m_objects.end() || !player) {
			return;
		}
		player->AddObjectToContainer(it->second, nullptr, a_row.count, nullptr, RE::ITEM_REMOVE_REASON::kNone);
	}

	RE::BSEventNotifyControl SpawnTokenHandler::ProcessEvent(const RE::TESEquipEvent& a_event, RE::BSTEventSource<RE::TESEquipEvent>*)
	{
		if (!a_event.equipped || !a_event.actor || !a_event.actor->IsPlayerRef()) {
			return RE::BSEventNotifyControl::kContinue;
		}
		const auto it = m_byFormID.find(a_event.baseObject);
		if (it == m_byFormID.end()) {
			return RE::BSEventNotifyControl::kContinue;
		}
		// A fresh engine per use, seeded from the clock plus a counter: two uses in one tick still differ.
		std::mt19937 rng(static_cast<std::uint32_t>(std::chrono::steady_clock::now().time_since_epoch().count()) + m_seed++);
		const auto&  pool = it->second.pool;
		auto*        pick = pool[std::uniform_int_distribution<std::size_t>(0, pool.size() - 1)(rng)];
		SpawnActorHandler::Enqueue(pick, 1);
		REX::INFO("SpawnToken: {} used; spawning 0x{:08X}", it->second.name, pick->GetFormID());
		return RE::BSEventNotifyControl::kContinue;
	}
}
