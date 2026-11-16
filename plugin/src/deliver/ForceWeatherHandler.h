#pragma once

#include "deliver/Handler.h"

#include <unordered_map>

namespace deliver
{
	// "force_weather" (traps): switch the sky to a weather (WTHR), e.g. a radiation storm. Not an override:
	// the game's normal weather cycle takes over again later, so the storm passes on its own.
	// Weather only exists outdoors. Indoors the item is still accepted at once (so later items are not held
	// up for a whole dungeon) and the storm waits until the player is outside and the trap conditions pass.
	// A waiting storm is not saved: loading a save drops it.
	class ForceWeatherHandler final : public Handler
	{
	public:
		[[nodiscard]] std::string_view Kind() const override { return "force_weather"sv; }

		bool AddRow(const generated::ItemRow& a_row) override;
		void Deliver(const generated::ItemRow& a_row) override;
		void Update() override;
		void OnPreLoad() override { m_pending = nullptr; }

	private:
		std::unordered_map<std::string_view, RE::TESWeather*> m_weathers;  // row key -> weather
		RE::TESWeather*                                       m_pending{ nullptr };  // game task only
	};
}
