#pragma once

#include "generated/Checks.gen.h"

#include <functional>

namespace detect
{
	// Called by a detector when a check's condition is met. Repeats are fine; the queue ignores them.
	using Emit = std::function<void(std::string_view a_key)>;

	// One way of noticing something in the game. Each rule kind in the data has exactly one detector.
	// Adding a new kind = a new subclass plus one line in Detectors.cpp; nothing else changes.
	// (A pure virtual "= 0" method is like a GDScript method a subclass must override.)
	class Detector
	{
	public:
		virtual ~Detector() = default;

		// The rule kind this detector handles, e.g. "quest_completed".
		[[nodiscard]] virtual std::string_view Kind() const = 0;

		// Game data is ready: resolve the row's forms. Return false to skip the row (log why).
		virtual bool AddRow(const generated::CheckRow& a_row) = 0;

		// All rows added. Start hooks or timers here.
		virtual void Start() {}

		// A save is about to load: stop reading game state until OnGameLoaded.
		virtual void OnPreLoad() {}

		// A new game started or a save finished loading. Re-check everything (catch-up).
		virtual void OnGameLoaded() {}

		virtual void Stop() {}

	protected:
		explicit Detector(Emit a_emit) :
			emit(std::move(a_emit))
		{}

		Emit emit;
	};
}
