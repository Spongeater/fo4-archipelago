#include "deliver/SpawnActorHandler.h"

#include "deliver/TrapGuard.h"

namespace deliver
{
	bool SpawnActorHandler::AddRow(const generated::ItemRow& a_row)
	{
		auto* dataHandler = RE::TESDataHandler::GetSingleton();
		auto* form = dataHandler ? dataHandler->LookupForm(a_row.localId, a_row.plugin) : nullptr;
		if (!form) {
			REX::WARN("Item {}: form {}:0x{:06X} not found, skipped", a_row.key, a_row.plugin, a_row.localId);
			return false;
		}
		if (!form->Is(RE::ENUM_FORM_ID::kLVLN) && !form->Is(RE::ENUM_FORM_ID::kNPC_)) {
			REX::WARN("Item {}: form {}:0x{:06X} is not a leveled actor list or an NPC, skipped", a_row.key, a_row.plugin, a_row.localId);
			return false;
		}
		m_forms.emplace(a_row.key, form);
		return true;
	}

	std::string SpawnActorHandler::WaitReason(const generated::ItemRow&) const
	{
		return TrapGuard::WaitReason();
	}

	void SpawnActorHandler::Deliver(const generated::ItemRow& a_row)
	{
		const auto it = m_forms.find(a_row.key);
		if (it == m_forms.end()) {
			return;
		}
		Enqueue(it->second, a_row.count);
		REX::INFO("Trap: {} queued for the shim ({} x 0x{:08X})", a_row.name, a_row.count, it->second->GetFormID());
	}

	void SpawnActorHandler::Enqueue(RE::TESForm* a_form, std::int32_t a_count)
	{
		std::scoped_lock lock(s_lock);
		s_pending.push_back(static_cast<std::int32_t>(a_form->GetFormID()));
		s_pending.push_back(a_count);
	}

	std::vector<std::int32_t> SpawnActorHandler::TakePending()
	{
		std::scoped_lock lock(s_lock);
		return std::exchange(s_pending, {});  // hand over the queue and leave it empty
	}

	void SpawnActorHandler::OnPreLoad()
	{
		std::scoped_lock lock(s_lock);
		if (!s_pending.empty()) {
			REX::WARN("Trap: {} queued spawn(s) dropped by a load", s_pending.size() / 2);
			s_pending.clear();
		}
	}
}
