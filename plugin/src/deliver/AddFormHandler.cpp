#include "deliver/AddFormHandler.h"

namespace deliver
{
	bool AddFormHandler::AddRow(const generated::ItemRow& a_row)
	{
		auto* dataHandler = RE::TESDataHandler::GetSingleton();
		auto* form = dataHandler ? dataHandler->LookupForm(a_row.localId, a_row.plugin) : nullptr;
		if (!form) {
			REX::WARN("Item {}: form {}:0x{:06X} not found, skipped", a_row.key, a_row.plugin, a_row.localId);
			return false;
		}
		// Only "bound objects" (things that can sit in an inventory) can be added.
		if (!form->IsBoundObject()) {
			REX::WARN("Item {}: form {}:0x{:06X} is not an inventory object, skipped", a_row.key, a_row.plugin, a_row.localId);
			return false;
		}
		// TESBoundObject derives from TESForm through single inheritance, so a static_cast is safe here.
		m_forms.emplace(a_row.key, static_cast<RE::TESBoundObject*>(form));
		return true;
	}

	void AddFormHandler::Deliver(const generated::ItemRow& a_row)
	{
		auto* player = RE::PlayerCharacter::GetSingleton();
		const auto it = m_forms.find(a_row.key);
		if (!player || it == m_forms.end()) {
			return;
		}
		// Same virtual the game uses when an item moves into a container. nullptr: no extra data, no source.
		player->AddObjectToContainer(it->second, nullptr, a_row.count, nullptr, RE::ITEM_REMOVE_REASON::kNone);
	}
}
