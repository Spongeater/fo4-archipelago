#pragma once

#include "deliver/Handler.h"

#include <unordered_map>

namespace deliver
{
	// "add_form": put `count` of one inventory form (caps, ammo, aid, ...) into the player's inventory.
	class AddFormHandler final : public Handler
	{
	public:
		[[nodiscard]] std::string_view Kind() const override { return "add_form"sv; }

		bool AddRow(const generated::ItemRow& a_row) override;
		void Deliver(const generated::ItemRow& a_row) override;

	private:
		std::unordered_map<std::string_view, RE::TESBoundObject*> m_forms;  // row key -> form
	};
}
