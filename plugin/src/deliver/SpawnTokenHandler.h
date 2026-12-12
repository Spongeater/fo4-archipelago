#pragma once

#include "deliver/Handler.h"

#include <atomic>
#include <unordered_map>
#include <vector>

namespace deliver
{
	// "spawn_token" (Legendary Spawner Token): an aid item the player spends. Delivery puts the token in the
	// inventory. Using it from the Pip-Boy (an equip event for that form) spawns one enemy picked at random
	// from the row's spawn pool (generated::kSpawnPools, named by ItemRow::text), through the same shim
	// queue as traps: out of sight behind the player, hostile, once the menu closes.
	class SpawnTokenHandler final :
		public Handler,
		public RE::BSTEventSink<RE::TESEquipEvent>
	{
	public:
		[[nodiscard]] std::string_view Kind() const override { return "spawn_token"sv; }

		bool AddRow(const generated::ItemRow& a_row) override;
		void Deliver(const generated::ItemRow& a_row) override;

	private:
		struct Token
		{
			std::string_view          name;
			std::vector<RE::TESForm*> pool;  // leveled lists or NPCs to pick from
		};

		RE::BSEventNotifyControl ProcessEvent(const RE::TESEquipEvent& a_event, RE::BSTEventSource<RE::TESEquipEvent>*) override;

		std::unordered_map<std::string_view, RE::TESBoundObject*> m_objects;  // row key -> token item
		std::unordered_map<std::uint32_t, Token>                   m_byFormID;  // token form ID -> what it spawns
		bool                                                       m_sinkAdded{ false };
		std::atomic<std::uint32_t>                                 m_seed{ 0 };  // advances per use
	};
}
