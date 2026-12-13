// Tests for the pure parts of the DLL. No game code: build and run with
//     xmake build FO4APTests && xmake run FO4APTests
// Exit code 0 = all passed.

#include "deathlink/Causes.h"

#include <cstdio>
#include <set>

namespace
{
	int g_failed = 0;

	// CHECK(x): print the line and keep going when x is false (like an assert that does not stop the run).
#define CHECK(x)                                                         \
	do {                                                                 \
		if (!(x)) {                                                      \
			std::printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #x);     \
			++g_failed;                                                  \
		}                                                                \
	} while (false)

	using namespace deathlink;

	void Placeholders()
	{
		const auto names = Causes::Placeholders("{slotname} was killed by {killer}.");
		CHECK(names && *names == std::vector<std::string>({ "slotname", "killer" }));
		CHECK(!Causes::Placeholders("{slotname was"));
		CHECK(Causes::Placeholders("no placeholders")->empty());
	}

	void Fill()
	{
		const Causes::Values v{ { "slotname", "Lucas" }, { "killer", "Deathclaw" }, { "location", "" } };
		CHECK(Causes::Fill("{slotname} was killed by {killer}.", v) == "Lucas was killed by Deathclaw.");
		CHECK(!Causes::Fill("{slotname} died at {location}.", v));    // empty value = cannot fill
		CHECK(!Causes::Fill("{slotname} died with {companionname}.", v));  // missing value
		CHECK(Causes::Fill("{slotname} and {slotname}", v) == "Lucas and Lucas");
	}

	void Problem()
	{
		CHECK(Causes::Problem("{slotname} died.").empty());
		CHECK(!Causes::Problem("{slotname} met {nobody}.").empty());
		CHECK(!Causes::Problem("{slotname").empty());
		CHECK(!Causes::Problem("   ").empty());
	}

	void ChooseOnlyFillable()
	{
		std::mt19937             rng(1);
		const Causes::Values     v{ { "slotname", "Lucas" }, { "level", "7" } };
		std::vector<std::string> templates{ "{slotname} was killed by {killer}.", "{slotname} reached level {level}." };
		for (int i = 0; i < 50; ++i) {
			CHECK(Causes::Choose(templates, v, rng) == "Lucas reached level 7.");  // the killer one never fits
		}
	}

	void ChooseFallback()
	{
		std::mt19937 rng(1);
		CHECK(Causes::Choose({ "{slotname} was killed by {killer}." }, { { "slotname", "Lucas" } }, rng) == "Lucas died.");
		CHECK(Causes::Choose({}, {}, rng) == "A Fallout 4 player died.");
	}

	void ChooseSpreads()
	{
		std::mt19937          rng(1);
		const Causes::Values  v{ { "slotname", "L" } };
		std::set<std::string> seen;
		for (int i = 0; i < 200; ++i) {
			seen.insert(Causes::Choose({ "{slotname} a", "{slotname} b", "{slotname} c" }, v, rng));
		}
		CHECK(seen.size() == 3);
	}

	void Parse()
	{
		std::vector<std::string> problems;
		const auto               ok = Causes::Parse(R"({"causes": ["{slotname} died.", "{slotname} met {nobody}.", 5]})", problems);
		CHECK(ok == std::vector<std::string>({ "{slotname} died." }));
		CHECK(problems.size() == 2);  // the unknown placeholder and the number

		problems.clear();
		CHECK(Causes::Parse("not json", problems).empty());
		CHECK(problems.size() == 1);
		problems.clear();
		CHECK(Causes::Parse(R"({"other": []})", problems).empty());
		CHECK(problems.size() == 1);
	}

	void DefaultsAreValid()
	{
		for (const auto& t : Causes::Defaults()) {
			CHECK(Causes::Problem(t).empty());
		}
		CHECK(std::ranges::find(Causes::Defaults(), std::string{ Causes::kFallback }) != Causes::Defaults().end());
	}
}

int main()
{
	Placeholders();
	Fill();
	Problem();
	ChooseOnlyFillable();
	ChooseFallback();
	ChooseSpreads();
	Parse();
	DefaultsAreValid();
	std::printf(g_failed ? "%d check(s) failed\n" : "all checks passed\n", g_failed);
	return g_failed ? 1 : 0;
}
