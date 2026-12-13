#include "state/SlotBinding.h"

#include "state/CoSave.h"

#include <mutex>

namespace state::SlotBinding
{
	namespace
	{
		constexpr auto          kRecord = SaveFormat::kSlot.type;
		constexpr std::uint32_t kVersion = SaveFormat::kSlot.version;  // seed string, slot string

		std::mutex             g_lock;
		std::optional<Binding> g_binding;
	}

	std::optional<Binding> Get()
	{
		std::scoped_lock lock(g_lock);
		return g_binding;
	}

	void Set(Binding a_binding)
	{
		std::scoped_lock lock(g_lock);
		g_binding = std::move(a_binding);
	}

	void Revert()
	{
		std::scoped_lock lock(g_lock);
		g_binding.reset();
	}

	void Save(const F4SE::SerializationInterface* a_intfc)
	{
		std::scoped_lock lock(g_lock);
		if (!g_binding) {
			return;  // unbound save: write nothing
		}
		if (a_intfc->OpenRecord(kRecord, kVersion)) {
			CoSave::WriteString(a_intfc, g_binding->seed);
			CoSave::WriteString(a_intfc, g_binding->slot);
		}
	}

	bool Load(const CoSave::Reader* a_intfc, std::uint32_t a_type, std::uint32_t a_version, std::uint32_t a_length)
	{
		if (a_type != kRecord) {
			return false;
		}
		Binding b;
		if (a_version == kVersion && CoSave::ReadString(a_intfc, a_length, b.seed) && CoSave::ReadString(a_intfc, a_length, b.slot)) {
			REX::INFO("Co-save: save is bound to seed {} slot {}", b.seed, b.slot);
			Set(std::move(b));
		} else {
			REX::ERROR("Co-save: SLOT v{} unreadable; treating save as unbound", a_version);
		}
		return true;
	}
}
