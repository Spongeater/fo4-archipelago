#pragma once

#include "state/SaveFormat.h"

#include <functional>

// F4SE co-save: one registration, records routed to the module that owns them. Unique ID 'FOAP'.
// The record list, versions and versioning rules are in state/SaveFormat.h.
//
// Load reads every record into memory first, then checks the save (SaveFormat::Refusals). A readable save
// is handed to the owners, each reading its record through a SaveFormat::Reader (older versions are
// migrated by the owner). A save from a newer DLL is "locked": nothing is handed out, and the next save
// writes the original records back byte for byte, so playing it with an old DLL loses nothing.
namespace state::CoSave
{
	using SaveFormat::FourCC;
	using Reader = SaveFormat::Reader;

	// Call from F4SEPlugin_Load.
	bool Register();

	// Called after our records are cleared. F4SE clears them before a load and when the player quits
	// to the main menu; the second sends no F4SE message, so this is the only sign of it.
	void SetRevertHandler(std::function<void()> a_handler);

	// The loaded save came from a newer DLL. Detectors, delivery and the AP connection must leave it alone.
	bool Locked();
	std::string LockReason();  // for the status text; empty when not locked
	void Unlock();             // a new game: nothing is loaded any more

	// Helpers for length-prefixed strings (u16 length + bytes), shared by the record owners.
	bool WriteString(const F4SE::SerializationInterface* a_intfc, std::string_view a_str);
	inline bool ReadString(const Reader* a_reader, std::uint32_t& a_length, std::string& a_out)
	{
		return SaveFormat::ReadString(a_reader, a_length, a_out);
	}
}
