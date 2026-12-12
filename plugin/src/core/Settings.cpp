#include "core/Settings.h"

#include <SimpleIni.h>
#include <spdlog/spdlog.h>

// SimpleIni pulls in <windows.h>, which #defines ERROR as a plain number and breaks REX::ERROR.
#undef ERROR

namespace core::Settings
{
	namespace
	{
		// Anonymous namespace = file-private, like a GDScript var nobody else can see.
		Values            g_values;
		std::atomic<bool> g_debugMode{ false };  // atomic: read on the network thread, set from the MCM

		constexpr auto kIniPath = "Data/F4SE/Plugins/FO4Archipelago.ini"sv;

		void ApplyLogLevel(const std::string& a_level)
		{
			const auto level = spdlog::level::from_str(a_level);  // unknown names map to "off"
			if (level == spdlog::level::off) {
				REX::WARN("Settings: unknown log level '{}', keeping current level", a_level);
				return;
			}
			spdlog::set_level(level);
			spdlog::flush_on(level);
		}
	}

	void Load()
	{
		namespace fs = std::filesystem;
		std::error_code ec;  // filesystem calls report errors here instead of throwing

		const fs::path path{ kIniPath };
		const auto     absolute = fs::absolute(path, ec);

		if (!fs::exists(path, ec)) {
			REX::WARN("Settings: no INI at {}, using defaults", absolute.string());
			return;
		}

		CSimpleIniA ini;
		ini.SetUnicode();
		if (ini.LoadFile(path.string().c_str()) < 0) {
			REX::ERROR("Settings: failed to parse {}, using defaults", absolute.string());
			return;
		}

		// Size and write time make it obvious when MO2 serves a stale copy from overwrite/.
		const auto size = fs::file_size(path, ec);
		const auto time = fs::last_write_time(path, ec);
		// floor<seconds> drops the sub-second digits; the time is UTC, the log's own clock is local.
		REX::INFO("Settings: loaded {} ({} bytes, modified {:%F %T} UTC)",
			absolute.string(), size,
			std::chrono::floor<std::chrono::seconds>(std::chrono::clock_cast<std::chrono::system_clock>(time)));

		g_values.logLevel = ini.GetValue("Log", "sLevel", g_values.logLevel.c_str());
		ApplyLogLevel(g_values.logLevel);
		REX::INFO("Settings: [Log] sLevel={}", g_values.logLevel);

		// clamp keeps a typo (0 or 999999) from stalling or flooding the game thread.
		const auto pollMs = ini.GetLongValue("Detect", "iQuestPollMs", static_cast<long>(g_values.questPollMs));
		g_values.questPollMs = static_cast<std::uint32_t>(std::clamp(pollMs, 100L, 10000L));
		REX::INFO("Settings: [Detect] iQuestPollMs={}", g_values.questPollMs);

		g_values.server = ini.GetValue("Archipelago", "sServer", "");
		g_values.slot = ini.GetValue("Archipelago", "sSlot", "");
		g_values.password = ini.GetValue("Archipelago", "sPassword", "");
		REX::INFO("Settings: [Archipelago] sServer={} sSlot={} sPassword={}",
			g_values.server, g_values.slot, g_values.password.empty() ? "(empty)" : "(set)");

		g_debugMode = ini.GetBoolValue("Debug", "bDebugMode", false);
		REX::INFO("Settings: [Debug] bDebugMode={}", g_debugMode.load());
		if (g_debugMode) {
			REX::WARN("Settings: debug mode is on; a save bound to another seed will be rebound to the server's seed");
		}
	}

	const Values& Get()
	{
		return g_values;
	}

	bool DebugMode()
	{
		return g_debugMode;
	}

	void SetDebugMode(bool a_on)
	{
		g_debugMode = a_on;
		REX::INFO("Settings: debug mode {} (from the MCM)", a_on ? "on" : "off");
		// Keep the file in step so the choice survives a restart. Load first: SaveFile rewrites the whole file.
		CSimpleIniA ini;
		ini.SetUnicode();
		const std::string path{ kIniPath };
		if (std::filesystem::exists(path) && ini.LoadFile(path.c_str()) < 0) {
			REX::ERROR("Settings: could not read {}; debug mode not saved", path);
			return;
		}
		ini.SetBoolValue("Debug", "bDebugMode", a_on);
		if (ini.SaveFile(path.c_str()) < 0) {
			REX::ERROR("Settings: could not write {}; debug mode not saved", path);
		}
	}
}
