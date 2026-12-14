#include "papyrus/Natives.h"

#include "core/Settings.h"
#include "deathlink/DeathLink.h"
#include "net/Client.h"
#include "net/Status.h"
#include "warn/Kickouts.h"

#include "deliver/RecruitCompanionHandler.h"
#include "deliver/SpawnActorHandler.h"
#include "deliver/SpawnUniqueHandler.h"
#include "detect/CompanionActiveDetector.h"
#include "detect/CounterReachedDetector.h"
#include "detect/MarkerDiscoveredDetector.h"
#include "detect/QuestStageDoneDetector.h"
#include "warn/GoalRisks.h"
#include "detect/StatThresholdDetector.h"
#include "detect/WorkshopOwnedDetector.h"

namespace papyrus::Natives
{
	namespace
	{
		constexpr auto kScript = "FO4AP"sv;

		// FO4AP.Log(string asMessage): write a line from a script into our log.
		// std::monostate fills the "self" slot: a global function has no object it is called on.
		void Log(std::monostate, RE::BSFixedString a_message)
		{
			REX::INFO("Papyrus: {}", a_message.c_str());
		}

		// Papyrus ints are signed 32-bit; form IDs pass through unchanged as bits.
		// Only plain values cross this bridge: returning TESObjectREFR* (an ObjectReference array)
		// crashed the script VM, see MarkerDiscoveredDetector.h.

		// FO4AP.GetMarkersToWatch(): form IDs of the listed map markers whose check has not fired yet.
		// A std::vector comes back to Papyrus as an array.
		std::vector<std::int32_t> GetMarkersToWatch(std::monostate)
		{
			std::vector<std::int32_t> out;
			for (const auto id : detect::MarkerDiscoveredDetector::PendingMarkerIDs()) {
				out.push_back(static_cast<std::int32_t>(id));
			}
			return out;
		}

		// FO4AP.MarkerDiscovered(int aiFormID): the shim saw this marker become discovered.
		void MarkerDiscovered(std::monostate, std::int32_t a_formID)
		{
			detect::MarkerDiscoveredDetector::ReportDiscovered(static_cast<std::uint32_t>(a_formID));
		}

		// FO4AP.GetStatsToWatch(): Pip-Boy stat labels the DLL needs (stat_threshold rows not yet fired).
		std::vector<std::string> GetStatsToWatch(std::monostate)
		{
			return detect::StatThresholdDetector::StatsToWatch();
		}

		// FO4AP.ReportStat(string asName, int aiValue): the current value of one stat (Game.QueryStat).
		void ReportStat(std::monostate, std::string a_name, std::int32_t a_value)
		{
			detect::StatThresholdDetector::ReportStat(a_name, a_value);
		}

		// FO4AP.GetWorkshopsToWatch(): form IDs of the listed workshops whose check has not fired yet.
		std::vector<std::int32_t> GetWorkshopsToWatch(std::monostate)
		{
			std::vector<std::int32_t> out;
			for (const auto id : detect::WorkshopOwnedDetector::PendingWorkshopIDs()) {
				out.push_back(static_cast<std::int32_t>(id));
			}
			return out;
		}

		// FO4AP.WorkshopOwned(int aiFormID): the shim saw this workshop's OwnedByPlayer turn true.
		void WorkshopOwned(std::monostate, std::int32_t a_formID)
		{
			detect::WorkshopOwnedDetector::ReportOwned(static_cast<std::uint32_t>(a_formID));
		}

		// FO4AP.GetQuestStagesToWatch(): flat pairs (quest form ID, stage, ...) the DLL wants IsStageDone checked for.
		std::vector<std::int32_t> GetQuestStagesToWatch(std::monostate)
		{
			auto pairs = detect::QuestStageDoneDetector::PendingPairs();
			const auto risks = warn::GoalRisks::PendingPairs();  // goal-risk notices watch stages the same way
			pairs.insert(pairs.end(), risks.begin(), risks.end());
			return pairs;
		}

		// FO4AP.QuestStageDone(int aiQuestFormID, int aiStage): the shim saw IsStageDone turn true.
		void QuestStageDone(std::monostate, std::int32_t a_questFormID, std::int32_t a_stage)
		{
			detect::QuestStageDoneDetector::ReportStageDone(static_cast<std::uint32_t>(a_questFormID), a_stage);
			warn::GoalRisks::ReportStageDone(static_cast<std::uint32_t>(a_questFormID), a_stage);
		}

