#include "deliver/TokenItemHandler.h"

#include "deliver/OwnDelivery.h"
#include "state/CheckQueue.h"
#include "state/StripSet.h"

namespace deliver
{
	bool TokenItemHandler::AddRow(const generated::ItemRow& a_row)
	{
		auto* dataHandler = RE::TESDataHandler::GetSingleton();
		auto* form = dataHandler ? dataHandler->LookupForm(a_row.localId, a_row.plugin) : nullptr;
		if (!form || !form->IsBoundObject()) {
			REX::WARN("Item {}: token {}:0x{:06X} not found or not an inventory object, skipped", a_row.key, a_row.plugin, a_row.localId);
			return false;
		}
		// unordered_map keeps each element at a fixed address, so the pointer in m_byLink stays valid.
		auto& stored = m_byKey.insert_or_assign(a_row.key, Token{ a_row.name, static_cast<RE::TESBoundObject*>(form), a_row.count }).first->second;
		m_byLink[a_row.link] = &stored;
		if (!m_sinkAdded) {
			m_sinkAdded = true;
			state::CheckQueue::AddSink([this](std::string_view a_key) { OnCheck(a_key); });
		}
		return true;
	}

	void TokenItemHandler::OnCheck(std::string_view a_key)
	{
		const auto it = m_byLink.find(a_key);
		if (it == m_byLink.end()) {
			return;
		}
		if (state::StripSet::Known() && state::StripSet::Contains(a_key)) {
			REX::INFO("Token: {} waits for the multiworld", it->second->name);
			return;
		}
		REX::INFO("Token: {} given now ({})", it->second->name,
			state::StripSet::Known() ? "not an item in this seed" : "not connected to this seed yet");
		std::scoped_lock lock(m_lock);
		m_toGive.push_back(it->second);
	}

	void TokenItemHandler::Give(const Token& a_token)
	{
		auto* player = RE::PlayerCharacter::GetSingleton();
		if (!player) {
			return;
		}
		OwnDelivery::Expect(a_token.object->GetFormID(), a_token.count);  // not a pickup: no check
		player->AddObjectToContainer(a_token.object, nullptr, a_token.count, nullptr, RE::ITEM_REMOVE_REASON::kNone);
	}

	void TokenItemHandler::Update()
	{
		std::vector<const Token*> toGive;
		{
			std::scoped_lock lock(m_lock);
			toGive.swap(m_toGive);
		}
		for (const auto* token : toGive) {
			Give(*token);
		}
	}

	void TokenItemHandler::Deliver(const generated::ItemRow& a_row)
	{
		const auto it = m_byKey.find(a_row.key);
		if (it != m_byKey.end()) {
			Give(it->second);
		}
	}

	void TokenItemHandler::OnPreLoad()
	{
		std::scoped_lock lock(m_lock);
		m_toGive.clear();
	}
}
