#include "deliver/TrapGuard.h"

#include "generated/TrapBlocks.gen.h"

namespace deliver::TrapGuard
{
	namespace
	{
		using Kind = generated::TrapBlockKind;

		// A trap-block row with its form resolved (only one pointer is set, by kind).
		struct Block
		{
			Kind                kind;
			RE::TESQuest*       quest{ nullptr };
			RE::BGSLocation*    location{ nullptr };
			RE::TESWorldSpace*  worldSpace{ nullptr };
			std::string_view    reason;
		};
		std::vector<Block> g_blocks;

		constexpr std::uint16_t kRunningFlag = 0x0001;  // TESQuest data.flags: the quest is running

		bool Applies(const Block& a_block, RE::PlayerCharacter* a_player, RE::TESObjectCELL* a_cell)
		{
			switch (a_block.kind) {
			case Kind::kQuestRunning:
				return (a_block.quest->data.flags & kRunningFlag) != 0;
			case Kind::kInteriorLocation:
				return a_cell && a_cell->IsInterior() && a_player->currentLocation == a_block.location;
			case Kind::kWorldspace:
				// An exterior cell knows its worldspace; interior cells have none.
				return a_cell && !a_cell->IsInterior() && a_cell->worldSpace == a_block.worldSpace;
			}
			return false;
		}
	}

	void OnDataReady()
	{
		auto* dataHandler = RE::TESDataHandler::GetSingleton();
		if (!dataHandler) {
			return;
		}
		for (const auto& row : generated::kTrapBlocks) {
			if (!dataHandler->LookupLoadedModByName(row.plugin)) {
				continue;  // a DLC the player does not have: nothing to guard
			}
			Block block{ .kind = row.kind, .reason = row.reason };
			bool  found = false;
			switch (row.kind) {
			case Kind::kQuestRunning:
				block.quest = dataHandler->LookupForm<RE::TESQuest>(row.localId, row.plugin);
				found = block.quest != nullptr;
				break;
			case Kind::kInteriorLocation:
				block.location = dataHandler->LookupForm<RE::BGSLocation>(row.localId, row.plugin);
				found = block.location != nullptr;
				break;
			case Kind::kWorldspace:
				block.worldSpace = dataHandler->LookupForm<RE::TESWorldSpace>(row.localId, row.plugin);
				found = block.worldSpace != nullptr;
				break;
			}
			if (found) {
				g_blocks.push_back(block);
			} else {
				REX::WARN("TrapGuard: {} form {}:0x{:06X} not found", row.key, row.plugin, row.localId);
			}
		}
		REX::INFO("TrapGuard: {} trap block(s) active", g_blocks.size());
	}

	std::string WaitReason()
	{
		auto* ui = RE::UI::GetSingleton();
		if (ui && ui->GetMenuOpen(RE::BSFixedString("DialogueMenu"sv))) {
			return "trap: in dialogue";
		}
		auto* player = RE::PlayerCharacter::GetSingleton();
		if (!player) {
			return {};
		}
		auto* cell = player->GetParentCell();
		for (const auto& block : g_blocks) {
			if (Applies(block, player, cell)) {
				return "trap: " + std::string{ block.reason };
			}
		}
		return {};
	}
}
