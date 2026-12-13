#include "deliver/SpawnTokenHandler.h"

#include "deliver/SpawnActorHandler.h"
#include "generated/SpawnPools.gen.h"
#include "net/Status.h"


namespace deliver
{
	namespace
	{
		// Collect the NPCs a form can give: itself if it is an NPC with the keyword (or no keyword is asked for),
		// or every entry of a leveled list, depth first. a_level: the highest entry level on the way down, the
		// lowest player level at which this branch can be picked. a_depth stops a list that contains itself.
		template <class Out>
		void Flatten(RE::TESForm* a_form, std::uint16_t a_level, const RE::BGSKeyword* a_keyword, Out& a_out, int a_depth = 0)
		{
			if (!a_form || a_depth > 8) {
				return;
			}
			if (auto* npc = a_form->As<RE::TESNPC>()) {
				// static_cast picks the keyword list among TESNPC's many base classes.
				if (!a_keyword || static_cast<const RE::BGSKeywordForm*>(npc)->HasKeyword(a_keyword)) {
					a_out.push_back({ npc, a_level });
				}
				return;
			}
			auto* list = a_form->As<RE::TESLevCharacter>();
			if (!list || !list->leveledLists) {
				return;
			}
			for (std::int8_t i = 0; i < list->baseListCount; ++i) {
				const auto& entry = list->leveledLists[i];
				Flatten(entry.form, std::max(a_level, entry.level), a_keyword, a_out, a_depth + 1);
			}
		}
	}

	RE::TESNPC* SpawnTokenHandler::Pick(const Token& a_token, std::uint16_t a_playerLevel, std::mt19937& a_rng)
	{
		// Sources with something at or below the player's level; if none (a very low level), every source,
		// taking its lowest level instead.
		std::vector<const Source*> usable;
		for (const auto& source : a_token.sources) {
			if (std::ranges::any_of(source.candidates, [&](const Candidate& c) { return c.level <= a_playerLevel; })) {
				usable.push_back(&source);
			}
		}
		const bool fallback = usable.empty();
		if (fallback) {
			for (const auto& source : a_token.sources) {
				usable.push_back(&source);
			}
		}
		if (usable.empty()) {
			return nullptr;
		}
		const auto* source = usable[std::uniform_int_distribution<std::size_t>(0, usable.size() - 1)(a_rng)];
		// The level to use within the source: the highest at or below the player's, or the lowest in fallback.
		std::uint16_t level = fallback ? std::numeric_limits<std::uint16_t>::max() : 0;
		for (const auto& c : source->candidates) {
			level = fallback ? std::min(level, c.level) : (c.level <= a_playerLevel ? std::max(level, c.level) : level);
		}
		std::vector<RE::TESNPC*> atLevel;
		for (const auto& c : source->candidates) {
			if (c.level == level) {
				atLevel.push_back(c.npc);
			}
		}
		REX::INFO("SpawnToken: player level {}: source {}, list level {}{}, {} candidate(s)", a_playerLevel, source->edid, level,
			fallback ? " (below every legendary entry: lowest used)" : "", atLevel.size());
		return atLevel[std::uniform_int_distribution<std::size_t>(0, atLevel.size() - 1)(a_rng)];
	}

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
		Token       token{ a_row.name, {} };
		std::size_t total = 0;
		for (const auto& spawn : generated::kSpawnPools) {
			if (spawn.pool != a_row.text) {
				continue;
			}
			const RE::BGSKeyword* keyword = nullptr;
			if (spawn.kwLocalId != 0) {
				keyword = dataHandler->LookupForm<RE::BGSKeyword>(spawn.kwLocalId, spawn.kwPlugin);
				if (!keyword) {
					// Without it the filter would let normal enemies through: leave the source out instead.
					REX::WARN("Item {}: keyword {} ({}:0x{:06X}) not found; source {} left out", a_row.key, spawn.kwEdid,
						spawn.kwPlugin, spawn.kwLocalId, spawn.edid);
					continue;
				}
			}
			auto*  actor = dataHandler->LookupForm(spawn.localId, spawn.plugin);
			Source source{ spawn.edid, {} };
			Flatten(actor, std::max<std::uint16_t>(spawn.minLevel, 1), keyword, source.candidates);  // min_level raises every entry
			if (source.candidates.empty()) {
				REX::WARN("Item {}: spawn {} ({}:0x{:06X}) gives no NPC{}; left out", a_row.key, spawn.edid, spawn.plugin,
					spawn.localId, keyword ? std::format(" with {}", spawn.kwEdid) : std::string{});
				continue;
			}
			total += source.candidates.size();
			token.sources.push_back(std::move(source));
		}
		if (token.sources.empty()) {
			REX::WARN("Item {}: spawn pool {} has nothing to spawn, skipped", a_row.key, a_row.text);
			return false;
		}
		REX::INFO("Item {}: token 0x{:08X} spawns from {} source(s), {} NPC entries, pool {}", a_row.key, form->GetFormID(),
			token.sources.size(), total, a_row.text);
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
		auto*        player = RE::PlayerCharacter::GetSingleton();
		const auto   level = static_cast<std::uint16_t>(std::max<std::int16_t>(player ? player->GetLevel() : 1, 1));
		auto*        pick = Pick(it->second, level, rng);
		if (!pick) {
			REX::ERROR("SpawnToken: {} used but nothing to spawn", it->second.name);
			return RE::BSEventNotifyControl::kContinue;
		}
		SpawnActorHandler::Enqueue(pick, 1);
		REX::INFO("SpawnToken: {} used; spawning {} (0x{:08X})", it->second.name, pick->GetFullName(), pick->GetFormID());
		net::Status::Notify(std::format("A {} is coming for you.", pick->GetFullName()));
		return RE::BSEventNotifyControl::kContinue;
	}
}
