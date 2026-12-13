#include "deliver/RecruitCompanionHandler.h"

#include "generated/Checks.gen.h"
#include "net/Status.h"
#include "state/Unlocks.h"

namespace deliver
{
	namespace
	{
		constexpr std::int32_t kCapsInstead = 500;  // the companion has been yours before

		// "Companion: Piper" -> "Piper".
		std::string_view DisplayName(std::string_view a_itemName)
		{
			constexpr auto prefix = "Companion: "sv;
			return a_itemName.starts_with(prefix) ? a_itemName.substr(prefix.size()) : a_itemName;
		}
	}

	RecruitCompanionHandler::RecruitCompanionHandler()
	{
		s_instance = this;
	}

	RecruitCompanionHandler::~RecruitCompanionHandler()
	{
		s_instance = nullptr;
	}

	bool RecruitCompanionHandler::AddRow(const generated::ItemRow& a_row)
	{
		auto* dataHandler = RE::TESDataHandler::GetSingleton();
		if (!dataHandler) {
			return false;
		}
		Companion companion{ a_row.name, a_row.link, {} };
		// The linked location's rows name every record of this companion (game, then game.also).
		for (const auto& row : generated::kChecks) {
			if (row.key != a_row.link) {
				continue;
			}
			if (auto* npc = dataHandler->LookupForm<RE::TESNPC>(row.localId, row.plugin)) {
				companion.bases.push_back(npc->GetFormID());
			}
		}
		if (companion.bases.empty()) {
			REX::WARN("Item {}: no NPC records found through {}, skipped", a_row.key, a_row.link);
			return false;
		}
		// Untyped lookup: LookupForm<T> needs the exact form type, and caps are a MISC, not a plain TESBoundObject.
		if (auto* caps = dataHandler->LookupForm(0x00000F, "Fallout4.esm"sv); caps && caps->IsBoundObject()) {  // Caps001
			m_caps = static_cast<RE::TESBoundObject*>(caps);
		} else {
			REX::ERROR("Companion: Caps001 (Fallout4.esm:0x00000F) not found; an owned companion's item gives nothing");
		}
		auto& stored = m_byKey.insert_or_assign(a_row.key, std::move(companion)).first->second;
		for (const auto base : stored.bases) {
			m_byBase[base] = &stored;
		}
		return true;
	}

	// "Has been your companion" comes from the shim's poll (every 5 s). Right after a load that list is empty,
	// so a companion item waits for the first report rather than recruiting someone who should give caps.
	std::string RecruitCompanionHandler::WaitReason(const generated::ItemRow&) const
	{
		return m_reported ? std::string{} : std::string{ "companions not reported by the shim yet" };
	}

	void RecruitCompanionHandler::Queue(std::int32_t a_action, const std::vector<std::uint32_t>& a_bases)
	{
		std::scoped_lock lock(m_lock);
		m_actions.push_back(a_action);
		m_actions.push_back(static_cast<std::int32_t>(a_bases.size()));
		for (const auto base : a_bases) {
			m_actions.push_back(static_cast<std::int32_t>(base));
		}
	}

	void RecruitCompanionHandler::Deliver(const generated::ItemRow& a_row)
	{
		const auto it = m_byKey.find(a_row.key);
		if (it == m_byKey.end()) {
			return;
		}
		const auto& companion = it->second;
		// Owned = their item came before, or the game counts them as a former companion. Checked before Add.
		const bool  hadItem = state::Unlocks::Has(companion.link);
		state::Unlocks::Add(companion.link);
		bool        hasBeen = false;
		std::size_t known = 0;
		{
			std::scoped_lock lock(m_lock);
			hasBeen = std::ranges::any_of(companion.bases, [&](std::uint32_t a_base) { return m_hasBeen.contains(a_base); });
			known = m_hasBeen.size();
		}
		REX::INFO("Companion: {}: has been a companion {}, item received before {} ({} former companion record(s) known)",
			companion.name, hasBeen, hadItem, known);
		if (hasBeen || hadItem) {
			auto* player = RE::PlayerCharacter::GetSingleton();
			if (!player || !m_caps) {
				REX::ERROR("Companion: {}: player or Caps001 missing; no caps given", companion.name);
				return;
			}
			player->AddObjectToContainer(m_caps, nullptr, kCapsInstead, nullptr, RE::ITEM_REMOVE_REASON::kNone);
			// AddObjectToContainer shows nothing on screen; say what happened.
			net::Status::Notify(std::format("{} is already yours: {} caps instead.", DisplayName(companion.name), kCapsInstead));
			REX::INFO("Companion: {} already yours; {} caps instead", companion.name, kCapsInstead);
			return;
		}
		Queue(kRecruit, companion.bases);
		REX::INFO("Companion: {} queued for the shim to recruit", companion.name);
	}

