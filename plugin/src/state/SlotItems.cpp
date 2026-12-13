#include "state/SlotItems.h"

#include "state/CoSave.h"

#include <map>
#include <mutex>

namespace state::SlotItems
{
	namespace
	{
		constexpr auto          kRecord = SaveFormat::kScouts.type;
		constexpr std::uint32_t kVersion = SaveFormat::kScouts.version;  // u32 count, then per slot: key, item, player (u16-length strings), u32 flags

		std::mutex                                    g_lock;
		std::map<std::string, Entry, std::less<>> g_entries;  // key -> entry
	}

	void Set(std::vector<Entry> a_entries)
	{
		std::scoped_lock lock(g_lock);
		g_entries.clear();
		for (auto& e : a_entries) {
			auto key = e.key;
			g_entries.insert_or_assign(std::move(key), std::move(e));
		}
	}

	std::optional<Entry> Get(std::string_view a_key)
	{
		std::scoped_lock lock(g_lock);
		const auto it = g_entries.find(a_key);
		return it != g_entries.end() ? std::optional<Entry>(it->second) : std::nullopt;
	}

	std::size_t Size()
	{
		std::scoped_lock lock(g_lock);
		return g_entries.size();
	}

	void Revert()
	{
		std::scoped_lock lock(g_lock);
		g_entries.clear();
	}

	void Save(const F4SE::SerializationInterface* a_intfc)
	{
		std::scoped_lock lock(g_lock);
		if (g_entries.empty()) {
			return;
		}
		if (!a_intfc->OpenRecord(kRecord, kVersion)) {
			REX::ERROR("Co-save: failed to open SCOU record");
			return;
		}
		a_intfc->WriteRecordData(static_cast<std::uint32_t>(g_entries.size()));
		for (const auto& [key, e] : g_entries) {
			CoSave::WriteString(a_intfc, e.key);
			CoSave::WriteString(a_intfc, e.item);
			CoSave::WriteString(a_intfc, e.player);
			a_intfc->WriteRecordData(e.flags);
		}
	}

	bool Load(const CoSave::Reader* a_intfc, std::uint32_t a_type, std::uint32_t a_version, std::uint32_t a_length)
	{
		if (a_type != kRecord) {
			return false;
		}
		std::uint32_t count = 0;
		if (a_version != kVersion || a_intfc->ReadRecordDataEx(a_length, count) != sizeof(count)) {
			REX::ERROR("Co-save: SCOU v{} unreadable; perk slots show their default names until the next connect", a_version);
			return true;
		}
		std::vector<Entry> entries;
		for (std::uint32_t i = 0; i < count; ++i) {
			Entry e;
			if (!CoSave::ReadString(a_intfc, a_length, e.key) || !CoSave::ReadString(a_intfc, a_length, e.item) ||
				!CoSave::ReadString(a_intfc, a_length, e.player) || a_intfc->ReadRecordDataEx(a_length, e.flags) != sizeof(e.flags)) {
				REX::ERROR("Co-save: SCOU truncated after {} of {} slots", i, count);
				break;
			}
			entries.push_back(std::move(e));
		}
		REX::INFO("Co-save: {} perk slot item(s) known", entries.size());
		Set(std::move(entries));
		return true;
	}
}