		// FO4AP.GetCountedQuests(): form IDs of the quests whose completions feed counters (radiant quests).
		std::vector<std::int32_t> GetCountedQuests(std::monostate)
		{
			return detect::CounterReachedDetector::CountedQuestIDs();
		}

		// FO4AP.CountedQuestStageSet(int aiQuestFormID, int aiStage): OnStageSet fired on a counted quest.
		void CountedQuestStageSet(std::monostate, std::int32_t a_questFormID, std::int32_t a_stage)
		{
			detect::CounterReachedDetector::ReportStageSet(static_cast<std::uint32_t>(a_questFormID), a_stage);
		}

		// FO4AP.TakePendingSpawns(): flat pairs (form ID, count, ...) of trap spawns to place now; empties the queue.
		std::vector<std::int32_t> TakePendingSpawns(std::monostate)
		{
			return deliver::SpawnActorHandler::TakePending();
		}

		// FO4AP.GetCompanionsToWatch(): base NPC form IDs of every listed companion record.
		std::vector<std::int32_t> GetCompanionsToWatch(std::monostate)
		{
			std::vector<std::int32_t> out;
			for (const auto id : detect::CompanionActiveDetector::WatchedBases()) {
				out.push_back(static_cast<std::int32_t>(id));
			}
			return out;
		}

		// FO4AP.ReportCompanions(int aiCompanionBase, int aiDogmeatBase): base form IDs of the current companion and
		// the current Dogmeat slot (0 when empty).
		void ReportCompanions(std::monostate, std::int32_t a_companion, std::int32_t a_dogmeat)
		{
			deathlink::SetCompanions(static_cast<std::uint32_t>(a_companion), static_cast<std::uint32_t>(a_dogmeat));
			for (const auto base : { a_companion, a_dogmeat }) {
				detect::CompanionActiveDetector::ReportCurrent(static_cast<std::uint32_t>(base));
				deliver::RecruitCompanionHandler::ReportCurrent(static_cast<std::uint32_t>(base));
			}
		}

		// FO4AP.ReportHasBeenCompanion(int aiBase): this companion is in HasBeenCompanionFaction.
		void ReportHasBeenCompanion(std::monostate, std::int32_t a_base)
		{
			deliver::RecruitCompanionHandler::ReportHasBeenCompanion(static_cast<std::uint32_t>(a_base));
		}

		// FO4AP.TakeCompanionActions(): flat list action, count, base form IDs..., action, ...; empties the queue.
		std::vector<std::int32_t> TakeCompanionActions(std::monostate)
		{
			return deliver::RecruitCompanionHandler::TakeActions();
		}

		// FO4AP.TakePendingUniques(): unique weapons to build: form, list count, FLST IDs..., mod count, OMOD IDs...
		std::vector<std::int32_t> TakePendingUniques(std::monostate)
		{
			return deliver::SpawnUniqueHandler::TakePending();
		}

		// MCM panel (MCM/Config/FO4Archipelago/config.json calls these through the shim quest).
		std::string GetStatusText(std::monostate)
		{
			auto text = net::Status::Text();
			text += deathlink::StatusLine() + "\n";
			text += core::Settings::GetConnection("password"sv).empty() ? "Password: none\n" : "Password: saved\n";
			const auto companions = deliver::RecruitCompanionHandler::UnlockedNames();
			text += "Companions you can summon: ";
			if (companions.empty()) {
				text += "none yet";
			}
			for (std::size_t i = 0; i < companions.size(); ++i) {
				text += (i ? ", " : "") + companions[i];
			}
			return text + "\n";
		}

		// What the MCM password field shows once a password is saved, so the password itself is not on screen.
		constexpr auto kSavedPassword = "(saved)"sv;

		// FO4AP.GetConnectionSetting(string asField): "server", "slot" or "password" as the MCM field shows it.
		std::string GetConnectionSetting(std::monostate, std::string a_field)
		{
			auto value = core::Settings::GetConnection(a_field);
			if (a_field == "password"sv && !value.empty()) {
				return std::string{ kSavedPassword };
			}
			return value;
		}

		// FO4AP.SetConnectionSetting(string asField, string asValue): writes it to the INI. Used on the next
		// Connect. The password field's placeholder text means "unchanged".
		bool SetConnectionSetting(std::monostate, std::string a_field, std::string a_value)
		{
			if (a_field == "password"sv && a_value == kSavedPassword) {
				return true;
			}
			return core::Settings::SetConnection(a_field, a_value);
		}