	void RecruitCompanionHandler::ReportCurrent(std::uint32_t a_baseFormID)
	{
		auto* self = s_instance.load();
		if (!self) {
			return;
		}
		if (!self->m_reported.exchange(true)) {
			REX::INFO("Companion: first report from the shim since the load");
		}
		if (a_baseFormID == 0) {
			return;
		}
		const auto it = self->m_byBase.find(a_baseFormID);
		if (it == self->m_byBase.end()) {
			return;
		}
		const auto* companion = it->second;
		if (state::Unlocks::Option("companion_mode"sv) != "hard" || state::Unlocks::Has(companion->link)) {
			std::scoped_lock lock(self->m_lock);
			self->m_dismissRequested.erase(a_baseFormID);
			return;
		}
		{
			std::scoped_lock lock(self->m_lock);
			if (!self->m_dismissRequested.insert(a_baseFormID).second) {
				return;  // already asked; the shim reports again every poll until they have left
			}
		}
		self->Queue(kDismiss, { a_baseFormID });
		REX::INFO("Companion: {} joined without their item (hard mode); dismissing", companion->name);
	}

	void RecruitCompanionHandler::ReportHasBeenCompanion(std::uint32_t a_baseFormID)
	{
		if (auto* self = s_instance.load()) {
			std::scoped_lock lock(self->m_lock);
			self->m_hasBeen.insert(a_baseFormID);
		}
	}

	std::vector<std::int32_t> RecruitCompanionHandler::TakeActions()
	{
		auto* self = s_instance.load();
		if (!self) {
			return {};
		}
		std::scoped_lock lock(self->m_lock);
		self->m_dismissRequested.clear();  // a dismissal handed over now; ask again if they are still there next poll
		return std::exchange(self->m_actions, {});
	}

	bool RecruitCompanionHandler::IsUnlocked(const Companion& a_companion)
	{
		if (state::Unlocks::Has(a_companion.link)) {
			return true;
		}
		if (state::Unlocks::Option("companion_mode"sv) == "hard") {
			return false;  // hard: only the item unlocks
		}
		std::scoped_lock lock(m_lock);
		return std::ranges::any_of(a_companion.bases, [&](std::uint32_t a_base) { return m_hasBeen.contains(a_base); });
	}

	std::string RecruitCompanionHandler::Summon(std::string_view a_itemKey)
	{
		auto* self = s_instance.load();
		if (!self) {
			return "Archipelago is not ready yet.";
		}
		const auto it = self->m_byKey.find(a_itemKey);
		if (it == self->m_byKey.end()) {
			REX::WARN("Companion: summon: no companion for '{}' (its DLC missing?)", a_itemKey);
			return "That companion is not in this game.";
		}
		const auto& companion = it->second;
		const auto  name = DisplayName(companion.name);
		if (!self->m_reported) {
			return "Companions are still being checked. Try again in a few seconds.";
		}
		if (!self->IsUnlocked(companion)) {
			REX::INFO("Companion: summon {}: not unlocked", name);
			return state::Unlocks::Option("companion_mode"sv) == "hard" ?
			           std::format("{} needs their Archipelago item first.", name) :
			           std::format("{} is not unlocked yet: meet them in the game or receive their item.", name);
		}
		self->Queue(kRecruit, companion.bases);
		REX::INFO("Companion: summon {}: queued for the shim to recruit", name);
		return {};
	}

	std::vector<std::string> RecruitCompanionHandler::UnlockedNames()
	{
		std::vector<std::string> names;
		auto*                    self = s_instance.load();
		if (!self) {
			return names;
		}
		for (const auto& [key, companion] : self->m_byKey) {  // [key, value]: unpacks each map entry
			if (self->IsUnlocked(companion)) {
				names.emplace_back(DisplayName(companion.name));
			}
		}
		std::ranges::sort(names);
		return names;
	}

	void RecruitCompanionHandler::OnPreLoad()
	{
		m_reported = false;
		std::scoped_lock lock(m_lock);
		m_actions.clear();
		m_hasBeen.clear();
		m_dismissRequested.clear();
	}
}
