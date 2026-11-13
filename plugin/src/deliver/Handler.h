#pragma once

#include "generated/Items.gen.h"

namespace deliver
{
	// One way of giving an item to the player. Each handler kind in the data has exactly one handler.
	// Adding a new kind = a new subclass plus one line in Handlers.cpp; nothing else changes.
	class Handler
	{
	public:
		virtual ~Handler() = default;

		// The handler kind this class handles, e.g. "add_form".
		[[nodiscard]] virtual std::string_view Kind() const = 0;

		// Game data is ready: resolve the row's forms. Return false to skip the row (log why).
		virtual bool AddRow(const generated::ItemRow& a_row) = 0;

		// Give the item. Called on a game task, only when delivery is safe, and only for accepted rows.
		virtual void Deliver(const generated::ItemRow& a_row) = 0;
	};
}
