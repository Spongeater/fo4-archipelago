#pragma once

#include "detect/Detector.h"

#include <atomic>
#include <unordered_map>

namespace detect
{
	// Rule kind "actor_killed": fires when an actor whose base record is the row's NPC dies,
	// whoever killed it (Swan). v1 has no catch-up: a target that died before the mod was
	// installed is not seen.
	class ActorKilledDetector final :
		public Detector,
		public RE::BSTEventSink<RE::TESDeathEvent>
	{
	public:
		explicit ActorKilledDetector(Emit a_emit) :
			Detector(std::move(a_emit))
		{}

		[[nodiscard]] std::string_view Kind() const override { return "actor_killed"sv; }

		bool AddRow(const generated::CheckRow& a_row) override;
		void Start() override;
		void OnPreLoad() override { m_inGame = false; }
		void OnGameLoaded() override { m_inGame = true; }

		RE::BSEventNotifyControl ProcessEvent(const RE::TESDeathEvent& a_event, RE::BSTEventSource<RE::TESDeathEvent>*) override;

	private:
		std::unordered_map<RE::TESForm*, std::vector<std::string_view>> m_byNPC;  // base NPC -> keys; filled at data ready
		std::atomic<bool>                                               m_inGame{ false };
	};
}
