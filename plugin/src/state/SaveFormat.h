#pragma once

// Co-save format: which records exist, at which version, and whether this DLL can read a given save.
// Pure logic, no game types, so tests/cpp can build it on its own (CoSave.cpp does the F4SE side).
//
// Versioning rules (8c):
// - kFormat is the version of the save as a whole. Bump it only when old DLLs would misread a save even
//   though every record version is one they know (for example a record changes meaning without changing
//   layout). Every save starts with a HEAD record holding it; saves from before 8c have no HEAD = format 1.
// - Each record has its own version. Changing a record's layout = bump its version here, write the new
//   layout in Save, and keep reading every older version in Load (that is the migration). Never reuse a type.
// - A save is refused if its format, a record version, or a record type is newer than this DLL knows.
//   A refused save is written back unchanged and nothing is sent or delivered for it.

#include <algorithm>
#include <cstdint>
#include <cstring>
#include <optional>
#include <span>
#include <string>
#include <string_view>
#include <vector>

namespace state::SaveFormat
{
	constexpr std::uint32_t FourCC(const char (&a_s)[5])
	{
		return (std::uint32_t(a_s[0]) << 24) | (std::uint32_t(a_s[1]) << 16) | (std::uint32_t(a_s[2]) << 8) | std::uint32_t(a_s[3]);
	}

	std::string FourCCName(std::uint32_t a_type);  // "ITEM", or hex if not printable

	inline constexpr std::uint32_t kFormat = 1;

	struct Record
	{
		std::uint32_t    type;
		std::uint32_t    version;  // the version this DLL writes; it reads every version from 1 up to this
		std::string_view what;     // for logs
	};

	// HEAD layout (every version must start with the u32 format): v1 = u32 format, u16-length DLL version string.
	inline constexpr Record kHead{ FourCC("HEAD"), 1, "save format" };
	inline constexpr Record kChecks{ FourCC("CHKS"), 1, "checks found" };          // u32 count, keys
	inline constexpr Record kSlot{ FourCC("SLOT"), 1, "seed and slot" };            // seed, slot
	inline constexpr Record kItems{ FourCC("ITEM"), 1, "received-item index" };     // u32 next index
	inline constexpr Record kCounters{ FourCC("CNTR"), 1, "counters" };             // u32 count, key + u32 value
	inline constexpr Record kStrip{ FourCC("STRP"), 1, "collectibles to strip" };   // u32 count, keys
	inline constexpr Record kCopies{ FourCC("COPY"), 1, "delivered copies" };       // u32 count, key + u16 unique ID
	inline constexpr Record kScouts{ FourCC("SCOU"), 1, "perk-chart slot items" };  // u32 count, key, item, player, u32 flags
	inline constexpr Record kUnlocks{ FourCC("UNLK"), 2, "unlocks" };              // v1 keys + options; v2 adds counters

	inline constexpr Record kRecords[]{ kHead, kChecks, kSlot, kItems, kCounters, kStrip, kCopies, kScouts, kUnlocks };

	// One record as found in a save.
	struct Seen
	{
		std::uint32_t type;
		std::uint32_t version;
	};

	// Why this DLL cannot use a save, one line each; empty = it can. a_format: from HEAD, nullopt if absent.
	std::vector<std::string> Refusals(std::optional<std::uint32_t> a_format, std::span<const Seen> a_records);

	// Reads one record's bytes. Same calls as F4SE's SerializationInterface, so the record owners read a
	// buffered record exactly as they read the live interface: ReadRecordDataEx counts a_length down.
	class Reader
	{
	public:
		explicit Reader(std::span<const std::byte> a_data) :
			_data(a_data)
		{}

		std::uint32_t ReadRecordData(void* a_buf, std::uint32_t a_size) const
		{
			const auto n = static_cast<std::uint32_t>(std::min<std::size_t>(a_size, _data.size() - _pos));
			std::memcpy(a_buf, _data.data() + _pos, n);
			_pos += n;
			return n;
		}

		template <class T>
		std::uint32_t ReadRecordDataEx(std::uint32_t& a_length, T& a_value) const
		{
			const auto n = ReadRecordData(std::addressof(a_value), sizeof(T));
			a_length -= std::min(a_length, n);
			return n;
		}

	private:
		std::span<const std::byte> _data;
		mutable std::size_t        _pos = 0;  // mutable: reading moves the position, like the F4SE interface
	};

	// u16 length + bytes, counting a_length down.
	bool ReadString(const Reader* a_reader, std::uint32_t& a_length, std::string& a_out);
}
