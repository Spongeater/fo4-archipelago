#include "deliver/Deliverer.h"

#include "deliver/Inbox.h"
#include "deliver/Registry.h"
#include "state/ReceivedIndex.h"
#include "ui/Notices.h"

#include <atomic>
#include <condition_variable>
#include <mutex>
#include <thread>

namespace deliver::Deliverer
{
	namespace
	{
		constexpr auto        kInterval = std::chrono::milliseconds(500);
		constexpr std::size_t kPerTick = 5;  // spread a big backlog over several ticks

		// While one of these is open, items wait. Pausing menus, and menus that show the inventory.
		constexpr std::array kBlockingMenus{
			"LoadingMenu"sv, "MainMenu"sv, "PauseMenu"sv, "PipboyMenu"sv,
			"ContainerMenu"sv, "BarterMenu"sv, "ExamineMenu"sv, "LooksMenu"sv,
		};

		// Items wait until Out of Time (MQ102) reaches stage 10: the player's inventory is wiped before that
		// point (Vault 111), so anything given earlier is lost. A completed MQ102 also passes.
		constexpr auto          kGatePlugin = "Fallout4.esm"sv;
		constexpr std::uint32_t kGateQuestId = 0x01CC2A;  // MQ102, local form ID
		constexpr std::uint16_t kGateStage = 10;
		constexpr std::uint16_t kCompletedFlag = 0x0002;  // same bit QuestCompletedDetector reads

		RE::TESQuest*     g_gateQuest{ nullptr };  // resolved in Start(); null = no gate (logged)
		std::jthread      g_thread;
		std::atomic<bool> g_inGame{ false };
		std::atomic<bool> g_taskPending{ false };
		std::string       g_lastWait;      // game task only: last logged general wait reason, to log changes once
		std::string       g_lastItemWait;  // game task only: same for the next item's handler (traps)

		// Why delivery must wait right now, or empty if it is safe.
		std::string WaitReason()
		{
			auto* player = RE::PlayerCharacter::GetSingleton();
			if (!player) {
				return "no player";
			}
			if (player->IsDead(true)) {
				return "player is dead";
			}
			if (g_gateQuest && !(g_gateQuest->data.flags & kCompletedFlag) && g_gateQuest->currentStage < kGateStage) {
				return std::format("Out of Time has not reached stage {}", kGateStage);
			}
			auto* ui = RE::UI::GetSingleton();
			if (!ui) {
				return "no UI";
			}
			for (const auto name : kBlockingMenus) {
				if (ui->GetMenuOpen(RE::BSFixedString(name))) {
					return std::string(name) + " open";
				}
			}
			return {};
		}

		void ShowHUD(const generated::ItemRow* a_row, const Inbox::Inbound& a_item)
		{
			const auto name = a_row ? std::string(a_row->name) : a_item.itemName;
			// " x3" after the name, unless the name already ends with it (ammo filler: "10mm Round x50").
			auto count = (a_row && a_row->count > 1) ? std::format(" x{}", a_row->count) : std::string{};
			if (name.ends_with(count)) {
				count.clear();
			}
			const auto text = a_item.own ? std::format("Received {}{} ({})", name, count, a_item.location) :
			                               std::format("Received {}{} from {} ({})", name, count, a_item.sender, a_item.location);
			ui::Notices::Push(text);
		}

		// Game task.
		void Tick()
		{
			if (!g_inGame) {
				return;  // a load started after this task was posted
			}
			ui::Notices::Flush();  // every notice of the mod waits in ui::Notices for the HUD
			Registry::Update();  // handlers finish accepted work (a storm waiting for the outdoors)
			auto next = state::ReceivedIndex::Get();
			if (!Inbox::Get(next)) {
				return;  // nothing new, or the save is not verified yet
			}

			const auto reason = WaitReason();
			if (reason != g_lastWait) {
				g_lastWait = reason;
				if (!reason.empty()) {
					REX::INFO("Deliver: waiting ({}), {} item(s) pending", reason, Inbox::Size() - next);
				}
			}
			if (!reason.empty()) {
				return;
			}

			for (std::size_t n = 0; n < kPerTick; ++n) {
				const auto item = Inbox::Get(next);
				if (!item) {
					break;
				}
				const auto* row = Registry::Find(item->apId);
				if (row) {
					// Items arrive in order, so a waiting item (a trap in dialogue) holds the ones after it too.
					if (const auto handlerWait = Registry::WaitReason(*row); !handlerWait.empty()) {
						if (handlerWait != g_lastItemWait) {
							g_lastItemWait = handlerWait;
							REX::INFO("Deliver: #{} {} waiting ({})", item->index, row->name, handlerWait);
						}
						break;
					}
					g_lastItemWait.clear();
					Registry::Deliver(*row);
					REX::INFO("Deliver: #{} {} x{} from {} ({})", item->index, row->name, row->count, item->sender, item->location);
				} else {
					// Unknown here (newer apworld, or the form failed to resolve). Skip it so later items still arrive.
					REX::WARN("Deliver: #{} {} (AP ID {}) has no handler in this build; skipped", item->index, item->itemName, item->apId);
				}
				ShowHUD(row, *item);
				state::ReceivedIndex::Set(++next);
			}
		}
	}

	void Start()
	{
		if (g_thread.joinable()) {
			return;
		}
		auto* dataHandler = RE::TESDataHandler::GetSingleton();
		g_gateQuest = dataHandler ? dataHandler->LookupForm<RE::TESQuest>(kGateQuestId, kGatePlugin) : nullptr;
		if (g_gateQuest) {
			REX::INFO("Deliver: items wait until MQ102 reaches stage {}", kGateStage);
		} else {
			REX::WARN("Deliver: MQ102 ({}:0x{:06X}) not found, delivery is not gated", kGatePlugin, kGateQuestId);
		}
		// Timer thread. It never touches game data: it only posts Tick() to the game.
		g_thread = std::jthread([](std::stop_token a_stop) {
			std::mutex                  mutex;
			std::condition_variable_any wake;
			while (!a_stop.stop_requested()) {
				std::unique_lock lock(mutex);
				wake.wait_for(lock, a_stop, kInterval, [] { return false; });
				if (a_stop.stop_requested()) {
					break;
				}
				// exchange(true) returns the old value: skip if the last task has not run yet.
				if (g_inGame && !g_taskPending.exchange(true)) {
					F4SE::GetTaskInterface()->AddTask([] {
						Tick();
						g_taskPending = false;
					});
				}
			}
		});
	}

	void Stop()
	{
		if (g_thread.joinable()) {
			g_thread.request_stop();
			g_thread.join();
		}
	}

	void Pause()
	{
		g_inGame = false;
		ui::Notices::Clear();   // notices of the old game
		Registry::OnPreLoad();  // pending spawns and storms of the old save must not appear in the next one
	}

	void Resume()
	{
		g_inGame = true;
	}
}
