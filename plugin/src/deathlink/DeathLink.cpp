#include "deathlink/DeathLink.h"

#include "detect/QuestCompletedDetector.h"
#include "generated/Checks.gen.h"
#include "generated/Items.gen.h"
#include "net/Status.h"

#include <condition_variable>
#include <fstream>
#include <sstream>

namespace deathlink
{
	namespace
	{
		constexpr auto kTemplateFile = "Data/F4SE/Plugins/FO4Archipelago_DeathLink.json"sv;
		constexpr auto kStale = std::chrono::seconds(30);       // an incoming death older than this is dropped
		constexpr auto kGuardWindow = std::chrono::seconds(10);  // a player death this soon after our kill is ours
		constexpr auto kTick = std::chrono::milliseconds(500);

		// Menus during which an incoming death waits (the player cannot die in them, or should not).
		constexpr std::array kWaitMenus{ "LoadingMenu"sv, "MainMenu"sv, "PauseMenu"sv };

		struct Incoming
		{
			std::string                           source;
			std::string                           cause;
			std::chrono::steady_clock::time_point when;
		};

		std::atomic<bool> g_enabled{ false };
		std::atomic<int>  g_amnesty{ 1 };
		std::atomic<bool> g_inGame{ false };
		std::atomic<bool> g_diedThisLife{ false };  // one death per life: the event can fire twice (dying, dead)

		std::mutex                                           g_lock;  // everything below
		int                                                  g_deaths = 0;  // counted deaths since the last one sent
		std::optional<Outgoing>                              g_outgoing;
		std::optional<Incoming>                              g_incoming;
		std::optional<std::chrono::steady_clock::time_point> g_killedByUs;  // when we applied an incoming death
		std::uint32_t                                        g_companionBase = 0;
		std::uint32_t                                        g_dogmeatBase = 0;
		std::vector<Causes::Template>                        g_templates;
		std::string                                          g_afterRespawn;    // what happened to the last death; shown once the save has loaded
		std::string                                          g_lastWorldspace;  // the last outdoor world, for {worldspace} indoors

		std::jthread      g_thread;
		std::atomic<bool> g_taskPending{ false };

		std::string NameOf(std::uint32_t a_base)
		{
			auto* form = a_base ? RE::TESForm::GetFormByID(a_base) : nullptr;
			auto* npc = form ? form->As<RE::TESNPC>() : nullptr;
			return npc && npc->GetFullName() ? npc->GetFullName() : std::string{};
		}

		std::string NameOf(const RE::TESForm* a_form)
		{
			return a_form ? std::string(RE::TESFullName::GetFullName(*a_form)) : std::string{};
		}

		// Game thread, every tick: remember the outdoor world the player is in, so {worldspace} works indoors.
		void TrackWorldspace()
		{
			auto* player = RE::PlayerCharacter::GetSingleton();
			auto* cell = player ? player->GetParentCell() : nullptr;
			if (cell && cell->IsExterior() && cell->worldSpace) {
				if (auto name = NameOf(cell->worldSpace); !name.empty()) {
					std::scoped_lock lock(g_lock);
					g_lastWorldspace = std::move(name);
				}
			}
		}

		std::string WeaponName(RE::PlayerCharacter* a_player)
		{
			auto* process = a_player->currentProcess;
			auto* data = process ? process->middleHigh : nullptr;
			if (!data) {
				return {};
			}
			for (const auto& equipped : data->equippedItems) {
				auto* form = equipped.item.object;
				if (form && form->Is(RE::ENUM_FORM_ID::kWEAP)) {
					auto name = NameOf(form);
					// Fists count as a weapon record; treat them as no weapon.
					if (!name.empty() && _stricmp(name.c_str(), "Unarmed") != 0) {
						return name;
					}
				}
			}
			return {};
		}

