#include "deathlink/Causes.h"

// No game headers here: tests/cpp builds this file on its own (see the FO4APTests target in xmake.lua).
#include <algorithm>
#include <format>
#include <nlohmann/json.hpp>

#include "generated/DeathLinkCauses.gen.h"

namespace deathlink::Causes
{
	std::optional<std::vector<std::string>> Placeholders(std::string_view a_template)
	{
		std::vector<std::string> out;
		std::size_t              pos = 0;
		while ((pos = a_template.find('{', pos)) != std::string_view::npos) {
			const auto close = a_template.find('}', pos);
			if (close == std::string_view::npos) {
				return std::nullopt;
			}
			out.emplace_back(a_template.substr(pos + 1, close - pos - 1));
			pos = close + 1;
		}
		return out;
	}

	std::optional<std::string> Fill(std::string_view a_template, const Values& a_values)
	{
		std::string out;
		std::size_t pos = 0;
		while (pos < a_template.size()) {
			const auto open = a_template.find('{', pos);
			if (open == std::string_view::npos) {
				out += a_template.substr(pos);
				break;
			}
			const auto close = a_template.find('}', open);
			if (close == std::string_view::npos) {
				return std::nullopt;
			}
			out += a_template.substr(pos, open - pos);
			const auto it = a_values.find(a_template.substr(open + 1, close - open - 1));
			if (it == a_values.end() || it->second.empty()) {
				return std::nullopt;  // this placeholder cannot be filled right now
			}
			out += it->second;
			pos = close + 1;
		}
		return out;
	}

	namespace
	{
		bool IsKnownPlaceholder(std::string_view a_name)
		{
			return std::ranges::find(kPlaceholders, a_name) != std::end(kPlaceholders);
		}
	}

	std::string Problem(std::string_view a_template)
	{
		if (a_template.find_first_not_of(" \t") == std::string_view::npos) {
			return "empty";
		}
		const auto names = Placeholders(a_template);
		if (!names) {
			return "a { has no matching }";
		}
		for (const auto& name : *names) {
			if (!IsKnownPlaceholder(name)) {
				return "unknown placeholder {" + name + "}";
			}
		}
		return {};
	}

	namespace
	{
		// ASCII lower case, for comparisons that ignore case ("nuka-world" matches "Nuka-World").
		std::string Lower(std::string_view a_text)
		{
			std::string out(a_text);
			for (auto& c : out) {
				if (c >= 'A' && c <= 'Z') {
					c = static_cast<char>(c - 'A' + 'a');
				}
			}
			return out;
		}

		// One "when" entry from JSON: "value", "!value", or a list of those. "" if fine, else the problem.
		std::string ReadCondition(const std::string& a_name, const nlohmann::json& a_value, Condition& a_out)
		{
			if (!IsKnownPlaceholder(a_name)) {
				return "unknown placeholder \"" + a_name + "\" in when";
			}
			a_out.name = a_name;
			// A single string is treated as a list of one.
			const auto list = a_value.is_array() ? a_value : nlohmann::json::array({ a_value });
			for (const auto& v : list) {
				if (!v.is_string() || v.get<std::string>().empty() || v.get<std::string>() == "!") {
					return "when \"" + a_name + "\" needs text values, got " + v.dump();
				}
				const auto text = v.get<std::string>();
				if (text.front() == '!') {
					a_out.none.push_back(Lower(text.substr(1)));
				} else {
					a_out.any.push_back(Lower(text));
				}
			}
			if (a_out.any.empty() && a_out.none.empty()) {
				return "when \"" + a_name + "\" has no values";
			}
			return {};
		}
	}

	bool Matches(const std::vector<Condition>& a_when, const Values& a_values)
	{
		for (const auto& c : a_when) {
			const auto it = a_values.find(c.name);
			if (it == a_values.end() || it->second.empty()) {
				return false;
			}
			const auto value = Lower(it->second);
			if (!c.any.empty() && std::ranges::find(c.any, value) == c.any.end()) {
				return false;
			}
			if (std::ranges::find(c.none, value) != c.none.end()) {
				return false;
			}
		}
		return true;
	}