		// FO4AP.SummonCompanion(string asItemKey): "" when the companion is on their way, else why not.
		std::string SummonCompanion(std::monostate, std::string a_itemKey)
		{
			return deliver::RecruitCompanionHandler::Summon(a_itemKey);
		}

		void Reconnect(std::monostate)
		{
			// Closing the old connection can take a moment: do it on a thread of its own, not the script VM's.
			std::thread([] { net::Client::Reconnect(); }).detach();
		}

		bool GetDebugMode(std::monostate)
		{
			return core::Settings::DebugMode();
		}

		void SetDebugMode(std::monostate, bool a_on)
		{
			core::Settings::SetDebugMode(a_on);
		}

		// A notice to show in a message box now (a faction kick-out or a goal risk), or "" for none.
		std::string TakeNotice(std::monostate)
		{
			auto text = warn::Kickouts::Check();
			return text.empty() ? warn::GoalRisks::TakeNotice() : text;
		}

		bool Bind(RE::BSScript::IVirtualMachine* a_vm)
		{
			if (!a_vm) {
				return false;
			}
			a_vm->BindNativeMethod(kScript, "Log"sv, Log, true);
			a_vm->BindNativeMethod(kScript, "GetMarkersToWatch"sv, GetMarkersToWatch, true);
			a_vm->BindNativeMethod(kScript, "MarkerDiscovered"sv, MarkerDiscovered, true);
			a_vm->BindNativeMethod(kScript, "GetStatsToWatch"sv, GetStatsToWatch, true);
			a_vm->BindNativeMethod(kScript, "ReportStat"sv, ReportStat, true);
			a_vm->BindNativeMethod(kScript, "GetWorkshopsToWatch"sv, GetWorkshopsToWatch, true);
			a_vm->BindNativeMethod(kScript, "WorkshopOwned"sv, WorkshopOwned, true);
			a_vm->BindNativeMethod(kScript, "GetQuestStagesToWatch"sv, GetQuestStagesToWatch, true);
			a_vm->BindNativeMethod(kScript, "QuestStageDone"sv, QuestStageDone, true);
			a_vm->BindNativeMethod(kScript, "GetCountedQuests"sv, GetCountedQuests, true);
			a_vm->BindNativeMethod(kScript, "CountedQuestStageSet"sv, CountedQuestStageSet, true);
			a_vm->BindNativeMethod(kScript, "TakePendingSpawns"sv, TakePendingSpawns, true);
			a_vm->BindNativeMethod(kScript, "GetCompanionsToWatch"sv, GetCompanionsToWatch, true);
			a_vm->BindNativeMethod(kScript, "ReportCompanions"sv, ReportCompanions, true);
			a_vm->BindNativeMethod(kScript, "ReportHasBeenCompanion"sv, ReportHasBeenCompanion, true);
			a_vm->BindNativeMethod(kScript, "TakeCompanionActions"sv, TakeCompanionActions, true);
			a_vm->BindNativeMethod(kScript, "TakePendingUniques"sv, TakePendingUniques, true);
			a_vm->BindNativeMethod(kScript, "GetStatusText"sv, GetStatusText, true);
			a_vm->BindNativeMethod(kScript, "Reconnect"sv, Reconnect, true);
			a_vm->BindNativeMethod(kScript, "GetDebugMode"sv, GetDebugMode, true);
			a_vm->BindNativeMethod(kScript, "SetDebugMode"sv, SetDebugMode, true);
			a_vm->BindNativeMethod(kScript, "GetConnectionSetting"sv, GetConnectionSetting, true);
			a_vm->BindNativeMethod(kScript, "SetConnectionSetting"sv, SetConnectionSetting, true);
			a_vm->BindNativeMethod(kScript, "SummonCompanion"sv, SummonCompanion, true);
			a_vm->BindNativeMethod(kScript, "TakeNotice"sv, TakeNotice, true);
			REX::INFO("Papyrus: natives bound on script {}", kScript);
			return true;
		}
	}

	bool Register()
	{
		const auto* papyrus = F4SE::GetPapyrusInterface();
		if (!papyrus || !papyrus->Register(Bind)) {
			REX::CRITICAL("Papyrus: could not register native functions");
			return false;
		}
		return true;
	}
}
