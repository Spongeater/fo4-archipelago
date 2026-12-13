// Co-save versioning (plugin/src/state/SaveFormat.cpp): which saves this DLL refuses, and the Reader.

#include "check.h"
#include "state/SaveFormat.h"

#include <array>
#include <set>

namespace
{
	using namespace state::SaveFormat;

	std::vector<Seen> Current()
	{
		std::vector<Seen> out;
		for (const auto& r : kRecords) {
			out.push_back({ r.type, r.version });
		}
		return out;
	}

	void RecordTable()
	{
		std::set<std::uint32_t> types;
		for (const auto& r : kRecords) {
			CHECK(r.version >= 1);
			CHECK(types.insert(r.type).second);  // no type twice
		}
		CHECK(FourCCName(kUnlocks.type) == "UNLK");
		CHECK(FourCCName(0x01020304) == "01020304");
	}

	void Accepts()
	{
		CHECK(Refusals(kFormat, Current()).empty());
		CHECK(Refusals(std::nullopt, {}).empty());  // no records at all: a save without the mod's data
		// A save from before HEAD existed, with UNLK still at v1: read, and UNLK migrates.
		const std::vector<Seen> old{ { kChecks.type, 1 }, { kSlot.type, 1 }, { kUnlocks.type, 1 } };
		CHECK(Refusals(std::nullopt, old).empty());
	}

	void RefusesNewer()
	{
		CHECK(Refusals(kFormat + 1, Current()).size() == 1);
		auto records = Current();
		records.push_back({ FourCC("ZZZZ"), 1 });  // a record a newer DLL added
		CHECK(Refusals(kFormat, records).size() == 1);
		const std::vector<Seen> newer{ { kUnlocks.type, kUnlocks.version + 1 } };
		const auto              why = Refusals(kFormat, newer);
		CHECK(why.size() == 1 && why[0].find("UNLK") != std::string::npos);
		CHECK(Refusals(kFormat, std::vector<Seen>{ { kItems.type, 0 } }).size() == 1);  // v0 never existed
	}

	void ReaderReads()
	{
		// u32 7, then the string "hi" (u16 length 2)
		const std::array<std::byte, 8> bytes{ std::byte{ 7 }, std::byte{ 0 }, std::byte{ 0 }, std::byte{ 0 }, std::byte{ 2 }, std::byte{ 0 },
			std::byte{ 'h' }, std::byte{ 'i' } };
		const Reader  reader{ bytes };
		std::uint32_t left = bytes.size(), n = 0;
		CHECK(reader.ReadRecordDataEx(left, n) == 4 && n == 7 && left == 4);
		std::string text;
		CHECK(ReadString(&reader, left, text) && text == "hi" && left == 0);
		CHECK(reader.ReadRecordDataEx(left, n) == 0);  // past the end: nothing read
		CHECK(!ReadString(&reader, left, text));

		const std::array<std::byte, 3> cut{ std::byte{ 5 }, std::byte{ 0 }, std::byte{ 'a' } };  // says 5 bytes, has 1
		const Reader                   short_reader{ cut };
		std::uint32_t                  cutLeft = cut.size();
		CHECK(!ReadString(&short_reader, cutLeft, text));
	}
}

void RunSaveFormatTests()
{
	RecordTable();
	Accepts();
	RefusesNewer();
	ReaderReads();
}
