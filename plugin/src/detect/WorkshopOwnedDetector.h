#pragma once

#include "detect/Detector.h"
#include "detect/QuestGate.h"

#include <atomic>
#include <unordered_map>

namespace detect
{
	// Rule kind "workshop_owned": fires when the row's workshop (a placed workbench REFR with WorkshopScript)
	// belongs to the player. Ownership is the script property WorkshopScript.OwnedByPlayer, which C++ cannot
	// read, so the Papyrus shim polls it on the workshops this detector hands it and reports the owned ones.
	// Polling also covers catch-up: settlements unlocked before the mod report on the first poll.
	// rule.after (QuestGate) holds a workshop back until a quest stage: Home Plate's workbench is the player's
	// from the start, and only counts once the house is bought.
	// Same bridge rule as MarkerDiscoveredDetector: form IDs cross it, never object pointers.
	class WorkshopOwnedDetector final : public Detector
	{
	public:
		explicit WorkshopOwnedDetector(Emit a_emit);
		~WorkshopOwnedDetector() override;

		[[nodiscard]] std::string_view Kind() const override { return "workshop_owned"sv; }

		bool AddRow(const generated::CheckRow& a_row) override;
		void Start() override;
		void OnPreLoad() override { m_inGame = false; }
		void OnGameLoaded() override { m_inGame = true; }

		// For the Papyrus natives (any thread). Empty until a game is loaded.
		static std::vector<std::uint32_t> PendingWorkshopIDs();  // listed workshops whose check has not fired
		static void                       ReportOwned(std::uint32_t a_formID);

	private:
		struct Key
		{
			std::string_view key;
			QuestGate        gate;
		};
		std::unordered_map<std::uint32_t, std::vector<Key>> m_keysByFormID;  // filled at data ready, read-only afterwards
		std::atomic<bool>                                                m_inGame{ false };

		static inline std::atomic<WorkshopOwnedDetector*> s_instance{ nullptr };  // the one registered detector
	};
}
