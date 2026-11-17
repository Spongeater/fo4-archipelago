#pragma once

#include "deliver/Handler.h"

#include <mutex>
#include <unordered_map>
#include <vector>

namespace deliver
{
	// "story_item" (Kellogg's House Key, the Courser Chip): the real quest item, sent by AP.
	//
	// Deliver: put the item into the inventory (announced through OwnDelivery, so it is not a pickup).
	// The quest's own scripts react to it arriving (MQ105 watches for the key with OnItemAdded).
	//
	// Swap: when the player picks the item up in the game (state::Pickups) and its linked check is an item in
	// this seed (state::StripSet) that AP has not delivered yet, the check is sent and the item is taken back
	// on the next tick, with a HUD note. Once AP has delivered it, more copies picked up are kept. When it is
	// not an item in this seed (option off, or never connected) the player keeps it, as in the base game.
	class StoryItemHandler final : public Handler
	{
	public:
		[[nodiscard]] std::string_view Kind() const override { return "story_item"sv; }

		bool AddRow(const generated::ItemRow& a_row) override;
		void Deliver(const generated::ItemRow& a_row) override;
		void Update() override;
		void OnPreLoad() override;

	private:
		struct Story
		{
			std::string_view    name;
			RE::TESBoundObject* object;
			std::int32_t        count;
		};

		void OnPickup(std::string_view a_key);  // state::Pickups sink, game thread

		std::unordered_map<std::string_view, Story> m_byKey;  // row key -> item
		std::unordered_map<std::string_view, Story*> m_byLink; // linked check key -> item
		bool                                          m_sinkAdded{ false };

		std::mutex                 m_lock;
		std::vector<const Story*>  m_toTake;  // picked up, to take back on the next Update
	};
}
