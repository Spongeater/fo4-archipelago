#include "state/Unlocks.h"

#include "state/CoSave.h"

#include <map>
#include <mutex>
#include <set>

namespace state::Unlocks
{
	namespace
	{
		constexpr auto          kRecord = CoSave::FourCC("UNLK");
		constexpr std::uint32_t kVersion = 1;  // u32 key count, keys; u32 option count, name/value pairs (u16-length strings)

		std::mutex                                       g_lock;  // game thread and network thread
		std::set<std::string, std::less<>>               g_keys;
		std::map<std::string, std::string, std::less<>> g_options;
	}

	void Add(std::string_view a_key)
	{
		std::scoped_lock lock(g_lock);
		g_keys.emplace(a_key);
	}

	bool Has(std::string_view a_key)
	{
		std::scoped_lock lock(g_lock);
		return g_keys.contains(a_key);
	}

	void SetOption(std::string_view a_name, std::string_view a_value)
	{
		std::scoped_lock lock(g_lock);
		g_options.insert_or_assign(std::string(a_name), std::string(a_value));
	}

	std::string Option(std::string_view a_name)
	{
		std::scoped_lock lock(g_lock);
		const auto it = g_options.find(a_name);
		return it != g_options.end() ? it->second : std::string{};
	}

	void Revert()
	{
		std::scoped_lock lock(g_lock);
		g_keys.clear();
		g_options.clear();
	}

	void Save(const F4SE::SerializationInterface* a_intfc)
	{
		std::scoped_lock lock(g_lock);
		if (g_keys.empty() && g_options.empty()) {
			return;
		}
		if (!a_intfc->OpenRecord(kRecord, kVersion)) {
			REX::ERROR("Co-save: failed to open UNLK record");
			return;
		}
		a_intfc->WriteRecordData(static_cast<std::uint32_t>(g_keys.size()));
		for (const auto& key : g_keys) {
			CoSave::WriteString(a_intfc, key);
		}
		a_intfc->WriteRecordData(static_cast<std::uint32_t>(g_options.size()));
		for (const auto& [name, value] : g_options) {
			CoSave::WriteString(a_intfc, name);
			CoSave::WriteString(a_intfc, value);
		}
	}

	bool Load(const F4SE::SerializationInterface* a_intfc, std::uint32_t a_type, std::uint32_t a_version, std::uint32_t a_length)
	{
		if (a_type != kRecord) {
			return false;
		}
		std::scoped_lock lock(g_lock);
		std::uint32_t    count = 0;
		if (a_version != kVersion || a_intfc->ReadRecordDataEx(a_length, count) != sizeof(count)) {
			REX::ERROR("Co-save: UNLK v{} unreadable; received unlocks are forgotten", a_version);
			return true;
		}
		for (std::uint32_t i = 0; i < count; ++i) {
			std::string key;
			if (!CoSave::ReadString(a_intfc, a_length, key)) {
				REX::ERROR("Co-save: UNLK truncated");
				return true;
			}
			g_keys.insert(std::move(key));
		}
		if (a_intfc->ReadRecordDataEx(a_length, count) != sizeof(count)) {
			REX::ERROR("Co-save: UNLK has no options");
			return true;
		}
		for (std::uint32_t i = 0; i < count; ++i) {
			std::string name, value;
			if (!CoSave::ReadString(a_intfc, a_length, name) || !CoSave::ReadString(a_intfc, a_length, value)) {
				REX::ERROR("Co-save: UNLK options truncated");
				return true;
			}
			g_options.insert_or_assign(std::move(name), std::move(value));
		}
		REX::INFO("Co-save: {} unlock(s) received, {} slot option(s)", g_keys.size(), g_options.size());
		return true;
	}
}