		// A random perk of the perk chart the player has at least one real rank of. The chart itself holds our
		// placeholder slots, named after the multiworld item in them, so the real ranks are read from the data.
		std::string RandomPerk(RE::PlayerCharacter* a_player, std::mt19937& a_rng)
		{
			auto* dataHandler = RE::TESDataHandler::GetSingleton();
			if (!dataHandler) {
				return {};
			}
			std::vector<std::string> names;
			const auto add = [&](std::uint32_t a_localId, std::string_view a_plugin) {
				auto* perk = a_plugin.empty() ? nullptr : dataHandler->LookupForm<RE::BGSPerk>(a_localId, a_plugin);
				if (perk && a_player->GetPerkRank(perk) > 0) {
					if (auto name = NameOf(perk); !name.empty() && std::ranges::find(names, name) == names.end()) {
						names.push_back(std::move(name));
					}
				}
			};
			for (const auto& row : generated::kPerkRanks) {
				add(row.localId, row.plugin);
				add(row.femaleLocalId, row.femalePlugin);  // Black Widow and the like; empty for most perks
			}
			return names.empty() ? std::string{} : names[std::uniform_int_distribution<std::size_t>(0, names.size() - 1)(a_rng)];
		}

		// A random quest the player has selected in the Pip-Boy. Quests with objectives on the HUD are read
		// from the player's objective list; the selected ones carry the quest's "active" flag (0x0800, the flag
		// behind Papyrus Quest.IsActive; unverified in-game). If none is flagged, any quest with a shown
		// objective is used.
		std::string TrackedQuest(RE::PlayerCharacter* a_player, std::mt19937& a_rng)
		{
			constexpr std::uint16_t kActiveFlag = 0x0800;
			constexpr std::int32_t  kDisplayed = 1;  // QUEST_OBJECTIVE_STATE: 0 dormant, 1 displayed, 2 completed, ...
			std::vector<std::string> active;
			std::vector<std::string> shown;
			for (const auto& entry : a_player->objectives) {
				auto* quest = entry.objective ? entry.objective->ownerQuest : nullptr;
				if (!quest || entry.enstanceState.underlying() != kDisplayed) {
					continue;
				}
				auto  name = NameOf(quest);
				auto& list = (quest->data.flags & kActiveFlag) ? active : shown;
				if (!name.empty() && std::ranges::find(list, name) == list.end()) {
					list.push_back(std::move(name));
				}
			}
			auto& pick = active.empty() ? shown : active;
			return pick.empty() ? std::string{} : pick[std::uniform_int_distribution<std::size_t>(0, pick.size() - 1)(a_rng)];
		}

		// The furthest main quest the player has completed: the last completed one in data/quests/main_quests.json order.
		std::string StoryQuest()
		{
			auto* dataHandler = RE::TESDataHandler::GetSingleton();
			std::string last;
			for (const auto& row : generated::kChecks) {
				if (!row.key.starts_with("mq.") || !dataHandler) {
					continue;
				}
				auto* quest = dataHandler->LookupForm<RE::TESQuest>(row.localId, row.plugin);
				if (quest && (quest->data.flags & detect::QuestCompletedDetector::kCompletedFlag)) {
					last = row.name;
				}
			}
			return last;
		}

		// The cause values only the game knows, read on the game thread at the moment of death. A value left
		// empty makes the templates that use it unusable for this death.
		Causes::Values GameValues(RE::PlayerCharacter* a_player, RE::TESObjectREFR* a_killer)
		{
			static std::mt19937 rng{ std::random_device{}() };  // static: one generator, made on first use
			TrackWorldspace();
			Causes::Values v;
			v["level"] = std::to_string(a_player->GetLevel());
			if (const char* name = a_player->GetDisplayFullName(); name && *name) {
				v["playername"] = name;
			}
			if (auto* npc = a_player->GetNPC()) {
				const auto sex = npc->GetSex();
				v["sex"] = sex == RE::SEX::kFemale ? "female" : sex == RE::SEX::kMale ? "male" : "";
			}
			v["powerarmor"] = RE::PowerArmor::PlayerInPowerArmor() ? "yes" : "no";
			v["weapon"] = WeaponName(a_player);
			v["perk"] = RandomPerk(a_player, rng);
			v["trackedquest"] = TrackedQuest(a_player, rng);
			v["storyquest"] = StoryQuest();
			if (a_killer && a_killer != a_player) {  // no killer: a fall, radiation, your own grenade
				if (const char* name = a_killer->GetDisplayFullName(); name && *name) {
					v["killer"] = name;
				}
			}
			if (auto* location = a_player->GetCurrentLocation(); location && location->GetFullName()) {
				v["location"] = location->GetFullName();
			}
			std::scoped_lock lock(g_lock);
			v["worldspace"] = g_lastWorldspace;
			auto companion = NameOf(g_companionBase);
			v["companionname"] = companion.empty() ? NameOf(g_dogmeatBase) : companion;
			return v;
		}

