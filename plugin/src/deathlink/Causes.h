#pragma once

// DeathLink cause strings: pure logic, no game or network types, so tests/cpp can build it on its own.
//
// A template is text with {placeholders}, for example "{slotname} was killed by {killer}." A template can
// only be used if every placeholder in it has a value right now (a death with no killer skips templates
// that name {killer}). Values are filled in by the game side (level, killer, location, worldspace,
// companionname) and the network side (slotname, randomslotname, randomservergame).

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
	inline constexpr std::string_view kPlaceholders[]{ "slotname", "level", "killer", "location", "worldspace",
		"randomslotname", "randomservergame", "companionname" };

	// Used when no template fits (and as the last built-in default). Only needs {slotname}.
	inline constexpr std::string_view kFallback = "{slotname} died.";

	// The placeholders a template names, in order (repeats included). nullopt if a brace is left open.
	std::optional<std::vector<std::string>> Placeholders(std::string_view a_template);

	// The template with every placeholder replaced, or nullopt if one has no value (missing or empty).
	std::optional<std::string> Fill(std::string_view a_template, const Values& a_values);

	// "" if the template is usable, else why not (unknown placeholder, open brace, empty).
	std::string Problem(std::string_view a_template);

	// One of the templates that can be filled now, picked at random and filled; kFallback filled if none can.
	std::string Choose(const std::vector<std::string>& a_templates, const Values& a_values, std::mt19937& a_rng);

	// The built-in templates, used when FO4Archipelago_DeathLink.json is missing or has none that are usable.
	const std::vector<std::string>& Defaults();

	// Templates from the JSON text {"causes": ["...", ...]}: the usable ones, with a note per rejected one in
	// a_problems. Empty when the text is not that shape (a_problems says why).
	std::vector<std::string> Parse(std::string_view a_json, std::vector<std::string>& a_problems);
}
