#include "deliver/CollectibleHandler.h"

#include "deliver/OwnDelivery.h"
#include "state/CheckQueue.h"
#include "state/StripSet.h"

namespace deliver
{
	namespace
	{
		constexpr auto kWatchTime = std::chrono::seconds(30);  // long enough for a Pip-Boy glance after a pickup

		RE::ActorValueInfo* StatByName(std::string_view a_name)
		{
			auto* av = RE::ActorValue::GetSingleton();
			if (!av) {
				return nullptr;
			}
			// A small lookup table instead of a long if/else chain (like a GDScript Dictionary of names).
			const std::pair<std::string_view, RE::ActorValueInfo*> stats[]{
				{ "Strength"sv, av->strength }, { "Perception"sv, av->perception }, { "Endurance"sv, av->endurance },
				{ "Charisma"sv, av->charisma }, { "Intelligence"sv, av->intelligence }, { "Agility"sv, av->agility },
				{ "Luck"sv, av->luck },
			};
			for (const auto& [name, info] : stats) {
				if (name == a_name) {
					return info;
				}
			}
			return nullptr;
		}

		std::uint8_t Rank(RE::PlayerCharacter* a_player, RE::BGSPerk* a_perk)
		{
			return a_player->GetPerkRank(a_perk);
		}

		// Set a perk to an exact number of ranks. RemovePerk takes every rank (spike 6c-0), so going down
		// means removing and adding back. Which rank AddPerk's argument means is not confirmed yet, so this
		// tries "0-based index of the rank to reach" first, then adds one rank at a time, and logs what worked.
		bool SetPerkRank(RE::PlayerCharacter* a_player, RE::BGSPerk* a_perk, std::uint8_t a_target)
		{
			auto current = Rank(a_player, a_perk);
			if (current == a_target) {
				return true;
			}
			if (a_target < current) {
				a_player->RemovePerk(a_perk);
				current = Rank(a_player, a_perk);
				if (a_target == 0) {
					return current == 0;
				}
			}
			a_player->AddPerk(a_perk, static_cast<std::uint8_t>(a_target - 1));
			if (Rank(a_player, a_perk) == a_target) {
				return true;
			}
			// Fallback: one rank per call, passing the current rank. Stops if a call changes nothing.
			for (int guard = 0; guard < 16 && Rank(a_player, a_perk) < a_target; ++guard) {
				const auto before = Rank(a_player, a_perk);
				a_player->AddPerk(a_perk, before);
				if (Rank(a_player, a_perk) == before) {
					break;
				}
			}
			const auto now = Rank(a_player, a_perk);
			REX::INFO("Collectible: perk 0x{:08X} needed the rank-by-rank fallback, now rank {} (wanted {})",
				a_perk->GetFormID(), now, a_target);
			return now == a_target;
		}
	}

	bool CollectibleHandler::AddRow(const generated::ItemRow& a_row)
	{
		auto* dataHandler = RE::TESDataHandler::GetSingleton();
		auto* form = dataHandler ? dataHandler->LookupForm(a_row.localId, a_row.plugin) : nullptr;
		if (!form || !form->IsBoundObject()) {
			REX::WARN("Item {}: collectible {}:0x{:06X} not found or not an inventory object, skipped", a_row.key, a_row.plugin, a_row.localId);
			return false;
		}
		Bonus bonus{ a_row.name, static_cast<RE::TESBoundObject*>(form), nullptr, nullptr, a_row.count };
		if (!a_row.perkPlugin.empty()) {
			bonus.perk = dataHandler->LookupForm<RE::BGSPerk>(a_row.perkLocalId, a_row.perkPlugin);
		} else {
			bonus.stat = StatByName(a_row.actorValue);
		}
		if (!bonus.perk && !bonus.stat) {
			REX::WARN("Item {}: bonus perk {}:0x{:06X} / stat '{}' not found, skipped", a_row.key, a_row.perkPlugin, a_row.perkLocalId, a_row.actorValue);
			return false;
		}
		// unordered_map keeps each element at a fixed address, so the pointer in m_byLink stays valid.
		auto& stored = m_byKey.insert_or_assign(a_row.key, bonus).first->second;
		m_byLink[a_row.link] = &stored;

		if (!m_sinkAdded) {
			m_sinkAdded = true;
			state::CheckQueue::AddSink([this](std::string_view a_key) { OnCheck(a_key); });
		}
		return true;
	}

