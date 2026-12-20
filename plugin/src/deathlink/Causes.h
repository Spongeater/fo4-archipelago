#pragma once

// DeathLink cause strings: pure logic, no game or network types, so tests/cpp can build it on its own.
//
// A template is text with {placeholders}, for example "{slotname} was killed by {killer}." A template can
// only be used if every placeholder in it has a value right now (a death with no killer skips templates
// that name {killer}), and if every condition in its "when" matches. Values are filled in by the game side
// (DeathLink.cpp) and the network side (net/Client.cpp).

#include <map>
#include <optional>
#include <random>
#include <string>
#include <string_view>
#include <vector>

namespace deathlink::Causes
{
	using Values = std::map<std::string, std::string, std::less<>>;  // placeholder -> text; std::less<> allows string_view lookups

	// Every placeholder the DLL can fill. A template naming anything else is rejected when loaded.
	inline constexpr std::string_view kPlaceholders[]{
		// you
		"slotname", "playername", "sex", "level", "powerarmor", "weapon", "perk",
		// where and how
		"killer", "location", "worldspace", "companionname", "trackedquest", "storyquest",
		// other players
		"randomslotname", "randomservergame",
		// your last sent check
		"lastlocation", "lastitem", "lastitemplayer", "lastitemgame",
		// the last item sent anywhere in the multiworld
		"worldlocation", "worlditem", "worldfinder", "worlditemplayer", "worlditemgame",
		// the last item you received
		"receiveditem", "receivedfrom",
	};

	// Used when no template fits (and kept in the default file). Only needs {slotname}.
	inline constexpr std::string_view kFallback = "{slotname} died.";

	// One "when" entry: the placeholder's value must equal one of `any` (if there are any) and none of
	// `none` (the values written with a leading "!"). Compared ignoring case. An empty value never matches.
	struct Condition
	{
		std::string              name;
		std::vector<std::string> any;
		std::vector<std::string> none;
	};

	struct Template
	{
		std::string            text;
		std::vector<Condition> when;  // all must match
	};

	// The placeholders a template names, in order (repeats included). nullopt if a brace is left open.
	std::optional<std::vector<std::string>> Placeholders(std::string_view a_template);

	// The template with every placeholder replaced, or nullopt if one has no value (missing or empty).
	std::optional<std::string> Fill(std::string_view a_template, const Values& a_values);

	// Whether every condition matches the current values.
	bool Matches(const std::vector<Condition>& a_when, const Values& a_values);

	// "" if the text is usable, else why not (unknown placeholder, open brace, empty).
	std::string Problem(std::string_view a_template);

	// Whether a template says something about the death itself: its text or its "when" names the killer, weapon,
	// place, companion or power armor.
	bool AboutTheDeath(const Template& a_template);

	// How often Choose takes one of those, when there are also others that fit.
	inline constexpr double kFittingChance = 2.0 / 3.0;

	// One of the templates that can be used now, picked at random and filled; kFallback filled if there is none.
	std::string Choose(const std::vector<Template>& a_templates, const Values& a_values, std::mt19937& a_rng);

	// The built-in templates (a generated copy of data/deathlink/FO4Archipelago_DeathLink.json), used when
	// the installed file is missing or has none that are usable.
	const std::vector<Template>& Defaults();

	// Templates from the JSON text {"causes": [...]}. Each entry is a string, or an object
	// {"text": "...", "when": {"placeholder": "value" or ["value", "!value", ...]}}. Returns the usable ones,
	// with a note per rejected one in a_problems. Empty when the text is not that shape (a_problems says why).
	std::vector<Template> Parse(std::string_view a_json, std::vector<std::string>& a_problems);
}
