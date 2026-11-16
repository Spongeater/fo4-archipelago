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
	// Strip: when the linked check fires for the first time (the player picked the collectible up) and that
	// check is an item in this seed (state::StripSet), the game's script hands out the bonus a moment later.
	// The handler notes the perk rank or base stat at the moment the check fires, watches for up to 30 s,
	// and takes back exactly one step once it sees the bonus. A save loaded in between drops the watch.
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

		void OnCheck(std::string_view a_key);  // CheckQueue sink

		std::unordered_map<std::string_view, Bonus> m_byKey;   // row key -> bonus
		std::unordered_map<std::string_view, Bonus*> m_byLink;  // linked check key -> bonus
		bool                                          m_sinkAdded{ false };

		std::mutex         m_lock;  // m_watches: the sink runs on the thread that fired the check
		std::vector<Watch> m_watches;
	};
}
