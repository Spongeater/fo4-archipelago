#include "deathlink/Causes.h"

// No game headers here: tests/cpp builds this file on its own (see the FO4APTests target in xmake.lua).
#include <algorithm>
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
			if (std::ranges::find(kPlaceholders, name) == std::end(kPlaceholders)) {
				return "unknown placeholder {" + name + "}";
			}
		}
		return {};
	}

	std::string Choose(const std::vector<std::string>& a_templates, const Values& a_values, std::mt19937& a_rng)
	{
		std::vector<std::string> usable;
		for (const auto& t : a_templates) {
			if (auto filled = Fill(t, a_values)) {
				usable.push_back(std::move(*filled));
			}
		}
		if (usable.empty()) {
			// Even the fallback needs {slotname}; the network side always sets it, but stay safe.
			return Fill(kFallback, a_values).value_or("A Fallout 4 player died.");
		}
		return usable[std::uniform_int_distribution<std::size_t>(0, usable.size() - 1)(a_rng)];
	}

	const std::vector<std::string>& Defaults()
	{
		// static: built once, on first use, from the generated copy of data/deathlink/FO4Archipelago_DeathLink.json.
		static const std::vector<std::string> defaults(generated::kDeathLinkCauses.begin(), generated::kDeathLinkCauses.end());
		return defaults;
	}

	std::vector<std::string> Parse(std::string_view a_json, std::vector<std::string>& a_problems)
	{
		std::vector<std::string> out;
		// parse(..., nullptr, false): no exceptions; a bad file gives a "discarded" value instead.
		const auto doc = nlohmann::json::parse(a_json, nullptr, false);
		if (doc.is_discarded() || !doc.is_object() || !doc.contains("causes") || !doc["causes"].is_array()) {
			a_problems.emplace_back("expected {\"causes\": [\"...\", ...]}");
			return out;
		}
		for (const auto& entry : doc["causes"]) {
			if (!entry.is_string()) {
				a_problems.emplace_back("an entry is not a string: " + entry.dump());
				continue;
			}
			const auto text = entry.get<std::string>();
			if (auto problem = Problem(text); !problem.empty()) {
				a_problems.emplace_back("\"" + text + "\": " + problem);
				continue;
			}
			out.push_back(text);
		}
		return out;
	}
}
