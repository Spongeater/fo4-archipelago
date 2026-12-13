#include "state/Counters.h"

#include "state/CoSave.h"

#include <map>
#include <mutex>

namespace state::Counters
{
	namespace
	{
		constexpr auto          kRecord = SaveFormat::kCounters.type;
		constexpr std::uint32_t kVersion = SaveFormat::kCounters.version;  // u32 count, then per counter: string key, u32 value

		std::mutex g_lock;
		// std::less<> lets find() take a string_view without building a std::string first.
		std::map<std::string, std::uint32_t, std::less<>> g_counters;
	}

	std::uint32_t Get(std::string_view a_key)
	{
		std::scoped_lock lock(g_lock);
		const auto       it = g_counters.find(a_key);
		return it != g_counters.end() ? it->second : 0;
	}

	std::uint32_t Add(std::string_view a_key, std::uint32_t a_amount)
	{
		std::scoped_lock lock(g_lock);
		auto             it = g_counters.find(a_key);
		if (it == g_counters.end()) {
			it = g_counters.emplace(std::string(a_key), 0).first;
		}
		it->second += a_amount;
		return it->second;
	}

	void Revert()
	{
		std::scoped_lock lock(g_lock);
		g_counters.clear();
	}

	void Save(const F4SE::SerializationInterface* a_intfc)
	{
		std::scoped_lock lock(g_lock);
		if (!a_intfc->OpenRecord(kRecord, kVersion)) {
			return;
		}
		a_intfc->WriteRecordData(static_cast<std::uint32_t>(g_counters.size()));
		for (const auto& [key, value] : g_counters) {
			CoSave::WriteString(a_intfc, key);
			a_intfc->WriteRecordData(value);
		}
		REX::INFO("Co-save: saved {} counters", g_counters.size());
	}

	bool Load(const CoSave::Reader* a_intfc, std::uint32_t a_type, std::uint32_t a_version, std::uint32_t a_length)
	{
		if (a_type != kRecord) {
			return false;
		}
		std::uint32_t count = 0;
		if (a_version != kVersion || a_intfc->ReadRecordDataEx(a_length, count) != sizeof(count)) {
			REX::ERROR("Co-save: CNTR v{} unreadable; counters start from zero", a_version);
			return true;
		}
		std::scoped_lock lock(g_lock);
		g_counters.clear();
		for (std::uint32_t i = 0; i < count; ++i) {
			std::string   key;
			std::uint32_t value = 0;
			if (!CoSave::ReadString(a_intfc, a_length, key) || a_intfc->ReadRecordDataEx(a_length, value) != sizeof(value)) {
				REX::ERROR("Co-save: CNTR truncated after {} of {} counters", i, count);
				break;
			}
			g_counters[key] = value;
		}
		for (const auto& [key, value] : g_counters) {
			REX::INFO("Co-save: counter {} = {}", key, value);
		}
		return true;
	}
}
