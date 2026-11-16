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

		// Extra conditions of this handler (traps wait out dialogue, weather waits for the outdoors).
		// Empty = deliver now. Called on a game task, after the general checks in the Deliverer passed.
		[[nodiscard]] virtual std::string WaitReason([[maybe_unused]] const generated::ItemRow& a_row) const { return {}; }

		// Give the item. Called on a game task, only when delivery is safe, and only for accepted rows.
		virtual void Deliver(const generated::ItemRow& a_row) = 0;

		// Every Deliverer tick while in game (game task), even with nothing to deliver: lets a handler finish
		// work it accepted earlier but could not do yet (a weather trap that waits for the outdoors).
		virtual void Update() {}

		// A save starts loading: drop pending work that belongs to the old save.
		virtual void OnPreLoad() {}
	};
}
