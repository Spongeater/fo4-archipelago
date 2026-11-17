#pragma once

#include "deliver/Handler.h"

#include <mutex>
#include <unordered_map>
#include <vector>

namespace deliver
{
	// "progressive_perk": the perk chart shows placeholder slots (tools/xedit/FO4AP_ApplyPerkSlots.pas); taking
	// one sends that slot's check. The real ranks are hidden from the chart and arrive as items: each copy of a
	// Progressive <Perk> item gives the lowest real rank (generated::kPerkRanks) the player does not have yet,
	// even without meeting its requirements. Perk changes show up a moment late (6c finding), so each grant is
	// checked on later ticks and logged.
	//
	// Not in this seed (Progressive Perks off, or never connected): taking a slot gives its real rank at once,
	// so the chart plays like the base game.
	class ProgressivePerkHandler final : public Handler
	{
	public:
		[[nodiscard]] std::string_view Kind() const override { return "progressive_perk"sv; }

		bool AddRow(const generated::ItemRow& a_row) override;
		void Deliver(const generated::ItemRow& a_row) override;
		void Update() override;
		void OnPreLoad() override;

	private:
		struct Rank
		{
			std::string_view slotKey;     // the slot's check key
			std::int32_t     rank;
			RE::BGSPerk*     perk;        // the real rank
			RE::BGSPerk*     femalePerk;  // gendered perks: the female player's record, else nullptr

			// The record this player gets (Lady Killer for a male player, Black Widow for a female one).
			[[nodiscard]] RE::BGSPerk* For(RE::PlayerCharacter* a_player) const
			{
				return femalePerk && a_player->GetSex() == RE::SEX::kFemale ? femalePerk : perk;
			}
		};

		struct Pending
		{
			const Rank*                           rank;
			RE::BGSPerk*                          perk;  // the record granted
			std::string_view                      why;  // for logs: item name or "slot taken"
			std::chrono::steady_clock::time_point deadline;
		};

		void Grant(const Rank& a_rank, std::string_view a_why);
		void OnCheck(std::string_view a_key);  // CheckQueue sink: slot taken while not in the seed

		std::unordered_map<std::string_view, std::vector<Rank>> m_byPerk;  // item key -> ranks 1..N in order
		std::unordered_map<std::string_view, const Rank*>       m_bySlot;  // slot check key -> its rank
		bool                                                    m_sinkAdded{ false };

		std::mutex           m_lock;  // m_queued: the check sink may run on another thread
		std::vector<const Rank*> m_queued;   // slots taken outside the seed, granted on the next tick
		std::vector<Pending> m_pending;  // game task only: grants waiting to show up
	};
}