	// Runs on the thread that fired the check. For collectibles that is the game thread (the item detector's
	// container-changed event, or its catch-up task), so reading the player here is safe.
	void CollectibleHandler::OnCheck(std::string_view a_key)
	{
		const auto it = m_byLink.find(a_key);
		if (it == m_byLink.end()) {
			return;
		}
		const auto* bonus = it->second;
		if (!state::StripSet::Contains(a_key)) {
			REX::INFO("Collectible: {} keeps its bonus ({})", bonus->name,
				state::StripSet::Known() ? "not an item in this seed" : "not connected to this seed yet");
			return;
		}
		auto* player = RE::PlayerCharacter::GetSingleton();
		if (!player) {
			return;
		}
		const float baseline = bonus->perk ? static_cast<float>(Rank(player, bonus->perk)) : player->GetBaseActorValue(*bonus->stat);
		std::scoped_lock lock(m_lock);
		m_watches.push_back({ bonus, baseline, std::chrono::steady_clock::now() + kWatchTime });
	}

	void CollectibleHandler::Update()
	{
		auto* player = RE::PlayerCharacter::GetSingleton();
		if (!player) {
			return;
		}
		std::scoped_lock lock(m_lock);
		const auto now = std::chrono::steady_clock::now();
		// std::erase_if removes every element for which the lambda returns true.
		std::erase_if(m_watches, [&](const Watch& a_watch) {
			const auto& b = *a_watch.bonus;
			if (b.perk) {
				const auto rank = Rank(player, b.perk);
				if (rank > a_watch.baseline) {
					const bool ok = SetPerkRank(player, b.perk, static_cast<std::uint8_t>(rank - 1));
					REX::INFO("Strip: {}: perk rank {} -> {}{}", b.name, rank, Rank(player, b.perk), ok ? "" : " (FAILED)");
					return true;
				}
			} else {
				const float value = player->GetBaseActorValue(*b.stat);
				if (value > a_watch.baseline) {
					player->SetBaseActorValue(*b.stat, value - 1.0F);
					REX::INFO("Strip: {}: base stat {} -> {}", b.name, value, player->GetBaseActorValue(*b.stat));
					return true;
				}
			}
			if (now > a_watch.deadline) {
				REX::WARN("Strip: {}: no bonus appeared within {} s; nothing taken back", b.name, kWatchTime.count());
				return true;
			}
			return false;
		});
	}

	void CollectibleHandler::Deliver(const generated::ItemRow& a_row)
	{
		auto*      player = RE::PlayerCharacter::GetSingleton();
		const auto it = m_byKey.find(a_row.key);
		if (!player || it == m_byKey.end()) {
			return;
		}
		const auto& b = it->second;
		if (b.count > 0) {
			OwnDelivery::Expect(b.object->GetFormID(), b.count);  // not a pickup: no check, no strip
			player->AddObjectToContainer(b.object, nullptr, b.count, nullptr, RE::ITEM_REMOVE_REASON::kNone);
		}
		if (b.perk) {
			const auto before = Rank(player, b.perk);
			const bool ok = SetPerkRank(player, b.perk, static_cast<std::uint8_t>(before + 1));
			REX::INFO("Collectible: {}: perk rank {} -> {}{}", b.name, before, Rank(player, b.perk), ok ? "" : " (FAILED)");
		} else {
			const float before = player->GetBaseActorValue(*b.stat);
			player->SetBaseActorValue(*b.stat, before + 1.0F);
			REX::INFO("Collectible: {}: base stat {} -> {}", b.name, before, player->GetBaseActorValue(*b.stat));
		}
		// A pickup of the same bonus still being watched must not take this grant back: raise its baseline.
		std::scoped_lock lock(m_lock);
		for (auto& w : m_watches) {
			if (w.bonus == &b || (b.perk && w.bonus->perk == b.perk) || (b.stat && w.bonus->stat == b.stat)) {
				w.baseline += 1.0F;
			}
		}
	}

	void CollectibleHandler::OnPreLoad()
	{
		OwnDelivery::Clear();
		std::scoped_lock lock(m_lock);
		if (!m_watches.empty()) {
			REX::WARN("Strip: {} watch(es) dropped by a load", m_watches.size());
			m_watches.clear();
		}
	}
}