		class DeathSink final : public RE::BSTEventSink<RE::TESDeathEvent>
		{
		public:
			RE::BSEventNotifyControl ProcessEvent(const RE::TESDeathEvent& a_event, RE::BSTEventSource<RE::TESDeathEvent>*) override
			{
				auto* player = RE::PlayerCharacter::GetSingleton();
				if (!player || a_event.actorDying.get() != player || g_diedThisLife.exchange(true)) {
					return RE::BSEventNotifyControl::kContinue;
				}
				const auto now = std::chrono::steady_clock::now();
				{
					std::scoped_lock lock(g_lock);
					// Loop guard: our own kill from an incoming DeathLink is not sent and not counted.
					if (g_killedByUs && now - *g_killedByUs < kGuardWindow) {
						g_killedByUs.reset();
						REX::INFO("DeathLink: player died from an incoming DeathLink; not sent");
						return RE::BSEventNotifyControl::kContinue;
					}
				}
				if (!g_enabled) {
					return RE::BSEventNotifyControl::kContinue;
				}
				auto values = GameValues(player, a_event.actorKiller.get());
				std::string known;  // for checking causes: the details this death can use
				for (const auto& [name, value] : values) {
					if (!value.empty()) {
						known += std::format("{}{}={}", known.empty() ? "" : ", ", name, value);
					}
				}
				REX::INFO("DeathLink: details of this death: {}", known);
				std::scoped_lock lock(g_lock);
				++g_deaths;
				const int amnesty = std::max(1, g_amnesty.load());
				if (g_deaths < amnesty) {
					REX::INFO("DeathLink: death {} of {}; not sent (amnesty)", g_deaths, amnesty);
					g_afterRespawn = std::format("DeathLink amnesty: death {} of {}, not shared.", g_deaths, amnesty);
					return RE::BSEventNotifyControl::kContinue;
				}
				g_deaths = 0;
				g_outgoing = Outgoing{ std::move(values), now };
				REX::INFO("DeathLink: player died; queued for sending");
				return RE::BSEventNotifyControl::kContinue;
			}
		};
		DeathSink g_sink;

		bool WaitMenuOpen()
		{
			auto* ui = RE::UI::GetSingleton();
			if (!ui) {
				return true;
			}
			for (const auto name : kWaitMenus) {
				if (ui->GetMenuOpen(RE::BSFixedString(name))) {
					return true;
				}
			}
			return false;
		}

		// Game thread: apply the waiting incoming death, if the player can die now.
		void ApplyIncoming()
		{
			std::optional<Incoming> death;
			{
				std::scoped_lock lock(g_lock);
				if (!g_incoming) {
					return;
				}
				if (std::chrono::steady_clock::now() - g_incoming->when > kStale) {
					REX::INFO("DeathLink: death from {} dropped (waited too long)", g_incoming->source);
					g_incoming.reset();
					return;
				}
				if (WaitMenuOpen()) {
					return;  // try again next tick
				}
				death = std::exchange(g_incoming, std::nullopt);
			}
			auto* player = RE::PlayerCharacter::GetSingleton();
			if (!player || player->IsDead(false) || g_diedThisLife) {
				REX::INFO("DeathLink: death from {} ignored; the player is already dead", death->source);
				return;
			}
			{
				std::scoped_lock lock(g_lock);
				g_killedByUs = std::chrono::steady_clock::now();
			}
			// Shown now and again after the respawn: the reload drops a notice that was not read in time.
			const auto text = std::format("DeathLink from {}: {}", death->source, death->cause.empty() ? "no cause given" : death->cause);
			net::Status::Notify(text);
			ShowAfterRespawn(text);
			REX::INFO("DeathLink: killing the player (from {}: {})", death->source, death->cause);
			player->KillImpl(nullptr, 0.0f, true, false);
		}

