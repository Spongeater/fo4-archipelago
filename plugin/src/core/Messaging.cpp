#include "core/Messaging.h"

#include "warn/GoalRisks.h"
#include "warn/Kickouts.h"

#include "core/GameInfo.h"
#include "deathlink/DeathLink.h"
#include "deliver/SlotNames.h"
#include "deliver/Deliverer.h"
#include "deliver/Registry.h"
#include "detect/Registry.h"
#include "net/Client.h"
#include "state/SlotItems.h"
#include "state/Unlocks.h"
#include "state/CheckQueue.h"
#include "state/CoSave.h"
#include "state/Counters.h"
#include "state/ReceivedIndex.h"
#include "state/SlotBinding.h"

namespace core::Messaging
{
	namespace
	{
		using F4SEMsg = F4SE::MessagingInterface;

		std::string_view MessageName(std::uint32_t a_type)
		{
			switch (a_type) {
			case F4SEMsg::kPostLoad:      return "kPostLoad"sv;
			case F4SEMsg::kPostPostLoad:  return "kPostPostLoad"sv;
			case F4SEMsg::kPreLoadGame:   return "kPreLoadGame"sv;
			case F4SEMsg::kPostLoadGame:  return "kPostLoadGame"sv;
			case F4SEMsg::kPreSaveGame:   return "kPreSaveGame"sv;
			case F4SEMsg::kPostSaveGame:  return "kPostSaveGame"sv;
			case F4SEMsg::kDeleteGame:    return "kDeleteGame"sv;
			case F4SEMsg::kInputLoaded:   return "kInputLoaded"sv;
			case F4SEMsg::kNewGame:       return "kNewGame"sv;
			case F4SEMsg::kGameLoaded:    return "kGameLoaded"sv;
			case F4SEMsg::kGameDataReady: return "kGameDataReady"sv;
			default:                      return "unknown"sv;
			}
		}

		// F4SE calls this for every message it sends us. NOT always on the main game thread:
		// the phase 0 log showed kGameDataReady and load messages on other thread IDs.
		// Anything that touches game state from here must go through TaskInterface::AddTask.
		void OnMessage(F4SEMsg::Message* a_msg)
		{
			if (!a_msg) {
				return;
			}

			REX::INFO("Message {} ({})", MessageName(a_msg->type), a_msg->type);

			switch (a_msg->type) {
			case F4SEMsg::kGameDataReady:
				// F4SE is believed to pass a bool in the pointer itself (true = data ready).
				// Logged once to confirm in-game before anything relies on it.
				REX::INFO("kGameDataReady data={}", reinterpret_cast<std::uintptr_t>(a_msg->data));
				GameInfo::LogLoadedMasters();
				detect::Registry::OnDataReady();
				deliver::Registry::OnDataReady();
				deliver::SlotNames::OnDataReady();
				deliver::Deliverer::Start();
				deathlink::OnDataReady();
				break;
			case F4SEMsg::kPreLoadGame:
				warn::Kickouts::OnPreLoad();
				warn::GoalRisks::OnPreLoad();
				detect::Registry::OnPreLoad();
				deliver::Deliverer::Pause();
				deathlink::OnPreLoad();
				net::Client::OnPreLoad();
				break;
			case F4SEMsg::kPostLoadGame:
				// data is a bool in the pointer: true if the load succeeded.
				if (a_msg->data && state::CoSave::Locked()) {
					// Made by a newer DLL: leave the game alone so the kept records still match it. No detectors, no delivery.
					REX::ERROR("Save is from a newer FO4 Archipelago; detectors and item delivery stay off for it");
					net::Client::OnGameReady();  // the client reports the problem (status and notice)
					deathlink::OnGameReady();
				} else if (a_msg->data) {
					REX::INFO("Save loaded with {} checks found, {} items received", state::CheckQueue::Size(), state::ReceivedIndex::Get());
					detect::Registry::OnGameLoaded();
					net::Client::OnGameReady();
					deathlink::OnGameReady();
					deliver::Deliverer::Resume();
					deliver::SlotNames::ApplyLater();  // names from this save's co-save
				} else {
					REX::WARN("Save load failed; detectors stay paused");
				}
				break;
			case F4SEMsg::kNewGame:
				// A fresh character has no checks. F4SE may not call the co-save revert here.
				state::CoSave::Unlock();
				state::CheckQueue::Clear();
				state::SlotBinding::Revert();
				state::ReceivedIndex::Revert();
				state::Counters::Revert();
				state::SlotItems::Revert();
				state::Unlocks::Revert();
				REX::INFO("New game: checks, seed binding, received items and counters cleared");
				warn::Kickouts::OnPreLoad();
				warn::GoalRisks::OnPreLoad();
				detect::Registry::OnGameLoaded();
				net::Client::OnGameReady();
				deathlink::OnGameReady();
				deliver::Deliverer::Resume();
				deliver::SlotNames::ApplyLater();
				break;
			default:
				break;
			}
		}
	}

	void OnGameUnloaded()
	{
		// Same as the start of a load: stop detecting, sending and delivering until a save or a
		// new game is ready again (kPostLoadGame / kNewGame resume everything).
		detect::Registry::OnPreLoad();
		deliver::Deliverer::Pause();
		deathlink::OnPreLoad();
		net::Client::OnPreLoad();
	}

	bool Register()
	{
		const auto* messaging = F4SE::GetMessagingInterface();
		if (!messaging || !messaging->RegisterListener(OnMessage)) {
			REX::CRITICAL("Failed to register F4SE messaging listener");
			return false;
		}
		state::CoSave::SetRevertHandler(OnGameUnloaded);
		return true;
	}
}
