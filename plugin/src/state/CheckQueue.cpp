#include "state/CheckQueue.h"

#include <mutex>
#include <set>
#include <vector>

namespace state::CheckQueue
{
	namespace
	{
		// Four-character codes, as F4SE expects: 'FOAP' for the plugin, 'CHKS' for this record.
		constexpr std::uint32_t FourCC(const char (&a_s)[5])
		{
			return (std::uint32_t(a_s[0]) << 24) | (std::uint32_t(a_s[1]) << 16) | (std::uint32_t(a_s[2]) << 8) | std::uint32_t(a_s[3]);
		}

		constexpr auto kUniqueID = FourCC("FOAP");
		constexpr auto kRecordChecks = FourCC("CHKS");
		constexpr std::uint32_t kRecordChecksVersion = 1;

		// Detectors run on the game thread, co-save callbacks may not: guard everything.
		std::mutex                       g_lock;
		std::set<std::string, std::less<>> g_keys;  // std::less<> allows lookup by string_view without a copy
		std::vector<Sink>                g_sinks;

		void OnRevert(const F4SE::SerializationInterface*)
		{
			std::scoped_lock lock(g_lock);
			g_keys.clear();
		}

		void OnSave(const F4SE::SerializationInterface* a_intfc)
		{
			std::scoped_lock lock(g_lock);
			// Layout v1: u32 count, then per key: u16 length + bytes (no terminator).
			if (!a_intfc->OpenRecord(kRecordChecks, kRecordChecksVersion)) {
				REX::ERROR("Co-save: failed to open CHKS record");
				return;
			}
			const auto count = static_cast<std::uint32_t>(g_keys.size());
			a_intfc->WriteRecordData(count);
			for (const auto& key : g_keys) {
				const auto len = static_cast<std::uint16_t>(key.size());
				a_intfc->WriteRecordData(len);
				a_intfc->WriteRecordData(key.data(), len);
			}
			REX::INFO("Co-save: saved {} checks", count);
		}

		bool ReadChecks(const F4SE::SerializationInterface* a_intfc, std::uint32_t a_length)
		{
			std::uint32_t count = 0;
			if (a_intfc->ReadRecordDataEx(a_length, count) != sizeof(count)) {
				return false;
			}
			for (std::uint32_t i = 0; i < count; ++i) {
				std::uint16_t len = 0;
				if (a_intfc->ReadRecordDataEx(a_length, len) != sizeof(len) || len > a_length) {
					return false;
				}
				std::string key(len, '\0');
				if (a_intfc->ReadRecordData(key.data(), len) != len) {
					return false;
				}
				a_length -= len;
				g_keys.insert(std::move(key));
			}
			return true;
		}

		void OnLoad(const F4SE::SerializationInterface* a_intfc)
		{
			std::scoped_lock lock(g_lock);
			g_keys.clear();

			std::uint32_t type = 0, version = 0, length = 0;
			while (a_intfc->GetNextRecordInfo(type, version, length)) {
				if (type == kRecordChecks && version == kRecordChecksVersion) {
					if (!ReadChecks(a_intfc, length)) {
						REX::ERROR("Co-save: CHKS record is damaged; kept {} checks read before the error", g_keys.size());
					}
				} else {
					// Unread data is skipped by F4SE when the next record is requested.
					REX::WARN("Co-save: skipping unknown record {:08X} v{}", type, version);
				}
			}
			REX::INFO("Co-save: loaded {} checks", g_keys.size());
		}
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

	void Clear()
	{
		std::scoped_lock lock(g_lock);
		g_keys.clear();
	}

	bool RegisterSerialization()
	{
		const auto* intfc = F4SE::GetSerializationInterface();
		if (!intfc) {
			REX::CRITICAL("Co-save: serialization interface unavailable");
			return false;
		}
		intfc->SetUniqueID(kUniqueID);
		intfc->SetRevertCallback(OnRevert);
		intfc->SetSaveCallback(OnSave);
		intfc->SetLoadCallback(OnLoad);
		return true;
	}
}
