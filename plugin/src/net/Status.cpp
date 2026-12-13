#include "net/Status.h"

#include "core/Settings.h"
#include "deliver/Inbox.h"
#include "state/CheckQueue.h"
#include "state/ReceivedIndex.h"

#include <mutex>

namespace net::Status
{
	namespace
	{
		std::mutex  g_lock;
		State       g_state{ State::kOffline };
		std::string g_detail;  // refused: the server's reasons; wrong seed: which seed the save belongs to
		std::string g_error;

		std::string_view Name(State a_state)
		{
			switch (a_state) {
			case State::kOffline:    return "Offline (no server set in FO4Archipelago.ini)"sv;
			case State::kConnecting: return "Connecting..."sv;
			case State::kConnected:  return "Connected"sv;
			case State::kWaiting:    return "Connected, waiting for a save to load"sv;
			case State::kRefused:    return "Refused by the server"sv;
			case State::kWrongSeed:  return "Wrong save for this seed"sv;
			case State::kNewerSave:  return "Save from a newer version of the mod"sv;
			}
			return "?"sv;
		}
	}

	void Set(State a_state, std::string a_detail, std::string_view a_notice)
	{
		bool changed = false;
		{
			std::scoped_lock lock(g_lock);
			changed = g_state != a_state || g_detail != a_detail;
			g_state = a_state;
			g_detail = std::move(a_detail);
			if (a_state == State::kConnected) {
				g_error.clear();
			}
		}
		if (changed && !a_notice.empty()) {
			Notify(std::string(a_notice));
		}
	}

	void SetError(std::string a_error)
	{
		std::scoped_lock lock(g_lock);
		g_error = std::move(a_error);
	}

	State Get()
	{
		std::scoped_lock lock(g_lock);
		return g_state;
	}

	std::string Text()
	{
		State       state;
		std::string detail, error;
		{
			std::scoped_lock lock(g_lock);
			state = g_state;
			detail = g_detail;
			error = g_error;
		}
		const auto& settings = core::Settings::Get();
		auto        text = std::format("Archipelago: {}\n", Name(state));
		if (!detail.empty()) {
			text += detail + "\n";
		}
		text += std::format("Server: {}\nSlot: {}\n", settings.server.empty() ? "(none)" : settings.server,
			settings.slot.empty() ? "(none)" : settings.slot);
		text += std::format("Checks found: {}\nItems received: {} of {}\n", state::CheckQueue::Size(),
			state::ReceivedIndex::Get(), deliver::Inbox::Size());
		if (core::Settings::DebugMode()) {
			text += "Debug mode: on\n";
		}
		if (!error.empty()) {
			text += "Last error: " + error + "\n";
		}
		return text;
	}

	void Notify(std::string a_text)
	{
		REX::INFO("Notice: {}", a_text);
		if (auto* tasks = F4SE::GetTaskInterface()) {
			tasks->AddTask([text = std::move(a_text)] {  // capture by move: the lambda owns its copy
				RE::SendHUDMessage::ShowHUDMessage(text.c_str(), "", false, false);
			});
		}
	}
}
