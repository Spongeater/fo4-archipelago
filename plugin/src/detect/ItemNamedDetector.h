#pragma once

#include "detect/Detector.h"

#include <atomic>
#include <unordered_map>

namespace detect
{
	// Rule kind "item_named": fires when an inventory copy with the row's in-game name (rule.name, e.g.
	// "Kellogg's Pistol") enters the player's inventory. Unique weapons are ordinary base weapons with their own
	// name and mods, so the base form alone cannot tell them apart: on each container change into the player,
	// the arriving copy is found by its inventory unique ID and its display name is compared.
	//
	// Copies the DLL itself delivered (deliver::SpawnUniqueHandler) are announced by name first
	// (deliver::OwnDelivery::ExpectNamed); the matching arrival is recorded by unique ID in
	// state::DeliveredCopies and never counts, also later when dropped and picked up again.
	// Catch-up on load: scans the inventory for listed names that are not delivered copies.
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
		void Check(std::uint32_t a_baseFormID, std::uint16_t a_uniqueID);  // game task
		void LogCopies(RE::PlayerCharacter* a_player, std::uint32_t a_baseFormID, std::uint16_t a_eventUniqueID) const;

		std::unordered_map<std::string, std::vector<std::string_view>> m_keysByName;  // in-game name -> check keys
		std::atomic<bool>                                              m_inGame{ false };
		std::string m_lastEvent;  // diagnostic: source container and reference of the last arrival
	};
}
