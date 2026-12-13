#include "state/DeliveredCopies.h"

#include "state/CoSave.h"

#include <mutex>
#include <set>

namespace state::DeliveredCopies
{
	namespace
	{
		constexpr auto          kRecord = SaveFormat::kCopies.type;
		constexpr std::uint32_t kVersion = SaveFormat::kCopies.version;  // u32 count, then per copy a u16-length key string and a u16 unique ID

		std::mutex                                          g_lock;
		std::set<std::pair<std::string, std::uint16_t>, std::less<>> g_copies;
	}

	void Add(std::string_view a_key, std::uint16_t a_uniqueID)
	{
		std::scoped_lock lock(g_lock);
		g_copies.emplace(std::string(a_key), a_uniqueID);
	}

	bool Contains(std::string_view a_key, std::uint16_t a_uniqueID)
	{
		std::scoped_lock lock(g_lock);
		return g_copies.contains(std::pair<std::string, std::uint16_t>(std::string(a_key), a_uniqueID));
	}

	bool Any(std::string_view a_key)
	{
		std::scoped_lock lock(g_lock);
		const auto it = g_copies.lower_bound(std::pair<std::string, std::uint16_t>(std::string(a_key), 0));
		return it != g_copies.end() && it->first == a_key;
	}

	void Revert()
	{
		std::scoped_lock lock(g_lock);
		g_copies.clear();
	}

	void Save(const F4SE::SerializationInterface* a_intfc)
	{
		std::scoped_lock lock(g_lock);
		if (g_copies.empty()) {
			return;
		}
		if (!a_intfc->OpenRecord(kRecord, kVersion)) {
			REX::ERROR("Co-save: failed to open COPY record");
			return;
		}
		a_intfc->WriteRecordData(static_cast<std::uint32_t>(g_copies.size()));
		for (const auto& [key, id] : g_copies) {
			CoSave::WriteString(a_intfc, key);
			a_intfc->WriteRecordData(id);
		}
	}

	bool Load(const CoSave::Reader* a_intfc, std::uint32_t a_type, std::uint32_t a_version, std::uint32_t a_length)
	{
		if (a_type != kRecord) {
			return false;
		}
		std::uint32_t count = 0;
		if (a_version != kVersion || a_intfc->ReadRecordDataEx(a_length, count) != sizeof(count)) {
			REX::ERROR("Co-save: COPY v{} unreadable; delivered copies may send their check when picked up", a_version);
			return true;
		}
		std::scoped_lock lock(g_lock);
		for (std::uint32_t i = 0; i < count; ++i) {
			std::string   key;
			std::uint16_t id = 0;
			if (!CoSave::ReadString(a_intfc, a_length, key) || a_intfc->ReadRecordDataEx(a_length, id) != sizeof(id)) {
				REX::ERROR("Co-save: COPY truncated after {} of {} copies", i, count);
				break;
			}
			g_copies.emplace(std::move(key), id);
		}
		REX::INFO("Co-save: {} delivered collectible copies", g_copies.size());
		return true;
	}
}
