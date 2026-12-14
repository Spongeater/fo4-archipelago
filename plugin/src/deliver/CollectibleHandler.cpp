#include "deliver/CollectibleHandler.h"

#include "deliver/OwnDelivery.h"
#include "state/Pickups.h"
#include "state/StripSet.h"

namespace deliver
{
	namespace
	{
		constexpr auto kWatchTime = std::chrono::seconds(30);  // long enough for a Pip-Boy glance after a pickup
		constexpr auto kFixStep = std::chrono::seconds(1);     // wait this long after a perk call before the next
		constexpr auto kFixTime = std::chrono::seconds(15);    // give up on a perk change after this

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
			bonus.stat = StatByName(a_row.text);
		}
		if (!bonus.perk && !bonus.stat) {
			REX::WARN("Item {}: bonus perk {}:0x{:06X} / stat '{}' not found, skipped", a_row.key, a_row.perkPlugin, a_row.perkLocalId, a_row.text);
			return false;
		}
		// unordered_map keeps each element at a fixed address, so the pointer in m_byLink stays valid.
		auto& stored = m_byKey.insert_or_assign(a_row.key, bonus).first->second;
		m_byLink[a_row.link] = &stored;

		if (!m_sinkAdded) {
			m_sinkAdded = true;
			state::Pickups::AddSink([this](std::string_view a_key) { OnPickup(a_key); });
		}
		return true;
	}

	// Runs on the thread of the item detector's container-changed event (the game's), so reading the player
	// here is safe. Called for every pickup, not only the first: a dropped delivered copy picked up again
	// also runs the game's bonus script (6c test).
	void CollectibleHandler::OnPickup(std::string_view a_key)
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

	void CollectibleHandler::SetPerkRank(RE::BGSPerk* a_perk, std::string_view a_name, std::string_view a_why, std::uint8_t a_from, std::uint8_t a_target)
	{
		const auto now = std::chrono::steady_clock::now();
		// A fix already under way for this perk: move its target instead of starting a second one.
		for (auto& fix : m_fixes) {
			if (fix.perk == a_perk) {
				fix.target = static_cast<std::uint8_t>(fix.target + (a_target > a_from ? 1 : -1));
				fix.deadline = now + kFixTime;
				return;
			}
		}
		m_fixes.push_back({ a_perk, a_name, a_why, a_from, a_target, false, 0, -1, now, now + kFixTime });
	}

	// One step towards the target rank. Going down: RemovePerk takes every rank (spike 6c-0), so remove, wait
	// until the rank reads 0, then add back. Going up: AddPerk(perk, target - 1) works from rank 0 (0-based
	// index), but from rank 1 neither that nor AddPerk(perk, current rank) changed anything (8h: second issue of
	// a magazine stuck at rank 1). So the calls alternate between the 0-based index and the 1-based rank, and
	// after two misses the perk is removed and rebuilt from 0. Logs the argument that worked (needs an in-game test).
	bool CollectibleHandler::StepPerkFix(RE::PlayerCharacter* a_player, PerkFix& a_fix)
	{
		const auto now = std::chrono::steady_clock::now();
		const auto rank = Rank(a_player, a_fix.perk);
		if (rank == 0) {
			a_fix.removed = false;  // a removal has shown; a later overshoot may remove again
		}
		if (rank == a_fix.target) {
			REX::INFO("{}: {}: perk rank {} -> {} ({} add call(s), last AddPerk rank argument {})", a_fix.why, a_fix.name,
				a_fix.from, rank, a_fix.adds, a_fix.lastArg);
			return true;
		}
		if (now > a_fix.deadline) {
			REX::ERROR("{}: {}: perk 0x{:08X} stuck at rank {} (wanted {}, removed {}, {} add call(s), last argument {})",
				a_fix.why, a_fix.name, a_fix.perk->GetFormID(), rank, a_fix.target, a_fix.removed, a_fix.adds, a_fix.lastArg);
			return true;
		}
		if (now < a_fix.nextAction) {
			return false;  // give the last call time to show
		}
		a_fix.nextAction = now + kFixStep;
		if (rank > a_fix.target || (rank > 0 && a_fix.adds == 2)) {
			// Too high, or two adds from a non-zero rank did nothing: remove, then rebuild from 0.
			if (!a_fix.removed) {
				a_player->RemovePerk(a_fix.perk);
				a_fix.removed = true;
				if (rank < a_fix.target) {
					++a_fix.adds;  // count the removal as this step, so the next step adds again
				}
			}
			return false;  // wait for the removal to show
		}
		if (a_fix.removed) {
			return false;  // still waiting for a removal to show
		}
		// rank < target. Even calls: 0-based index; odd calls: 1-based rank.
		const auto arg = static_cast<std::uint8_t>(a_fix.adds % 2 == 0 ? a_fix.target - 1 : a_fix.target);
		a_player->AddPerk(a_fix.perk, arg);
		a_fix.lastArg = arg;
		++a_fix.adds;
		return false;
	}

	void CollectibleHandler::Update()
	{
		auto* player = RE::PlayerCharacter::GetSingleton();
		if (!player) {
			return;
		}
		std::erase_if(m_fixes, [&](PerkFix& a_fix) { return StepPerkFix(player, a_fix); });
		std::scoped_lock lock(m_lock);
		const auto now = std::chrono::steady_clock::now();
		// std::erase_if removes every element for which the lambda returns true.
		std::erase_if(m_watches, [&](const Watch& a_watch) {
			const auto& b = *a_watch.bonus;
			if (b.perk) {
				const auto rank = Rank(player, b.perk);
				if (rank > a_watch.baseline) {
					SetPerkRank(b.perk, b.name, "Strip"sv, rank, static_cast<std::uint8_t>(rank - 1));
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
				// Normal when the game's script gave nothing: a perk already owned, or a collectible picked up again.
				REX::INFO("Strip: {}: no bonus appeared within {} s; nothing taken back", b.name, kWatchTime.count());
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
			SetPerkRank(b.perk, b.name, "Collectible"sv, before, static_cast<std::uint8_t>(before + 1));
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
		if (!m_fixes.empty()) {
			REX::WARN("Collectible: {} unfinished perk change(s) dropped by a load", m_fixes.size());
			m_fixes.clear();
		}
		std::scoped_lock lock(m_lock);
		if (!m_watches.empty()) {
			REX::WARN("Strip: {} watch(es) dropped by a load", m_watches.size());
			m_watches.clear();
		}
	}
}
