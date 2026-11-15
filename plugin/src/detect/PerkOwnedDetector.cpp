#include "detect/PerkOwnedDetector.h"

#include "state/CheckQueue.h"

#include <condition_variable>
#include <mutex>

namespace detect
{
	namespace
	{
		constexpr auto kPollInterval = std::chrono::seconds(5);
	}

	PerkOwnedDetector::PerkOwnedDetector(Emit a_emit) :
		Detector(std::move(a_emit))
	{}

	PerkOwnedDetector::~PerkOwnedDetector()
	{
		Stop();
	}

	bool PerkOwnedDetector::AddRow(const generated::CheckRow& a_row)
	{
		auto* dataHandler = RE::TESDataHandler::GetSingleton();
		auto* perk = dataHandler ? dataHandler->LookupForm<RE::BGSPerk>(a_row.localId, a_row.plugin) : nullptr;
		if (!perk) {
			REX::WARN("Check {}: perk {}:0x{:06X} ({}) not found, skipped", a_row.key, a_row.plugin, a_row.localId, a_row.edid);
			return false;
		}
		m_entries.push_back({ perk, a_row.key, a_row.edid });
		return true;
	}

	void PerkOwnedDetector::Start()
	{
		if (m_thread.joinable() || m_entries.empty()) {
			return;
		}
		REX::INFO("PerkOwned: watching {} perks, polling every {} s", m_entries.size(), kPollInterval.count());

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

	void PerkOwnedDetector::Stop()
	{
		if (m_thread.joinable()) {
			m_thread.request_stop();
			m_thread.join();
		}
	}

	void PerkOwnedDetector::Poll()
	{
		auto* player = RE::PlayerCharacter::GetSingleton();
		if (!m_inGame || !player) {
			return;  // a load started after this task was posted
		}
		for (const auto& e : m_entries) {
			if (state::CheckQueue::Contains(e.key)) {
				continue;
			}
			const auto rank = player->GetPerkRank(e.perk);
			if (rank > 0) {
				REX::INFO("PerkOwned: {} [0x{:08X}] rank {} ({})", e.edid, e.perk->GetFormID(), rank, e.key);
				emit(e.key);
			}
		}
	}
}
