#include "deliver/ForceWeatherHandler.h"

#include "deliver/TrapGuard.h"

namespace deliver
{
	bool ForceWeatherHandler::AddRow(const generated::ItemRow& a_row)
	{
		auto* dataHandler = RE::TESDataHandler::GetSingleton();
		auto* weather = dataHandler ? dataHandler->LookupForm<RE::TESWeather>(a_row.localId, a_row.plugin) : nullptr;
		if (!weather) {
			REX::WARN("Item {}: weather {}:0x{:06X} not found, skipped", a_row.key, a_row.plugin, a_row.localId);
			return false;
		}
		m_weathers.emplace(a_row.key, weather);
		return true;
	}

	void ForceWeatherHandler::Deliver(const generated::ItemRow& a_row)
	{
		const auto it = m_weathers.find(a_row.key);
		if (it != m_weathers.end()) {
			m_pending = it->second;  // applied by Update(), at once if the player is outdoors
			Update();
			if (m_pending) {
				REX::INFO("Trap: {} waits until the player is outdoors", a_row.name);
			}
		}
	}

	void ForceWeatherHandler::Update()
	{
		if (!m_pending) {
			return;
		}
		auto* player = RE::PlayerCharacter::GetSingleton();
		auto* cell = player ? player->GetParentCell() : nullptr;
		auto* sky = RE::Sky::GetSingleton();
		if (!sky || !cell || cell->IsInterior() || !TrapGuard::WaitReason().empty()) {
			return;
		}
		auto* ui = RE::UI::GetSingleton();
		if (ui && (ui->GetMenuOpen(RE::BSFixedString("LoadingMenu"sv)) || ui->GetMenuOpen(RE::BSFixedString("PauseMenu"sv)))) {
			return;
		}
		sky->ForceWeather(m_pending, false);  // false: no override, so the weather cycle resumes later
		REX::INFO("Trap: weather 0x{:08X} forced", m_pending->GetFormID());
		m_pending = nullptr;
	}
}
