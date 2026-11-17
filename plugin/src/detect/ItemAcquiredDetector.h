#pragma once

#include "detect/Detector.h"

#include <atomic>
#include <unordered_map>

namespace detect
{
	// Rule kind "item_acquired": fires when the row's form enters the player's inventory
	// (bobbleheads, perk magazines). Listens to the game's container-changed event.
	// Catch-up on load: fires for every listed form the player is carrying. A collectible picked up
	// before the mod and since put away (bobblehead stand, dropped) is not seen.
	//
	// Forms the DLL also hands out as AP items (bobbleheads, deliver::CollectibleHandler) need care, since a
	// delivered copy is the same form as the one in the world. The delivery itself is not a pickup
	// (deliver::OwnDelivery); its inventory unique ID is recorded (state::DeliveredCopies) and later pickups
	// with that ID (dropped, stored in a container) send no check. The catch-up scan skips these forms.
	// Every pickup that is not a delivery is also reported to state::Pickups (bonus stripping).
	//
	// Inheriting BSTEventSink<T> makes this object an event listener; ProcessEvent is its callback.
	class ItemAcquiredDetector final :
		public Detector,
		public RE::BSTEventSink<RE::TESContainerChangedEvent>
	{
	public:
		explicit ItemAcquiredDetector(Emit a_emit) :
			Detector(std::move(a_emit))
		{}

		[[nodiscard]] std::string_view Kind() const override { return "item_acquired"sv; }

		bool AddRow(const generated::CheckRow& a_row) override;
		void Start() override;
		void OnPreLoad() override { m_inGame = false; }
		void OnGameLoaded() override;

		RE::BSEventNotifyControl ProcessEvent(const RE::TESContainerChangedEvent& a_event, RE::BSTEventSource<RE::TESContainerChangedEvent>*) override;

	private:
		struct Entry
		{
			RE::TESBoundObject*           object;
			std::vector<std::string_view> keys;
			bool                          givenByAP{ false };  // an item row also delivers this form
		};
		std::unordered_map<std::uint32_t, Entry> m_byFormID;  // runtime form ID -> keys; filled at data ready
		std::atomic<bool>                        m_inGame{ false };
	};
}
