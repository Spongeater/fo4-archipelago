#include "detect/LocationClearedDetector.h"

#include "state/CheckQueue.h"

#include <condition_variable>
#include <mutex>

namespace detect
{
	namespace
	{
		constexpr auto kPollInterval = std::chrono::seconds(5);
	}

	LocationClearedDetector::LocationClearedDetector(Emit a_emit) :
		Detector(std::move(a_emit))
	{}

	LocationClearedDetector::~LocationClearedDetector()
	{
		Stop();
	}

	bool LocationClearedDetector::AddRow(const generated::CheckRow& a_row)
	{
		auto* dataHandler = RE::TESDataHandler::GetSingleton();
		auto* location = dataHandler ? dataHandler->LookupForm<RE::BGSLocation>(a_row.localId, a_row.plugin) : nullptr;
		if (!location) {
			REX::WARN("Check {}: location {}:0x{:06X} ({}) not found, skipped", a_row.key, a_row.plugin, a_row.localId, a_row.edid);
			return false;
		}
		m_entries.push_back({ location, a_row.key, a_row.edid });
		return true;
	}

	void LocationClearedDetector::Start()
	{
		if (m_thread.joinable() || m_entries.empty()) {
			return;
		}
		REX::INFO("LocationCleared: watching {} locations, polling every {} s", m_entries.size(), kPollInterval.count());

		// Timer thread. It never touches game data: it only posts Poll() to the game thread.
		m_thread = std::jthread([this](std::stop_token a_stop) {
			std::mutex                  mutex;
			std::condition_variable_any wake;
			while (!a_stop.stop_requested()) {
				std::unique_lock lock(mutex);
				wake.wait_for(lock, a_stop, kPollInterval, [] { return false; });  // sleep, or wake at once on Stop()
				if (a_stop.stop_requested()) {
					break;
				}
				// exchange(true) returns the old value: skip if the last poll has not run yet.
				if (m_inGame && !m_taskPending.exchange(true)) {
					F4SE::GetTaskInterface()->AddTask([this] {
						Poll();
						m_taskPending = false;
					});
				}
			}
		});
	}

	void LocationClearedDetector::Stop()
	{
		if (m_thread.joinable()) {
			m_thread.request_stop();
			m_thread.join();
		}
	}

	void LocationClearedDetector::Poll()
	{
		if (!m_inGame) {
			return;  // a load started after this task was posted
		}
		for (const auto& e : m_entries) {
			if ((e.location->cleared || e.location->everCleared) && !state::CheckQueue::Contains(e.key)) {
				REX::INFO("LocationCleared: {} [0x{:08X}] cleared={} everCleared={} ({})", e.edid,
					e.location->GetFormID(), e.location->cleared, e.location->everCleared, e.key);
				emit(e.key);
			}
		}
	}
}
