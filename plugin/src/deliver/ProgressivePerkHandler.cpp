#include "deliver/ProgressivePerkHandler.h"

#include "state/CheckQueue.h"
#include "state/StripSet.h"

namespace deliver
{
	namespace
	{
		constexpr auto kVerifyTime = std::chrono::seconds(10);  // a grant that has not shown up by then is logged
	}

	bool ProgressivePerkHandler::AddRow(const generated::ItemRow& a_row)
	{
		auto* dataHandler = RE::TESDataHandler::GetSingleton();
		if (!dataHandler) {
			return false;
		}
		std::vector<Rank> ranks;
		for (const auto& r : generated::kPerkRanks) {
			if (r.perk != a_row.key) {
				continue;
			}
			auto* perk = dataHandler->LookupForm<RE::BGSPerk>(r.localId, r.plugin);
			auto* female = r.femalePlugin.empty() ? nullptr : dataHandler->LookupForm<RE::BGSPerk>(r.femaleLocalId, r.femalePlugin);
			if (!perk || (!r.femalePlugin.empty() && !female)) {
				REX::WARN("Item {}: rank {} {}:0x{:06X} ({}) not found, skipped", a_row.key, r.rank, r.plugin, r.localId, r.edid);
				continue;  // a DLC rank without the DLC: the item still grants the ranks that exist
			}
			ranks.push_back({ r.key, r.rank, perk, female });
		}
		if (ranks.empty()) {
			REX::WARN("Item {}: no perk ranks found, skipped", a_row.key);
			return false;
		}
		// kPerkRanks is sorted by perk and rank, so ranks are already in order.
		auto& stored = m_byPerk.insert_or_assign(a_row.key, std::move(ranks)).first->second;
		for (const auto& rank : stored) {
			m_bySlot[rank.slotKey] = &rank;  // the vector is not resized again, so the pointer stays valid
		}
		if (!m_sinkAdded) {
			m_sinkAdded = true;
			state::CheckQueue::AddSink([this](std::string_view a_key) { OnCheck(a_key); });
		}
		return true;
	}

	void ProgressivePerkHandler::Deliver(const generated::ItemRow& a_row)
	{
		auto*      player = RE::PlayerCharacter::GetSingleton();
		const auto it = m_byPerk.find(a_row.key);
		if (!player || it == m_byPerk.end()) {
			return;
		}
		for (const auto& rank : it->second) {
			// Also skip a rank that is already on its way (granted this tick, not visible yet).
			const bool pending = std::ranges::any_of(m_pending, [&](const Pending& p) { return p.rank == &rank; });
			if (!pending && player->GetPerkRank(rank.For(player)) == 0) {
				Grant(rank, a_row.name);
				return;
			}
		}
		REX::INFO("Perk: {}: every rank is already owned; nothing to grant", a_row.name);
	}

	void ProgressivePerkHandler::Grant(const Rank& a_rank, std::string_view a_why)
	{
		auto* player = RE::PlayerCharacter::GetSingleton();
		if (!player) {
			return;
		}
		auto* perk = a_rank.For(player);
		player->AddPerk(perk);
		m_pending.push_back({ &a_rank, perk, a_why, std::chrono::steady_clock::now() + kVerifyTime });
	}

	// Runs on the thread that fired the check (PerkOwnedDetector posts its poll as a game task).
	void ProgressivePerkHandler::OnCheck(std::string_view a_key)
	{
		const auto it = m_bySlot.find(a_key);
		if (it == m_bySlot.end() || state::StripSet::Contains(a_key)) {
			return;  // not a slot, or a location in this seed: the real rank comes from the multiworld
		}
		std::scoped_lock lock(m_lock);
		m_queued.push_back(it->second);
	}

	void ProgressivePerkHandler::Update()
	{
		std::vector<const Rank*> queued;
		{
			std::scoped_lock lock(m_lock);
			queued.swap(m_queued);
		}
		for (const auto* rank : queued) {
			Grant(*rank, "slot taken, not an item in this seed"sv);
		}

		auto* player = RE::PlayerCharacter::GetSingleton();
		if (!player) {
			return;
		}
		const auto now = std::chrono::steady_clock::now();
		std::erase_if(m_pending, [&](const Pending& a_p) {
			if (player->GetPerkRank(a_p.perk) > 0) {
				REX::INFO("Perk: {}: rank {} granted (0x{:08X})", a_p.why, a_p.rank->rank, a_p.perk->GetFormID());
				return true;
			}
			if (now > a_p.deadline) {
				REX::ERROR("Perk: {}: rank {} (0x{:08X}) did not show up after AddPerk", a_p.why, a_p.rank->rank, a_p.perk->GetFormID());
				return true;
			}
			return false;
		});
	}

	void ProgressivePerkHandler::OnPreLoad()
	{
		std::scoped_lock lock(m_lock);
		m_queued.clear();
		m_pending.clear();
	}
}
