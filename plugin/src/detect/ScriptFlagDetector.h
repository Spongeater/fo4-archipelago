#pragma once

#include "detect/Detector.h"

#include <atomic>
#include <thread>

namespace detect
{
	// Rule kind "script_flag": fires when a bool in a script attached to a quest is true. For things the game
	// remembers only in its own script (the DLC achievements Docile and Instigator set no quest stage).
	// The row's form is the quest; its text is "script|variable", for example
	// "DLC02:DLC02WorkshopAttackStarterScript|TamedCreaturesAchievementDone".
	//
	// The variable may be a property or a plain script variable. Papyrus can only read the first kind from
	// another script, so the DLL reads both itself from the Papyrus VM. It only reads, never writes.
	// A timer posts the poll to the game thread, like PerkOwnedDetector; polling also covers catch-up.
	class ScriptFlagDetector final : public Detector
	{
	public:
		explicit ScriptFlagDetector(Emit a_emit);
		~ScriptFlagDetector() override;

		[[nodiscard]] std::string_view Kind() const override { return "script_flag"sv; }

		bool AddRow(const generated::CheckRow& a_row) override;
		void Start() override;
		void Stop() override;
		void OnPreLoad() override { m_inGame = false; }
		void OnGameLoaded() override
		{
			m_reportNext = true;
			m_inGame = true;
		}

	private:
		struct Entry
		{
			RE::TESQuest*    quest;
			std::string      script;
			std::string      variable;
			std::string_view key;
			std::string_view edid;  // for logs
		};

		void Poll();  // game thread only

		std::vector<Entry> m_entries;  // filled at data ready, read-only afterwards
		std::jthread       m_thread;   // joins itself on destruction
		std::atomic_bool   m_inGame{ false };
		std::atomic_bool   m_taskPending{ false };
		std::atomic_bool   m_reportNext{ false };  // log every flag once per load, so a name that does not exist shows up
	};
}