		void LoadTemplates()
		{
			std::vector<std::string> problems;
			std::vector<Causes::Template> loaded;
			if (std::ifstream file{ std::string(kTemplateFile) }) {
				std::stringstream text;
				text << file.rdbuf();
				loaded = Causes::Parse(text.str(), problems);
				for (const auto& p : problems) {
					REX::WARN("DeathLink: {}: {}", kTemplateFile, p);
				}
			} else {
				REX::INFO("DeathLink: no {}; using the built-in causes", kTemplateFile);
			}
			if (loaded.empty()) {
				loaded = Causes::Defaults();
			}
			REX::INFO("DeathLink: {} cause template(s)", loaded.size());
			std::scoped_lock lock(g_lock);
			g_templates = std::move(loaded);
		}
	}

	void Configure(bool a_enabled, int a_amnesty)
	{
		g_enabled = a_enabled;
		g_amnesty = std::max(1, a_amnesty);
		REX::INFO("DeathLink: {}{}", a_enabled ? "on" : "off", a_enabled ? std::format(", every {} death(s) sent", g_amnesty.load()) : "");
	}

	bool Enabled()
	{
		return g_enabled;
	}

	void OnDataReady()
	{
		LoadTemplates();
		if (auto* source = RE::TESDeathEvent::GetEventSource()) {
			source->RegisterSink(&g_sink);
		} else {
			REX::ERROR("DeathLink: death event source not found; deaths cannot be sent");
		}
		// Timer thread: never touches game data itself; it posts TrackWorldspace and ApplyIncoming to the game thread.
		g_thread = std::jthread([](std::stop_token a_stop) {
			std::mutex                  mutex;
			std::condition_variable_any wake;
			while (!a_stop.stop_requested()) {
				std::unique_lock lock(mutex);
				wake.wait_for(lock, a_stop, kTick, [] { return false; });
				if (g_inGame && !g_taskPending.exchange(true)) {
					F4SE::GetTaskInterface()->AddTask([] {
						TrackWorldspace();
						ApplyIncoming();
						g_taskPending = false;
					});
				}
			}
		});
	}

	void OnPreLoad()
	{
		g_inGame = false;
		std::scoped_lock lock(g_lock);
		if (g_outgoing) {  // the network side never took it: there was no connection
			g_afterRespawn = "DeathLink: your death was not shared (not connected).";
		}
		g_incoming.reset();  // never carry a death into the next save: dying reloads one
		g_outgoing.reset();
		g_lastWorldspace.clear();  // the next save may be somewhere else
	}

	void OnGameReady()
	{
		g_diedThisLife = false;
		g_inGame = true;
		std::string text;
		{
			std::scoped_lock lock(g_lock);
			text = std::exchange(g_afterRespawn, {});  // take it and leave "" behind
		}
		if (!text.empty()) {
			net::Status::Notify(std::move(text));
		}
	}

	void ShowAfterRespawn(std::string a_text)
	{
		std::scoped_lock lock(g_lock);
		g_afterRespawn = std::move(a_text);
	}

	void SetCompanions(std::uint32_t a_companionBase, std::uint32_t a_dogmeatBase)
	{
		std::scoped_lock lock(g_lock);
		g_companionBase = a_companionBase;
		g_dogmeatBase = a_dogmeatBase;
	}

	std::optional<Outgoing> TakeOutgoing()
	{
		std::scoped_lock lock(g_lock);
		return std::exchange(g_outgoing, std::nullopt);
	}

	void OnIncoming(std::string a_source, std::string a_cause)
	{
		if (!g_enabled) {
			return;
		}
		REX::INFO("DeathLink: received from {}: {}", a_source, a_cause);
		std::scoped_lock lock(g_lock);
		g_incoming = Incoming{ std::move(a_source), std::move(a_cause), std::chrono::steady_clock::now() };
	}

	std::vector<Causes::Template> Templates()
	{
		std::scoped_lock lock(g_lock);
		return g_templates;  // a copy: the network thread uses it outside the lock
	}

	std::string StatusLine()
	{
		if (!g_enabled) {
			return "DeathLink: off";
		}
		std::scoped_lock lock(g_lock);
		const int amnesty = std::max(1, g_amnesty.load());
		return amnesty == 1 ? "DeathLink: on, every death is shared" :
		                      std::format("DeathLink: on, {} of {} deaths until one is shared", g_deaths, amnesty);
	}
}
