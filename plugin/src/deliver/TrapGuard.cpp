#include "deliver/TrapGuard.h"

namespace deliver::TrapGuard
{
	namespace
	{
		// Vault 111 and its interior entrance location (Fallout4.esm local IDs, from the object export).
		constexpr std::array<std::uint32_t, 2> kVault111Ids{ 0x01F3FE, 0x01F400 };
		std::vector<RE::BGSLocation*>          g_vault111;
	}

	void OnDataReady()
	{
		auto* dataHandler = RE::TESDataHandler::GetSingleton();
		for (const auto id : kVault111Ids) {
			if (auto* loc = dataHandler ? dataHandler->LookupForm<RE::BGSLocation>(id, "Fallout4.esm"sv) : nullptr) {
				g_vault111.push_back(loc);
			} else {
				REX::WARN("TrapGuard: Vault 111 location Fallout4.esm:0x{:06X} not found", id);
			}
		}
	}

	std::string WaitReason()
	{
		auto* ui = RE::UI::GetSingleton();
		if (ui && ui->GetMenuOpen(RE::BSFixedString("DialogueMenu"sv))) {
			return "trap: in dialogue";
		}
		auto* player = RE::PlayerCharacter::GetSingleton();
		auto* cell = player ? player->GetParentCell() : nullptr;
		// Only the vault interior: the Vault 111 location may also cover the hill outside.
		if (cell && cell->IsInterior() && std::ranges::find(g_vault111, player->currentLocation) != g_vault111.end()) {
			return "trap: inside Vault 111";
		}
		return {};
	}
}
