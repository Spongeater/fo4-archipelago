#pragma once

#include "detect/Detector.h"

#include <atomic>
#include <unordered_map>

namespace detect
{
	// Rule kind "item_equipped": fires when the player equips one of the row's forms (game.form plus
	// every game.also entry). Holotape games are "equipped" when played from the Pip-Boy (Future Retro).
	// No catch-up: the game keeps no record of what was equipped before the mod.
	class ItemEquippedDetector final :
		public Detector,
		public RE::BSTEventSink<RE::TESEquipEvent>
	{
	public:
		explicit ItemEquippedDetector(Emit a_emit) :
			Detector(std::move(a_emit))
		{}

		[[nodiscard]] std::string_view Kind() const override { return "item_equipped"sv; }

		bool AddRow(const generated::CheckRow& a_row) override;
		void Start() override;
		void OnPreLoad() override { m_inGame = false; }
		void OnGameLoaded() override
		{
			m_eventsLogged = 0;
			m_inGame = true;
		}

		RE::BSEventNotifyControl ProcessEvent(const RE::TESEquipEvent& a_event, RE::BSTEventSource<RE::TESEquipEvent>*) override;

	private:
		std::unordered_map<std::uint32_t, std::vector<std::string_view>> m_byFormID;  // runtime form ID -> keys; filled at data ready
		std::atomic<bool>                                                 m_inGame{ false };
		std::atomic<int>                                                  m_eventsLogged{ 0 };
	};
}
