#include "deliver/SlotNames.h"

#include "generated/Checks.gen.h"
#include "generated/Items.gen.h"
#include "state/SlotItems.h"

#include <unordered_map>
#include <unordered_set>

namespace deliver::SlotNames
{
	namespace
	{
		constexpr std::uint32_t kProgression = 1;  // AP item flags (NetworkItem.flags)
		constexpr std::uint32_t kUseful = 2;

		struct Slot
		{
			std::string_view key;    // slot check key
			RE::BGSPerk*     perk;   // the placeholder (gendered perks have two per key)
			std::string      own;    // its name from the ESP, restored when nothing is known
		};

		std::vector<Slot> g_slots;  // filled once at data ready, read on the game thread
		bool              g_loggedHookBytes = false;

		// First bytes of TESDescription::GetDescription, so a hook can be designed from the real code.
		void LogHookBytes()
		{
			if (g_loggedHookBytes) {
				return;
			}
			g_loggedHookBytes = true;
			REL::Relocation<std::uintptr_t> fn{ RE::ID::TESDescription::GetDescription };
			const auto*                     bytes = reinterpret_cast<const std::uint8_t*>(fn.address());
			std::string                     hex;
			for (int i = 0; i < 24; ++i) {
				hex += std::format("{:02X} ", bytes[i]);
			}
			REX::INFO("SlotNames: GetDescription at 0x{:X} starts with {}", fn.offset(), hex);
		}
	}

	void OnDataReady()
	{
		if (!g_slots.empty()) {
			return;
		}
		std::unordered_set<std::string_view> slotKeys;
		for (const auto& r : generated::kPerkRanks) {
			slotKeys.insert(r.key);
		}
		auto* dataHandler = RE::TESDataHandler::GetSingleton();
		// Each slot's perk_owned row (and its alternative row for the second gender) names its placeholder.
		for (const auto& row : generated::kChecks) {
			if (!slotKeys.contains(row.key) || !dataHandler) {
				continue;
			}
			if (auto* perk = dataHandler->LookupForm<RE::BGSPerk>(row.localId, row.plugin)) {
				g_slots.push_back({ row.key, perk, std::string(RE::TESFullName::GetFullName(*perk)) });
			}
		}
		REX::INFO("SlotNames: {} perk slot placeholder(s)", g_slots.size());
	}

	std::string DescriptionFor(std::string_view a_player, std::uint32_t a_flags)
	{
		// Traps are shown as filler (no trap flag check on purpose).
		if (a_flags & kProgression) {
			return std::format("This item from {}'s world seems important.", a_player);
		}
		if (a_flags & kUseful) {
			return std::format("This item from {}'s world might come in handy.", a_player);
		}
		return std::format("This item from {}'s world appears to be worthless.", a_player);
	}

	void Apply()
	{
		LogHookBytes();
		std::size_t named = 0;
		for (const auto& slot : g_slots) {
			const auto entry = state::SlotItems::Get(slot.key);
			const auto name = entry ? std::format("{} ({})", entry->item, entry->player) : slot.own;
			if (RE::TESFullName::GetFullName(*slot.perk) != name) {
				RE::TESFullName::SetFullName(*slot.perk, name);
			}
			named += entry ? 1 : 0;
		}
		REX::INFO("SlotNames: {} of {} slot(s) named after their item", named, g_slots.size());
	}

	void ApplyLater()
	{
		F4SE::GetTaskInterface()->AddTask([] { Apply(); });
	}
}
