#include "deathlink/DeathLink.h"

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
		std::vector<std::string>                             g_templates;

		std::jthread      g_thread;
		std::atomic<bool> g_taskPending{ false };

		std::string NameOf(std::uint32_t a_base)
		{
			auto* form = a_base ? RE::TESForm::GetFormByID(a_base) : nullptr;
			auto* npc = form ? form->As<RE::TESNPC>() : nullptr;
			return npc && npc->GetFullName() ? npc->GetFullName() : std::string{};
		}

		// The cause values only the game knows, read on the game thread at the moment of death. A value left
		// empty makes the templates that use it unusable for this death.
		Causes::Values GameValues(RE::PlayerCharacter* a_player, RE::TESObjectREFR* a_killer)
		{
			Causes::Values v;
			v["level"] = std::to_string(a_player->GetLevel());
			if (a_killer && a_killer != a_player) {  // no killer: a fall, radiation, your own grenade
				if (const char* name = a_killer->GetDisplayFullName(); name && *name) {
					v["killer"] = name;
				}
			}
			if (auto* location = a_player->GetCurrentLocation(); location && location->GetFullName()) {
				v["location"] = location->GetFullName();
			}
			if (auto* cell = a_player->GetParentCell(); cell && cell->IsExterior() && cell->worldSpace && cell->worldSpace->GetFullName()) {
				v["worldspace"] = cell->worldSpace->GetFullName();  // interiors have no worldspace
			}
			std::scoped_lock lock(g_lock);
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
				std::scoped_lock lock(g_lock);
				++g_deaths;
				const int amnesty = std::max(1, g_amnesty.load());
				if (g_deaths < amnesty) {
					REX::INFO("DeathLink: death {} of {}; not sent (amnesty)", g_deaths, amnesty);
					net::Status::Notify(std::format("DeathLink amnesty: death {} of {}, not shared.", g_deaths, amnesty));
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
			net::Status::Notify(death->cause.empty() ? std::format("DeathLink: {} died.", death->source) : "DeathLink: " + death->cause);
			REX::INFO("DeathLink: killing the player (from {}: {})", death->source, death->cause);
			player->KillImpl(nullptr, 0.0f, true, false);
		}

		void LoadTemplates()
		{
			std::vector<std::string> problems;
			std::vector<std::string> loaded;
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
		// Timer thread: never touches game data itself, only posts ApplyIncoming to the game thread.
		g_thread = std::jthread([](std::stop_token a_stop) {
			std::mutex                  mutex;
			std::condition_variable_any wake;
			while (!a_stop.stop_requested()) {
				std::unique_lock lock(mutex);
				wake.wait_for(lock, a_stop, kTick, [] { return false; });
				bool waiting = false;
				{
					std::scoped_lock state(g_lock);
					waiting = g_incoming.has_value();
				}
				if (waiting && g_inGame && !g_taskPending.exchange(true)) {
					F4SE::GetTaskInterface()->AddTask([] {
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
		g_incoming.reset();  // never carry a death into the next save: dying reloads one
		g_outgoing.reset();
	}

	void OnGameReady()
	{
		g_diedThisLife = false;
		g_inGame = true;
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

	std::vector<std::string> Templates()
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
