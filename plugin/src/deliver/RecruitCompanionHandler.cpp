#include "deliver/RecruitCompanionHandler.h"

#include "generated/Checks.gen.h"
#include "state/Unlocks.h"

namespace deliver
{
	namespace
	{
		constexpr std::int32_t kCapsInstead = 500;  // the companion has been yours before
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
		m_caps = dataHandler->LookupForm<RE::TESBoundObject>(0x00000F, "Fallout4.esm"sv);  // Caps001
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
		state::Unlocks::Add(companion.link);
		bool        hasBeen = false;
		std::size_t known = 0;
		{
			std::scoped_lock lock(m_lock);
			hasBeen = std::ranges::any_of(companion.bases, [&](std::uint32_t a_base) { return m_hasBeen.contains(a_base); });
			known = m_hasBeen.size();
		}
		REX::INFO("Companion: {}: has been a companion {} ({} former companion record(s) known)", companion.name, hasBeen, known);
		if (hasBeen) {
			if (auto* player = RE::PlayerCharacter::GetSingleton(); player && m_caps) {
				player->AddObjectToContainer(m_caps, nullptr, kCapsInstead, nullptr, RE::ITEM_REMOVE_REASON::kNone);
			}
			REX::INFO("Companion: {} has been your companion before; {} caps instead", companion.name, kCapsInstead);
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

	void RecruitCompanionHandler::OnPreLoad()
	{
		m_reported = false;
		std::scoped_lock lock(m_lock);
		m_actions.clear();
		m_hasBeen.clear();
		m_dismissRequested.clear();
	}
}
