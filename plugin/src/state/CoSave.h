#pragma once

#include <functional>

// F4SE co-save: one registration, records routed to the module that owns them.
// Records: CHKS (CheckQueue), SLOT (SlotBinding), ITEM (ReceivedIndex), CNTR (Counters). Unique ID 'FOAP'.
namespace state::CoSave
{
	constexpr std::uint32_t FourCC(const char (&a_s)[5])
	{
		return (std::uint32_t(a_s[0]) << 24) | (std::uint32_t(a_s[1]) << 16) | (std::uint32_t(a_s[2]) << 8) | std::uint32_t(a_s[3]);
	}

	// Call from F4SEPlugin_Load.
	bool Register();

	// Called after our records are cleared. F4SE clears them before a load and when the player quits
	// to the main menu; the second sends no F4SE message, so this is the only sign of it.
	void SetRevertHandler(std::function<void()> a_handler);

	// Helpers for length-prefixed strings (u16 length + bytes), shared by the record owners.
	bool WriteString(const F4SE::SerializationInterface* a_intfc, std::string_view a_str);
	bool ReadString(const F4SE::SerializationInterface* a_intfc, std::uint32_t& a_length, std::string& a_out);
}
