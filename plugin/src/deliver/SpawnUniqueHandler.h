#pragma once

#include "deliver/Handler.h"

#include <mutex>
#include <unordered_map>
#include <vector>

namespace deliver
{
	// "spawn_unique" (unique weapons): build the weapon the way the game's own scripts do
	// (CustomItemQuestScript.SpawnCustomItem, QF_AspirationalItems): place one from its leveled list (or weapon
	// record) out of sight, attach its mod list (FormList) and mods (generated::kItemMods), then move it into the
	// player's inventory. Only Papyrus can attach mods to a reference, so delivery queues the request and the
	// shim builds it on its next timer tick (within 5 s). Each delivery is counted (state::Unlocks, by the item
	// key, which is also the weapon's check key), so the delivered copy never counts as picking it up
	// (detect::ItemNamedDetector). Rows with ammunition (generated::kItemAmmo) also give their rounds at once.
	class SpawnUniqueHandler final : public Handler
	{
	public:
		SpawnUniqueHandler();
		~SpawnUniqueHandler() override;

		[[nodiscard]] std::string_view Kind() const override { return "spawn_unique"sv; }

		bool AddRow(const generated::ItemRow& a_row) override;
		void Deliver(const generated::ItemRow& a_row) override;
		void OnPreLoad() override;

		// For the Papyrus native (any thread): flat list form, list count, FLST IDs..., mod count, OMOD IDs...,
		// then the next weapon; empties the queue.
		static std::vector<std::int32_t> TakePending();

	private:
		struct Unique
		{
			std::string_view           name;   // in-game name (the item's name), announced before building
			std::uint32_t              form;   // leveled list or weapon
			std::vector<std::uint32_t> lists;  // mod FormLists
			std::vector<std::uint32_t> mods;   // single mods
			RE::TESBoundObject*        ammo{ nullptr };  // rounds given with it (none for melee and heavy weapons)
			std::int32_t               ammoCount{ 0 };
		};

		std::unordered_map<std::string_view, Unique> m_byKey;

		std::mutex                m_lock;
		std::vector<std::int32_t> m_pending;

		static inline std::atomic<SpawnUniqueHandler*> s_instance{ nullptr };
	};
}
