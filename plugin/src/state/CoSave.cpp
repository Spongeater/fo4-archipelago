#include "state/CoSave.h"

#include "state/CheckQueue.h"
#include "state/DeliveredCopies.h"
#include "state/SlotItems.h"
#include "state/Unlocks.h"
#include "state/Counters.h"
#include "state/ReceivedIndex.h"
#include "state/SlotBinding.h"
#include "state/StripSet.h"

namespace state::CoSave
{
	namespace
	{
		constexpr auto kUniqueID = FourCC("FOAP");

		std::function<void()> g_revertHandler;  // set once at startup, before any game is loaded

		void OnRevert(const F4SE::SerializationInterface*)
		{
			REX::INFO("Co-save: revert (game state cleared)");
			CheckQueue::Revert();
			SlotBinding::Revert();
			ReceivedIndex::Revert();
			Counters::Revert();
			StripSet::Revert();
			DeliveredCopies::Revert();
			SlotItems::Revert();
			Unlocks::Revert();
			if (g_revertHandler) {
				g_revertHandler();
			}
		}

		void OnSave(const F4SE::SerializationInterface* a_intfc)
		{
			CheckQueue::Save(a_intfc);
			SlotBinding::Save(a_intfc);
			ReceivedIndex::Save(a_intfc);
			Counters::Save(a_intfc);
			StripSet::Save(a_intfc);
			DeliveredCopies::Save(a_intfc);
			SlotItems::Save(a_intfc);
			Unlocks::Save(a_intfc);
		}

		void OnLoad(const F4SE::SerializationInterface* a_intfc)
		{
			// Start clean: a save without our records (older build, or no mod) means no state.
			CheckQueue::Revert();
			SlotBinding::Revert();
			ReceivedIndex::Revert();
			Counters::Revert();
			StripSet::Revert();
			DeliveredCopies::Revert();
			SlotItems::Revert();
			Unlocks::Revert();

			std::uint32_t type = 0, version = 0, length = 0;
			while (a_intfc->GetNextRecordInfo(type, version, length)) {
				bool known = CheckQueue::Load(a_intfc, type, version, length) ||
				             SlotBinding::Load(a_intfc, type, version, length) ||
			             ReceivedIndex::Load(a_intfc, type, version, length) ||
			             Counters::Load(a_intfc, type, version, length) ||
			             StripSet::Load(a_intfc, type, version, length) ||
			             DeliveredCopies::Load(a_intfc, type, version, length) ||
			             SlotItems::Load(a_intfc, type, version, length) ||
			             Unlocks::Load(a_intfc, type, version, length);
				if (!known) {
					// Unread data is skipped by F4SE when the next record is requested.
					REX::WARN("Co-save: skipping unknown record {:08X} v{}", type, version);
				}
			}
		}
	}

	bool Register()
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

	void SetRevertHandler(std::function<void()> a_handler)
	{
		g_revertHandler = std::move(a_handler);
	}

	bool WriteString(const F4SE::SerializationInterface* a_intfc, std::string_view a_str)
	{
		const auto len = static_cast<std::uint16_t>(std::min<std::size_t>(a_str.size(), 0xFFFF));
		return a_intfc->WriteRecordData(len) && (len == 0 || a_intfc->WriteRecordData(a_str.data(), len));
	}

	bool ReadString(const F4SE::SerializationInterface* a_intfc, std::uint32_t& a_length, std::string& a_out)
	{
		std::uint16_t len = 0;
		if (a_intfc->ReadRecordDataEx(a_length, len) != sizeof(len) || len > a_length) {
			return false;
		}
		a_out.assign(len, '\0');
		if (len > 0 && a_intfc->ReadRecordData(a_out.data(), len) != len) {
			return false;
		}
		a_length -= len;
		return true;
	}
}
