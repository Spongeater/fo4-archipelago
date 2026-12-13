#pragma once

#include "deliver/Handler.h"

#include <atomic>
#include <random>
#include <unordered_map>
#include <vector>

namespace deliver
{
	// "spawn_token" (Legendary Spawner Token): an aid item the player spends. Delivery puts the token in the
	// inventory. Using it from the Pip-Boy (an equip event for that form) spawns one enemy from the row's
	// spawn pool (generated::kSpawnPools, named by ItemRow::text), through the same shim queue as traps: out of
	// sight behind the player, hostile, once the menu closes.
	//
	// Each pool source (a leveled list) is flattened at load into the NPCs it can give that carry the pool's
	// keyword (EncTypeLegendary), each with the lowest player level it appears at (raised to the row's min_level). A use picks a random source
	// that has one at or below the player's level, then the highest such level, as the game's lists do. The
	// NPC record is spawned directly, so the list's normal low-level entries never come out.
	class SpawnTokenHandler final :
		public Handler,
		public RE::BSTEventSink<RE::TESEquipEvent>
	{
	public:
		[[nodiscard]] std::string_view Kind() const override { return "spawn_token"sv; }

		bool AddRow(const generated::ItemRow& a_row) override;
		void Deliver(const generated::ItemRow& a_row) override;

	private:
		struct Candidate
		{
			RE::TESNPC*   npc;
			std::uint16_t level;  // lowest player level the list gives it at
		};
		struct Source
		{
			std::string_view       edid;  // for logs
			std::vector<Candidate> candidates;
		};
		struct Token
		{
			std::string_view    name;
			std::vector<Source> sources;
		};

		// The NPC to spawn for a player of this level, or nullptr if the pool has nothing at all.
		static RE::TESNPC* Pick(const Token& a_token, std::uint16_t a_playerLevel, std::mt19937& a_rng);

		RE::BSEventNotifyControl ProcessEvent(const RE::TESEquipEvent& a_event, RE::BSTEventSource<RE::TESEquipEvent>*) override;

		std::unordered_map<std::string_view, RE::TESBoundObject*> m_objects;  // row key -> token item
		std::unordered_map<std::uint32_t, Token>                   m_byFormID;  // token form ID -> what it spawns
		bool                                                       m_sinkAdded{ false };
		std::atomic<std::uint32_t>                                 m_seed{ 0 };  // advances per use
	};
}
