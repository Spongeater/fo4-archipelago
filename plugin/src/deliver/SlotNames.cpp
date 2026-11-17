#include "deliver/SlotNames.h"

#include "generated/Checks.gen.h"
#include "generated/Items.gen.h"
#include "state/SlotItems.h"

#include <shared_mutex>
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

		// Description per slot, read by the hook (the UI may ask from another thread).
		std::shared_mutex                                     g_textLock;
		std::unordered_map<const RE::TESDescription*, std::string> g_text;

		// --- The GetDescription detour ---------------------------------------------------------------
		// The function starts with push rsi / push rdi / push r15 (40 56 57 41 57): five bytes, whole
		// instructions, nothing position-dependent. The detour overwrites them with a jump to Hook(); the stub
		// below runs those five bytes and jumps back to GetDescription+5, so calling the stub calls the original.
		constexpr std::array<std::uint8_t, 5> kPrologue{ 0x40, 0x56, 0x57, 0x41, 0x57 };

		using GetDescription_t = void (*)(RE::TESDescription*, RE::BSString&, const RE::TESForm*);
		GetDescription_t g_original = nullptr;

		// BSString keeps its fields private and has no "set from text"; this mirrors its layout to replace
		// the text. The static_asserts stop the build if the layout ever changes.
		struct StringFields
		{
			char*         data;
			std::uint16_t size;
			std::uint16_t capacity;
		};
		static_assert(sizeof(RE::BSString) == 0x10);
		static_assert(sizeof(StringFields) <= sizeof(RE::BSString));

		void SetText(RE::BSString& a_out, const std::string& a_text)
		{
			auto&      f = reinterpret_cast<StringFields&>(a_out);
			const auto length = static_cast<std::uint16_t>(std::min<std::size_t>(a_text.size(), 0xFFFE));
			auto*      buffer = RE::calloc<char>(length + 1u);  // game heap, zeroed: ends with a null
			std::memcpy(buffer, a_text.data(), length);
			if (f.data) {
				RE::free(f.data);
			}
			f.data = buffer;
			f.size = length;
			f.capacity = static_cast<std::uint16_t>(length + 1u);
		}

		void Hook(RE::TESDescription* a_this, RE::BSString& a_out, const RE::TESForm* a_form)
		{
			g_original(a_this, a_out, a_form);
			std::shared_lock lock(g_textLock);
			if (const auto it = g_text.find(a_this); it != g_text.end()) {
				SetText(a_out, it->second);
			}
		}
	}

	void InstallDescriptionHook()
	{
		REL::Relocation<std::uintptr_t> fn{ RE::ID::TESDescription::GetDescription };
		const auto*                     code = reinterpret_cast<const std::uint8_t*>(fn.address());
		if (!std::equal(kPrologue.begin(), kPrologue.end(), code)) {
			REX::ERROR("SlotNames: GetDescription does not start as expected; slot descriptions stay as in the ESP");
			return;
		}
		auto& trampoline = REL::GetTrampoline();
		// Stub: the five original bytes, then jmp [rip+0] to GetDescription+5 (FF 25 00000000 + 8-byte address).
		auto* stub = static_cast<std::uint8_t*>(trampoline.allocate(5 + 14));
		std::memcpy(stub, kPrologue.data(), kPrologue.size());
		const std::array<std::uint8_t, 6> jmp{ 0xFF, 0x25, 0x00, 0x00, 0x00, 0x00 };
		std::memcpy(stub + 5, jmp.data(), jmp.size());
		const std::uintptr_t back = fn.address() + kPrologue.size();
		std::memcpy(stub + 11, &back, sizeof(back));
		g_original = reinterpret_cast<GetDescription_t>(stub);
		trampoline.write_jmp<5>(fn.address(), reinterpret_cast<std::uintptr_t>(&Hook));
		REX::INFO("SlotNames: description hook installed at 0x{:X}", fn.offset());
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
		std::size_t                                                named = 0;
		std::unordered_map<const RE::TESDescription*, std::string> text;
		for (const auto& slot : g_slots) {
			const auto entry = state::SlotItems::Get(slot.key);
			const auto name = entry ? std::format("{} ({})", entry->item, entry->player) : slot.own;
			if (RE::TESFullName::GetFullName(*slot.perk) != name) {
				RE::TESFullName::SetFullName(*slot.perk, name);
			}
			if (entry) {
				// static_cast finds the TESDescription part of the perk (BGSPerk derives from it).
				text.emplace(static_cast<const RE::TESDescription*>(slot.perk), DescriptionFor(entry->player, entry->flags));
				++named;
			}
		}
		{
			std::unique_lock lock(g_textLock);
			g_text = std::move(text);
		}
		REX::INFO("SlotNames: {} of {} slot(s) named after their item", named, g_slots.size());
	}

	void ApplyLater()
	{
		F4SE::GetTaskInterface()->AddTask([] { Apply(); });
	}
}
