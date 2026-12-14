#pragma once

#include "deliver/Handler.h"

#include <mutex>
#include <unordered_map>
#include <vector>

namespace deliver
{
	// "collectible" (bobbleheads, perk magazines): the item stands for a collectible's in-game bonus.
	//
	// Grant (Deliver): give `count` copies of the form (the bobblehead itself; 0 for magazines), then the
	// bonus: one more rank of the perk, or +1 to the SPECIAL stat's base value. The game's own pickup script
	// does not run for an added item (console spike), so the DLL grants the bonus itself.
	//
	// Strip: whenever the player picks the collectible up (state::Pickups, not the DLL's own deliveries) and
	// its check is an item in this seed (state::StripSet), the game's script may hand out the bonus a moment later.
	// The handler notes the perk rank or base stat at the moment the check fires, watches for up to 30 s,
	// and takes back exactly one step once it sees the bonus. A save loaded in between drops the watch.
	//
	// Perk changes are not seen at once: right after RemovePerk, GetPerkRank still reports the old rank
	// (6c test). So a perk is moved to its target rank over several ticks (PerkFix): act, wait, look again.
	class CollectibleHandler final : public Handler
	{
	public:
		[[nodiscard]] std::string_view Kind() const override { return "collectible"sv; }

		bool AddRow(const generated::ItemRow& a_row) override;
		void Deliver(const generated::ItemRow& a_row) override;
		void Update() override;
		void OnPreLoad() override;

	private:
		struct Bonus
		{
			std::string_view     name;     // the row's name, for logs
			RE::TESBoundObject*  object;   // the collectible's form
			RE::BGSPerk*         perk;     // one of perk ...
			RE::ActorValueInfo*  stat;     // ... or stat is set
			std::int32_t         count;    // copies of object to give
		};

		struct Watch
		{
			const Bonus*                          bonus;
			float                                 baseline;  // perk rank or base stat when the check fired
			std::chrono::steady_clock::time_point deadline;
		};

		// A perk on its way to an exact rank. Update() acts at most once a second and checks in between.
		struct PerkFix
		{
			RE::BGSPerk*                          perk;
			std::string_view                      name;    // for logs
			std::string_view                      why;     // "Strip" or "Collectible"
			std::uint8_t                          from;    // rank when the fix was made, for logs
			std::uint8_t                          target;
			bool                                  removed{ false };  // RemovePerk called and the rank has not read 0 since
			int                                   adds{ 0 };         // AddPerk calls so far
			int                                   lastArg{ -1 };     // rank argument of the last AddPerk call, for logs
			std::chrono::steady_clock::time_point nextAction;
			std::chrono::steady_clock::time_point deadline;
		};

		void OnPickup(std::string_view a_key);  // state::Pickups sink
		void SetPerkRank(RE::BGSPerk* a_perk, std::string_view a_name, std::string_view a_why, std::uint8_t a_from, std::uint8_t a_target);
		bool StepPerkFix(RE::PlayerCharacter* a_player, PerkFix& a_fix);  // true when finished (done or failed)

		std::unordered_map<std::string_view, Bonus> m_byKey;   // row key -> bonus
		std::unordered_map<std::string_view, Bonus*> m_byLink;  // linked check key -> bonus
		bool                                          m_sinkAdded{ false };

		std::mutex         m_lock;  // m_watches: the sink runs on the thread that fired the check
		std::vector<Watch> m_watches;
		std::vector<PerkFix> m_fixes;  // game task only
	};
}
