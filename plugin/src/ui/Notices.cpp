#include "ui/Notices.h"

#include <deque>
#include <mutex>

namespace ui::Notices
{
	namespace
	{
		constexpr std::size_t kPerFlush = 2;    // the HUD stacks a few; more at once scroll past unread
		constexpr std::size_t kMaxWaiting = 60;  // a long backlog (first connect) keeps only the newest

		// While one of these is open the HUD is hidden or covered, so notices wait.
		constexpr std::array kHidingMenus{
			"LoadingMenu"sv, "MainMenu"sv, "PauseMenu"sv, "PipboyMenu"sv, "ContainerMenu"sv, "BarterMenu"sv,
			"ExamineMenu"sv, "LooksMenu"sv, "TerminalMenu"sv, "CookingMenu"sv, "LockpickingMenu"sv, "BookMenu"sv,
			"LevelUpMenu"sv, "FaderMenu"sv, "MessageBoxMenu"sv, "SPECIALMenu"sv, "VATSMenu"sv,
		};

		std::mutex              g_lock;
		std::deque<std::string> g_waiting;

		bool HudReady()
		{
			auto* ui = RE::UI::GetSingleton();
			if (!ui || !ui->GetMenuOpen(RE::BSFixedString("HUDMenu"))) {
				return false;
			}
			for (const auto name : kHidingMenus) {
				if (ui->GetMenuOpen(RE::BSFixedString(name))) {
					return false;
				}
			}
			return true;
		}
	}

	void Push(std::string a_text)
	{
		REX::INFO("Notice queued: {}", a_text);
		std::scoped_lock lock(g_lock);
		g_waiting.push_back(std::move(a_text));
		while (g_waiting.size() > kMaxWaiting) {
			g_waiting.pop_front();
		}
	}

	void Flush()
	{
		if (!HudReady()) {
			return;
		}
		std::vector<std::string> now;
		{
			std::scoped_lock lock(g_lock);
			while (!g_waiting.empty() && now.size() < kPerFlush) {
				now.push_back(std::move(g_waiting.front()));
				g_waiting.pop_front();
			}
		}
		for (const auto& text : now) {  // outside the lock: the game call may take a moment
			REX::INFO("Notice shown: {}", text);
			RE::SendHUDMessage::ShowHUDMessage(text.c_str(), "", false, false);
		}
	}

	void Clear()
	{
		std::scoped_lock lock(g_lock);
		g_waiting.clear();
	}
}
