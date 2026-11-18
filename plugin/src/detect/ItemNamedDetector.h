#pragma once

#include "detect/Detector.h"

#include <atomic>
#include <unordered_map>

namespace detect
{
	// Rule kind "item_named": fires when the player holds a copy with the row's in-game name (rule.name, e.g.
	// "Kellogg's Pistol") that the multiworld did not deliver. Unique weapons are ordinary base weapons with their
	// own name and mods, so the base form alone cannot tell them apart.
	//
	// Delivered copies look exactly like originals, and the container event's IDs do not tell them apart either
	// (6g test: the unique ID it reports is not the arriving copy's, and a copy's ID changes when it is dropped).
	// So the check counts: whenever a copy of a listed weapon arrives, the copies with that name in the inventory
	// are counted, and the check fires once there are more than the multiworld has delivered (state::Unlocks
	// counts per key; deliver::SpawnUniqueHandler). Dropping, storing and picking up a delivered copy never fires
	// it. Known gap: an original picked up while the delivered copy sits in a container fires only once both are
	// carried at the same time. The same count runs as a catch-up scan after each load.
	class ItemNamedDetector final :
		public Detector,
		public RE::BSTEventSink<RE::TESContainerChangedEvent>
	{
	public:
		explicit ItemNamedDetector(Emit a_emit) :
			Detector(std::move(a_emit))
		{}

		[[nodiscard]] std::string_view Kind() const override { return "item_named"sv; }

		bool AddRow(const generated::CheckRow& a_row) override;
		void Start() override;
		void OnPreLoad() override { m_inGame = false; }
		void OnGameLoaded() override;

		RE::BSEventNotifyControl ProcessEvent(const RE::TESContainerChangedEvent& a_event, RE::BSTEventSource<RE::TESContainerChangedEvent>*) override;

	private:
		void Count(std::uint32_t a_baseFormID);  // game task; 0 = the whole inventory

		std::unordered_map<std::string, std::vector<std::string_view>> m_keysByName;  // in-game name -> check keys
		std::atomic<bool>                                              m_inGame{ false };
	};
}
