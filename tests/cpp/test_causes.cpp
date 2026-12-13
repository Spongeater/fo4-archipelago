// Tests for the pure parts of the DLL. No game code: build and run with
//     xmake build FO4APTests && xmake run FO4APTests
// Exit code 0 = all passed.

#include "deathlink/Causes.h"
#include "generated/DeathLinkCauses.gen.h"

#include <algorithm>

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
		std::vector<Causes::Template> templates{ { "{slotname} was killed by {killer}." }, { "{slotname} reached level {level}." } };
		for (int i = 0; i < 50; ++i) {
			CHECK(Causes::Choose(templates, v, rng) == "Lucas reached level 7.");  // the killer one never fits
		}
	}

	void ChooseFallback()
	{
		std::mt19937 rng(1);
		CHECK(Causes::Choose({ { "{slotname} was killed by {killer}." } }, { { "slotname", "Lucas" } }, rng) == "Lucas died.");
		CHECK(Causes::Choose({}, {}, rng) == "A Fallout 4 player died.");
	}

	void ChooseSpreads()
	{
		std::mt19937          rng(1);
		const Causes::Values  v{ { "slotname", "L" } };
		std::set<std::string> seen;
		for (int i = 0; i < 200; ++i) {
			seen.insert(Causes::Choose({ { "{slotname} a" }, { "{slotname} b" }, { "{slotname} c" } }, v, rng));
		}
		CHECK(seen.size() == 3);
	}

	std::vector<Causes::Template> ParseOk(std::string_view a_json)
	{
		std::vector<std::string> problems;
		auto                     out = Causes::Parse(a_json, problems);
		for (const auto& p : problems) {
			std::printf("  problem: %s\n", p.c_str());
		}
		CHECK(problems.empty());
		return out;
	}

	void Parse()
	{
		std::vector<std::string> problems;
		const auto               ok = Causes::Parse(R"({"causes": ["{slotname} died.", "{slotname} met {nobody}.", 5]})", problems);
		CHECK(ok.size() == 1 && ok[0].text == "{slotname} died." && ok[0].when.empty());
		CHECK(problems.size() == 2);  // the unknown placeholder and the number

		problems.clear();
		CHECK(Causes::Parse("not json", problems).empty());
		CHECK(problems.size() == 1);
		problems.clear();
		CHECK(Causes::Parse(R"({"other": []})", problems).empty());
		CHECK(problems.size() == 1);
	}

	void ParseWhen()
	{
		const auto t = ParseOk(R"({"causes": [{"text": "{slotname} drowned.", "when": {"worldspace": "Nuka-World", "killer": ["Gatorclaw", "!Nuka-Cola"]}}]})");
		CHECK(t.size() == 1 && t[0].when.size() == 2);

		std::vector<std::string> problems;
		const auto bad = Causes::Parse(R"({"causes": [
			{"text": "{slotname} a", "when": {"nobody": "x"}},
			{"text": "{slotname} b", "when": {"killer": ""}},
			{"text": "{slotname} c", "when": {"killer": 3}},
			{"text": "{slotname} d", "when": "Nuka-World"},
			{"when": {"killer": "x"}},
			{"text": "{slotname} ok", "when": {"killer": "!"}}
		]})", problems);
		CHECK(bad.empty());
		CHECK(problems.size() == 6);
	}

	void Filters()
	{
		const auto t = ParseOk(R"({"causes": [
			{"text": "nuka", "when": {"worldspace": "nuka-world"}},
			{"text": "not commonwealth", "when": {"worldspace": "!Commonwealth"}},
			{"text": "big killer in armor", "when": {"powerarmor": "yes", "killer": ["Deathclaw", "Mirelurk Queen"]}}
		]})");
		CHECK(t.size() == 3);
		Causes::Values v{ { "worldspace", "Nuka-World" }, { "powerarmor", "no" }, { "killer", "Deathclaw" } };
		CHECK(Causes::Matches(t[0].when, v));   // case ignored
		CHECK(Causes::Matches(t[1].when, v));
		CHECK(!Causes::Matches(t[2].when, v));  // not in power armor
		v["powerarmor"] = "yes";
		CHECK(Causes::Matches(t[2].when, v));
		v["killer"] = "Raider";
		CHECK(!Causes::Matches(t[2].when, v));
		v["worldspace"] = "Commonwealth";
		CHECK(!Causes::Matches(t[0].when, v));
		CHECK(!Causes::Matches(t[1].when, v));
		v["worldspace"] = "";  // an empty value never matches, not even a "!" condition
		CHECK(!Causes::Matches(t[1].when, v));

		std::mt19937 rng(1);
		const Causes::Values here{ { "slotname", "L" }, { "worldspace", "Nuka-World" } };
		const std::vector<Causes::Template> list{ { "{slotname} in the park", t[0].when }, { "{slotname} at home", t[1].when } };
		for (int i = 0; i < 20; ++i) {
			const auto s = Causes::Choose(list, here, rng);
			CHECK(s == "L in the park" || s == "L at home");
		}
		const Causes::Values home{ { "slotname", "L" }, { "worldspace", "Commonwealth" } };
		CHECK(Causes::Choose(list, home, rng) == "L died.");  // neither fits: fallback
	}

	void DefaultsAreValid()
	{
		// The shipped file, embedded: every entry must load (a rejected one would be logged in-game).
		const auto all = ParseOk(generated::kDeathLinkJson);
		CHECK(all.size() == Causes::Defaults().size());
		CHECK(std::ranges::any_of(Causes::Defaults(), [](const auto& t) { return t.text == Causes::kFallback && t.when.empty(); }));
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
	ParseWhen();
	Filters();
	DefaultsAreValid();
	std::printf(g_failed ? "%d check(s) failed\n" : "all checks passed\n", g_failed);
	return g_failed ? 1 : 0;
}
