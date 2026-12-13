#include "state/CheckQueue.h"

#include "state/CoSave.h"

#include <mutex>
#include <set>

namespace state::CheckQueue
{
	namespace
	{
		constexpr auto          kRecord = SaveFormat::kChecks.type;
		constexpr std::uint32_t kVersion = SaveFormat::kChecks.version;  // u32 count, then per key a u16-length string

		// Detectors run on the game thread, co-save and network on others: guard everything.
		std::mutex                         g_lock;
		std::set<std::string, std::less<>> g_keys;  // std::less<> allows lookup by string_view without a copy
		std::vector<Sink>                  g_sinks;
	}

	void AddSink(Sink a_sink)
	{
		std::scoped_lock lock(g_lock);
		g_sinks.push_back(std::move(a_sink));
	}

	bool Add(std::string_view a_key)
	{
		std::vector<Sink> sinks;
		{
			std::scoped_lock lock(g_lock);
			if (g_keys.contains(a_key)) {
				return false;
			}
			g_keys.emplace(a_key);
			sinks = g_sinks;
		}
		// Sinks run outside the lock so they may call back into the queue.
		for (const auto& sink : sinks) {
			sink(a_key);
		}
		return true;
	}

	bool Contains(std::string_view a_key)
	{
		std::scoped_lock lock(g_lock);
		return g_keys.contains(a_key);
	}

	std::size_t Size()
	{
		std::scoped_lock lock(g_lock);
		return g_keys.size();
	}

	std::vector<std::string> Snapshot()
	{
		std::scoped_lock lock(g_lock);
		return { g_keys.begin(), g_keys.end() };
	}

	void Clear()
	{
		std::scoped_lock lock(g_lock);
		g_keys.clear();
	}

	void Revert()
	{
		Clear();
	}

	void Save(const F4SE::SerializationInterface* a_intfc)
	{
		std::scoped_lock lock(g_lock);
		if (!a_intfc->OpenRecord(kRecord, kVersion)) {
			REX::ERROR("Co-save: failed to open CHKS record");
			return;
		}
		const auto count = static_cast<std::uint32_t>(g_keys.size());
		a_intfc->WriteRecordData(count);
		for (const auto& key : g_keys) {
			CoSave::WriteString(a_intfc, key);
		}
		REX::INFO("Co-save: saved {} checks", count);
	}

	bool Load(const CoSave::Reader* a_intfc, std::uint32_t a_type, std::uint32_t a_version, std::uint32_t a_length)
	{
		if (a_type != kRecord) {
			return false;
		}
		std::scoped_lock lock(g_lock);
		g_keys.clear();
		std::uint32_t count = 0;
		bool          ok = a_version == kVersion && a_intfc->ReadRecordDataEx(a_length, count) == sizeof(count);
		for (std::uint32_t i = 0; ok && i < count; ++i) {
			std::string key;
			ok = CoSave::ReadString(a_intfc, a_length, key);
			if (ok) {
				g_keys.insert(std::move(key));
			}
		}
		if (!ok) {
			REX::ERROR("Co-save: CHKS v{} unreadable; kept {} checks read before the error", a_version, g_keys.size());
		}
		REX::INFO("Co-save: loaded {} checks", g_keys.size());
		return true;
	}
}
