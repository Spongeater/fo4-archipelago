#include "deliver/SpawnUniqueHandler.h"

#include "state/Unlocks.h"

namespace deliver
{
	SpawnUniqueHandler::SpawnUniqueHandler()
	{
		s_instance = this;
	}

	SpawnUniqueHandler::~SpawnUniqueHandler()
	{
		s_instance = nullptr;
	}

	bool SpawnUniqueHandler::AddRow(const generated::ItemRow& a_row)
	{
		auto* dataHandler = RE::TESDataHandler::GetSingleton();
		auto* form = dataHandler ? dataHandler->LookupForm(a_row.localId, a_row.plugin) : nullptr;
		if (!form || (!form->Is(RE::ENUM_FORM_ID::kLVLI) && !form->Is(RE::ENUM_FORM_ID::kWEAP))) {
			REX::WARN("Item {}: {}:0x{:06X} not found or not a leveled item list or weapon, skipped", a_row.key, a_row.plugin, a_row.localId);
			return false;
		}
		Unique unique{ a_row.text, form->GetFormID(), {}, {} };  // text: the in-game name
		for (const auto& m : generated::kItemMods) {
			if (m.item != a_row.key) {
				continue;
			}
			auto* mod = dataHandler->LookupForm(m.localId, m.plugin);
			if (!mod) {
				REX::WARN("Item {}: mod {}:0x{:06X} not found, built without it", a_row.key, m.plugin, m.localId);
				continue;
			}
			(m.kind == "list" ? unique.lists : unique.mods).push_back(mod->GetFormID());
		}
		m_byKey.insert_or_assign(a_row.key, std::move(unique));
		return true;
	}

	void SpawnUniqueHandler::Deliver(const generated::ItemRow& a_row)
	{
		const auto it = m_byKey.find(a_row.key);
		if (it == m_byKey.end()) {
			return;
		}
		const auto& u = it->second;
		state::Unlocks::AddCount(a_row.key);  // the check counts copies beyond the delivered ones (ItemNamedDetector)
		std::scoped_lock lock(m_lock);
		m_pending.push_back(static_cast<std::int32_t>(u.form));
		m_pending.push_back(static_cast<std::int32_t>(u.lists.size()));
		for (const auto id : u.lists) {
			m_pending.push_back(static_cast<std::int32_t>(id));
		}
		m_pending.push_back(static_cast<std::int32_t>(u.mods.size()));
		for (const auto id : u.mods) {
			m_pending.push_back(static_cast<std::int32_t>(id));
		}
		REX::INFO("Unique: {} queued for the shim to build ({} mod list(s), {} mod(s))", u.name, u.lists.size(), u.mods.size());
	}

	std::vector<std::int32_t> SpawnUniqueHandler::TakePending()
	{
		auto* self = s_instance.load();
		if (!self) {
			return {};
		}
		std::scoped_lock lock(self->m_lock);
		return std::exchange(self->m_pending, {});
	}

	void SpawnUniqueHandler::OnPreLoad()
	{
		std::scoped_lock lock(m_lock);
		if (!m_pending.empty()) {
			REX::WARN("Unique: queued weapon(s) dropped by a load");
			m_pending.clear();
		}
	}
}