	bool AboutTheDeath(const Template& a_template)
	{
		constexpr std::string_view details[]{ "killer", "weapon", "location", "worldspace", "companionname", "powerarmor" };
		const auto isDetail = [&](std::string_view a_name) { return std::ranges::find(details, a_name) != std::end(details); };
		const auto names = Placeholders(a_template.text);
		return (names && std::ranges::any_of(*names, isDetail)) ||
		       std::ranges::any_of(a_template.when, isDetail, &Condition::name);  // &Condition::name: test that field of each entry
	}

	std::string Choose(const std::vector<Template>& a_templates, const Values& a_values, std::mt19937& a_rng)
	{
		std::vector<std::string> fitting;  // say something about this death
		std::vector<std::string> other;    // the rest: jokes, the multiworld, ...
		for (const auto& t : a_templates) {
			if (!Matches(t.when, a_values)) {
				continue;
			}
			if (auto filled = Fill(t.text, a_values)) {
				(AboutTheDeath(t) ? fitting : other).push_back(std::move(*filled));
			}
		}
		if (fitting.empty() && other.empty()) {
			// Even the fallback needs {slotname}; the network side always sets it, but stay safe.
			return Fill(kFallback, a_values).value_or("A Fallout 4 player died.");
		}
		const bool  fit = other.empty() || (!fitting.empty() && std::bernoulli_distribution(kFittingChance)(a_rng));
		const auto& usable = fit ? fitting : other;
		return usable[std::uniform_int_distribution<std::size_t>(0, usable.size() - 1)(a_rng)];
	}

	const std::vector<Template>& Defaults()
	{
		// static: built once, on first use, from the generated copy of data/deathlink/FO4Archipelago_DeathLink.json.
		static const std::vector<Template> defaults = [] {
			std::vector<std::string> problems;
			return Parse(generated::kDeathLinkJson, problems);  // tests/cpp checks this has no problems
		}();
		return defaults;
	}

	std::vector<Template> Parse(std::string_view a_json, std::vector<std::string>& a_problems)
	{
		std::vector<Template> out;
		nlohmann::json doc;
		try {
			doc = nlohmann::json::parse(a_json);
		} catch (const nlohmann::json::parse_error& e) {
			// e.byte is the position of the error; turn it into a line number for people editing the file.
			const auto upTo = a_json.substr(0, std::min<std::size_t>(e.byte, a_json.size()));
			const auto line = std::ranges::count(upTo, '\n') + 1;
			a_problems.push_back(std::format("not valid JSON near line {}: {}", line, e.what()));
			return out;
		}
		if (!doc.is_object() || !doc.contains("causes") || !doc["causes"].is_array()) {
			a_problems.emplace_back("expected {\"causes\": [\"...\", ...]}");
			return out;
		}
		for (const auto& entry : doc["causes"]) {
			Template t;
			std::string problem;
			if (entry.is_string()) {
				t.text = entry.get<std::string>();
			} else if (entry.is_object() && entry.contains("text") && entry["text"].is_string()) {
				t.text = entry["text"].get<std::string>();
				if (entry.contains("when")) {
					if (!entry["when"].is_object()) {
						problem = "when must be an object, like {\"worldspace\": \"Nuka-World\"}";
					} else {
						for (const auto& [name, value] : entry["when"].items()) {  // items(): key/value pairs, like a GDScript dict loop
							Condition c;
							problem = ReadCondition(name, value, c);
							if (!problem.empty()) {
								break;
							}
							t.when.push_back(std::move(c));
						}
					}
				}
			} else {
				a_problems.emplace_back("an entry is not a string or {\"text\": ...}: " + entry.dump());
				continue;
			}
			if (problem.empty()) {
				problem = Problem(t.text);
			}
			if (!problem.empty()) {
				a_problems.emplace_back("\"" + t.text + "\": " + problem);
				continue;
			}
			out.push_back(std::move(t));
		}
		return out;
	}
}
