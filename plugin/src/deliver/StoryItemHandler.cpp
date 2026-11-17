#include "deliver/StoryItemHandler.h"

#include "deliver/OwnDelivery.h"
#include "state/DeliveredCopies.h"
#include "state/Pickups.h"
#include "state/StripSet.h"

namespace deliver
{
	bool StoryItemHandler::AddRow(const generated::ItemRow& a_row)
	{
		auto* dataHandler = RE::TESDataHandler::GetSingleton();
		auto* form = dataHandler ? dataHandler->LookupForm(a_row.localId, a_row.plugin) : nullptr;
		if (!form || !form->IsBoundObject()) {
			REX::WARN("Item {}: story item {}:0x{:06X} not found or not an inventory object, skipped", a_row.key, a_row.plugin, a_row.localId);
			return false;
		}
		// unordered_map keeps each element at a fixed address, so the pointer in m_byLink stays valid.
		auto& stored = m_byKey.insert_or_assign(a_row.key, Story{ a_row.name, static_cast<RE::TESBoundObject*>(form), a_row.count }).first->second;
		m_byLink[a_row.link] = &stored;
		if (!m_sinkAdded) {
			m_sinkAdded = true;
			state::Pickups::AddSink([this](std::string_view a_key) { OnPickup(a_key); });
		}
		return true;
	}

	void StoryItemHandler::OnPickup(std::string_view a_key)
	{
		const auto it = m_byLink.find(a_key);
		if (it == m_byLink.end()) {
			return;
		}
		const auto* story = it->second;
		if (!state::StripSet::Contains(a_key)) {
			REX::INFO("Story: {} kept ({})", story->name, state::StripSet::Known() ? "not an item in this seed" : "not connected to this seed yet");
			return;
		}
		if (state::DeliveredCopies::Any(a_key)) {
			REX::INFO("Story: {} kept (already received from the multiworld)", story->name);
			return;
		}
		// Not removed inside the container-changed event itself: queue it for the next tick.
		std::scoped_lock lock(m_lock);
		m_toTake.push_back(story);
	}

	void StoryItemHandler::Update()
	{
		std::vector<const Story*> toTake;
		{
			std::scoped_lock lock(m_lock);
			toTake.swap(m_toTake);
		}
		auto* player = RE::PlayerCharacter::GetSingleton();
		if (!player) {
			return;
		}
		for (const auto* story : toTake) {
			const auto before = player->GetInventoryObjectCount(story->object);
			RE::TESObjectREFR::RemoveItemData data(story->object, 1);
			player->RemoveItem(data);  // no other container: the item is gone
			const auto after = player->GetInventoryObjectCount(story->object);
			REX::INFO("Story: {} taken back until the multiworld sends it (held {} -> {})", story->name, before, after);
			const auto text = std::format("{} goes to the multiworld", story->name);
			RE::SendHUDMessage::ShowHUDMessage(text.c_str(), "", false, false);
		}
	}

	void StoryItemHandler::Deliver(const generated::ItemRow& a_row)
	{
		auto*      player = RE::PlayerCharacter::GetSingleton();
		const auto it = m_byKey.find(a_row.key);
		if (!player || it == m_byKey.end()) {
			return;
		}
		OwnDelivery::Expect(it->second.object->GetFormID(), it->second.count);  // not a pickup: no check, no swap
		player->AddObjectToContainer(it->second.object, nullptr, it->second.count, nullptr, RE::ITEM_REMOVE_REASON::kNone);
	}

	void StoryItemHandler::OnPreLoad()
	{
		std::scoped_lock lock(m_lock);
		m_toTake.clear();
	}
}
