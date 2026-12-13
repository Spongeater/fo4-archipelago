#include "state/StripSet.h"

#include "state/CoSave.h"

#include <mutex>
#include <set>

namespace state::StripSet
{
	namespace
	{
		constexpr auto          kRecord = SaveFormat::kStrip.type;
		constexpr std::uint32_t kVersion = SaveFormat::kStrip.version;  // u32 count, then per key a u16-length string

		std::mutex                         g_lock;  // game thread reads, network thread writes
		std::set<std::string, std::less<>> g_keys;
		bool                               g_known = false;
	}

	void Set(std::vector<std::string> a_keys)
	{
		std::scoped_lock lock(g_lock);
		g_keys = { std::make_move_iterator(a_keys.begin()), std::make_move_iterator(a_keys.end()) };
		g_known = true;
	}

	bool Contains(std::string_view a_key)
	{
		std::scoped_lock lock(g_lock);
		return g_keys.contains(a_key);
	}

	bool Known()
	{
		std::scoped_lock lock(g_lock);
		return g_known;
	}

	void Revert()
	{
		std::scoped_lock lock(g_lock);
		g_keys.clear();
		g_known = false;
	}

	void Save(const F4SE::SerializationInterface* a_intfc)
	{
		std::scoped_lock lock(g_lock);
		if (!g_known) {
			return;  // never connected: write nothing
		}
		if (!a_intfc->OpenRecord(kRecord, kVersion)) {
			REX::ERROR("Co-save: failed to open STRP record");
			return;
		}
		a_intfc->WriteRecordData(static_cast<std::uint32_t>(g_keys.size()));
		for (const auto& key : g_keys) {
			CoSave::WriteString(a_intfc, key);
		}
	}

	bool Load(const CoSave::Reader* a_intfc, std::uint32_t a_type, std::uint32_t a_version, std::uint32_t a_length)
	{
		if (a_type != kRecord) {
			return false;
		}
		std::uint32_t count = 0;
		if (a_version != kVersion || a_intfc->ReadRecordDataEx(a_length, count) != sizeof(count)) {
			REX::ERROR("Co-save: STRP v{} unreadable; collectible bonuses are kept until the next connect", a_version);
			return true;
		}
		std::vector<std::string> keys;
		for (std::uint32_t i = 0; i < count; ++i) {
			std::string key;
			if (!CoSave::ReadString(a_intfc, a_length, key)) {
				REX::ERROR("Co-save: STRP truncated after {} of {} keys", i, count);
				break;
			}
			keys.push_back(std::move(key));
		}
		REX::INFO("Co-save: {} collectible(s) are items in this seed", keys.size());
		Set(std::move(keys));
		return true;
	}
}
