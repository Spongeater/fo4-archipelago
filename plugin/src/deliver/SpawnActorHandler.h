#pragma once

#include "deliver/Handler.h"

#include <mutex>
#include <unordered_map>

namespace deliver
{
	// "spawn_actor" (traps): spawn `count` actors from a leveled actor list (LVLN, so they scale with the
	// player's level) or an NPC_ record, out of sight about 15-20 m behind the player, hostile.
	// CommonLibF4 has no PlaceAtMe, so delivery only queues the request; the Papyrus shim takes the queue on
	// its next timer tick (within 5 s) and does PlaceAtMe, MoveTo and StartCombat. The queue is not saved:
	// a spawn still queued when the game quits is lost (the item counts as delivered).
	class SpawnActorHandler final : public Handler
	{
	public:
		[[nodiscard]] std::string_view Kind() const override { return "spawn_actor"sv; }

		bool                      AddRow(const generated::ItemRow& a_row) override;
		[[nodiscard]] std::string WaitReason(const generated::ItemRow& a_row) const override;
		void                      Deliver(const generated::ItemRow& a_row) override;
		void                      OnPreLoad() override;  // drop spawns queued for the old save

		// For the Papyrus native (any thread): flat pairs form ID, count, ... and empties the queue.
		static std::vector<std::int32_t> TakePending();

		// Queue a spawn for the shim from elsewhere (a spent spawn_token). Any thread.
		static void Enqueue(RE::TESForm* a_form, std::int32_t a_count);

	private:
		std::unordered_map<std::string_view, RE::TESForm*> m_forms;  // row key -> LVLN or NPC_

		static inline std::mutex                s_lock;
		static inline std::vector<std::int32_t> s_pending;
	};
}
