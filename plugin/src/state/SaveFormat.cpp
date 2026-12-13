#include "state/SaveFormat.h"

#include <algorithm>
#include <format>

namespace state::SaveFormat
{
	std::string FourCCName(std::uint32_t a_type)
	{
		std::string name;
		for (int shift = 24; shift >= 0; shift -= 8) {
			const auto c = static_cast<char>((a_type >> shift) & 0xFF);
			if (c < 0x20 || c > 0x7E) {
				return std::format("{:08X}", a_type);
			}
			name += c;
		}
		return name;
	}

	std::vector<std::string> Refusals(std::optional<std::uint32_t> a_format, std::span<const Seen> a_records)
	{
		std::vector<std::string> out;
		const auto               format = a_format.value_or(1);  // saves from before HEAD existed
		if (format > kFormat) {
			out.push_back(std::format("save format {} is newer than this DLL's {}", format, kFormat));
		}
		for (const auto& seen : a_records) {
			const auto* known = std::ranges::find(kRecords, seen.type, &Record::type);  // find by the type member
			if (known == std::end(kRecords)) {
				out.push_back(std::format("record {} v{} is unknown to this DLL", FourCCName(seen.type), seen.version));
			} else if (seen.version > known->version || seen.version == 0) {
				out.push_back(std::format("record {} ({}) is v{}; this DLL reads up to v{}", FourCCName(seen.type), known->what,
					seen.version, known->version));
			}
		}
		return out;
	}

	bool ReadString(const Reader* a_reader, std::uint32_t& a_length, std::string& a_out)
	{
		std::uint16_t len = 0;
		if (a_reader->ReadRecordDataEx(a_length, len) != sizeof(len) || len > a_length) {
			return false;
		}
		a_out.assign(len, '\0');
		if (len > 0 && a_reader->ReadRecordData(a_out.data(), len) != len) {
			return false;
		}
		a_length -= len;
		return true;
	}
}
