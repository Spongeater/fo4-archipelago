#include "core/GameInfo.h"

#include "generated/Packs.gen.h"

namespace core::GameInfo
{
	namespace
	{
		constexpr auto kTargetRuntime = F4SE::RUNTIME_1_11_240;

		struct KnownPlugin
		{
			std::string_view file;
			std::string_view label;
		};

		// Diagnostics only. Which DLC content is used is decided by the data tables ("dlc" field),
		// not by this list.
		constexpr KnownPlugin kKnownPlugins[] = {
			{ "Fallout4.esm"sv, "Base game"sv },
			{ "DLCRobot.esm"sv, "Automatron"sv },
			{ "DLCworkshop01.esm"sv, "Wasteland Workshop"sv },
			{ "DLCCoast.esm"sv, "Far Harbor"sv },
			{ "DLCworkshop02.esm"sv, "Contraptions Workshop"sv },
			{ "DLCworkshop03.esm"sv, "Vault-Tec Workshop"sv },
			{ "DLCNukaWorld.esm"sv, "Nuka-World"sv },
			{ "Unofficial Fallout 4 Patch.esp"sv, "Unofficial Fallout 4 Patch"sv },
			{ "FO4Archipelago.esp"sv, "FO4Archipelago ESP"sv },
		};
	}

	void LogRuntime(const F4SE::LoadInterface* a_f4se)
	{
		const auto runtime = a_f4se->RuntimeVersion();
		REX::INFO("Runtime version {}", runtime.string());
		REX::INFO("F4SE version {}", a_f4se->F4SEVersion().string());

		if (runtime != kTargetRuntime) {
			REX::WARN("Runtime {} is not the target {}; untested", runtime.string(), kTargetRuntime.string());
		}
	}

	void LogLoadedMasters()
	{
		auto* dataHandler = RE::TESDataHandler::GetSingleton();
		if (!dataHandler) {
			REX::ERROR("TESDataHandler unavailable; cannot list plugins");
			return;
		}

		for (const auto& plugin : kKnownPlugins) {
			// LookupLoadedModByName only finds plugins that are active in the load order.
			const auto* file = dataHandler->LookupLoadedModByName(plugin.file);
			if (file) {
				if (file->IsLight()) {
					REX::INFO("Plugin {} ({}): loaded, light index FE:{:03X}", plugin.file, plugin.label, file->GetSmallFileCompileIndex());
				} else {
					REX::INFO("Plugin {} ({}): loaded, index {:02X}", plugin.file, plugin.label, file->GetCompileIndex());
				}
			} else {
				REX::INFO("Plugin {} ({}): not loaded", plugin.file, plugin.label);
			}
		}
	}

	std::vector<std::string> MissingPacks(const std::vector<std::string>& a_packs)
	{
		std::vector<std::string> out;
		auto*                    dataHandler = RE::TESDataHandler::GetSingleton();
		for (const auto& key : a_packs) {
			const auto pack = std::ranges::find(generated::kPacks, std::string_view{ key }, &generated::PackRow::key);
			if (pack == generated::kPacks.end()) {
				out.push_back(key + " (unknown to this version of the mod)");
				continue;
			}
			std::string missing;
			// masters is "a.esm|b.esl": std::views::split walks the parts, like GDScript's String.split("|").
			for (const auto part : std::views::split(pack->masters, '|')) {
				const std::string_view file{ part.begin(), part.end() };
				if (!dataHandler || !dataHandler->LookupLoadedModByName(file)) {
					missing += (missing.empty() ? "" : ", ") + std::string{ file };
				}
			}
			if (!missing.empty()) {
				out.push_back(std::format("{} ({})", pack->name, missing));
			}
		}
		return out;
	}
}
