#include "state/ReceivedIndex.h"

#include "state/CoSave.h"

#include <atomic>

namespace state::ReceivedIndex
{
	namespace
	{
		constexpr auto          kRecord = SaveFormat::kItems.type;
		constexpr std::uint32_t kVersion = SaveFormat::kItems.version;  // u32 next index

		// Written on the game thread, read by the co-save callbacks: atomic makes that safe without a mutex.
		std::atomic<std::uint32_t> g_next{ 0 };
	}

	std::uint32_t Get()
	{
		return g_next;
	}

	void Set(std::uint32_t a_next)
	{
		g_next = a_next;
	}

	void Revert()
	{
		g_next = 0;
	}

	void Save(const F4SE::SerializationInterface* a_intfc)
	{
		const std::uint32_t next = g_next;
		if (a_intfc->OpenRecord(kRecord, kVersion) && a_intfc->WriteRecordData(next)) {
			REX::INFO("Co-save: saved {} received items", next);
		}
	}

	bool Load(const CoSave::Reader* a_intfc, std::uint32_t a_type, std::uint32_t a_version, std::uint32_t a_length)
	{
		if (a_type != kRecord) {
			return false;
		}
		std::uint32_t next = 0;
		if (a_version == kVersion && a_intfc->ReadRecordDataEx(a_length, next) == sizeof(next)) {
			g_next = next;
			REX::INFO("Co-save: loaded {} received items", next);
		} else {
			REX::ERROR("Co-save: ITEM v{} unreadable; items will be delivered again from the start", a_version);
		}
		return true;
	}
}
