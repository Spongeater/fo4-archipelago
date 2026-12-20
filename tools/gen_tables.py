"""Generate the DLL and apworld tables from data/.

Outputs:
    plugin/src/generated/Checks.gen.h    C++ check table for the DLL
    plugin/src/generated/Items.gen.h     C++ item table for the DLL
    plugin/src/generated/Counters.gen.h  C++ counter-source table for the DLL (radiant quests)
    apworld/fallout4/data/generated.py    Python tables for the apworld
    tools/xedit/FO4AP_perk_slots.tsv      perk-chart slots and the real ranks they replace, for FO4AP_ApplyPerkSlots.pas
    tools/xedit/FO4AP_placement_forms.tsv every form a location points at, for FO4AP_ExportPlacement.pas (regions)
    tools/xedit/FO4AP_locks.tsv           doors to lock and their keys, for FO4AP_ApplyLocks.pas (data/esp/locks.json)
    mcm/config.json                       MCM menu: mcm/config.base.json plus a Summon button per companion item
    plugin/src/generated/DeathLinkCauses.gen.h  built-in DeathLink causes (data/deathlink/FO4Archipelago_DeathLink.json)

Usage (from the repo root):
    python tools/gen_tables.py           # write outputs that changed
    python tools/gen_tables.py --check   # exit 1 if a committed output is stale

xmake runs this before every build. Outputs are committed so a diff shows data changes.
Both outputs carry the same DATA_HASH so the DLL can tell when the apworld differs.
"""

from __future__ import annotations

import argparse
import csv
import functools
import hashlib
import re
import json
import sys
from pathlib import Path

import datafiles  # tools/datafiles.py: the script's own folder is on the import path

ROOT = Path(__file__).resolve().parent.parent
OUT_CPP = Path("plugin/src/generated/Checks.gen.h")
OUT_ITEMS_CPP = Path("plugin/src/generated/Items.gen.h")
OUT_COUNTERS_CPP = Path("plugin/src/generated/Counters.gen.h")
OUT_SPAWN_POOLS_CPP = Path("plugin/src/generated/SpawnPools.gen.h")
OUT_KICKOUTS_CPP = Path("plugin/src/generated/Kickouts.gen.h")
KICKOUTS_FILE = Path("data/logic/kickouts.json")
GOAL_RISKS_FILE = Path("data/logic/goal_risks.json")  # actions that may make a chosen goal impossible
OUT_GOAL_RISKS_CPP = Path("plugin/src/generated/GoalRisks.gen.h")
TRAP_BLOCKS_FILE = Path("data/logic/trap_blocks.json")  # places where traps wait
OUT_TRAP_BLOCKS_CPP = Path("plugin/src/generated/TrapBlocks.gen.h")
TRAP_BLOCK_KINDS = ("quest_running", "interior_location", "worldspace")
# Slot options a kick-out row may name, with their values (apworld options.py); slot data sends the value's key.
KICKOUT_OPTIONS = {"base_game_faction": {"brotherhood", "institute", "railroad", "minutemen"},
                   "nuka_world_faction": {"raiders", "minutemen"}}
OUT_PY = Path("apworld/fallout4/data/generated.py")
PACKS_FILE = Path("data/packs.json")  # content packs: base game, each DLC, Creation Club
OUT_PACKS_CPP = Path("plugin/src/generated/Packs.gen.h")
PACK_FIELDS = ("key", "name", "goal", "faction_option", "masters", "esp", "available")
ALL_FACTIONS = "all"  # goal_for value: the goal row counts whatever the pack's faction option says
FORM_RE = re.compile(r"^(.+\.(?:esm|esp|esl)):0x[0-9A-Fa-f]+$", re.IGNORECASE)
OUT_PERK_SLOTS = Path("tools/xedit/FO4AP_perk_slots.tsv")
OUT_PLACEMENT_FORMS = Path("tools/xedit/FO4AP_placement_forms.tsv")
OUT_LOCKS = Path("tools/xedit/FO4AP_locks.tsv")
LOCKS_FILE = Path("data/esp/locks.json")
SLOT_DATA_FILE = Path("data/slot_data.json")  # the slot-data contract (apworld -> DLL)
DEATHLINK_FILE = Path("data/deathlink/FO4Archipelago_DeathLink.json")  # also installed for players to edit
OUT_DEATHLINK_CPP = Path("plugin/src/generated/DeathLinkCauses.gen.h")
MCM_BASE = Path("mcm/config.base.json")
OUT_MCM = Path("mcm/config.json")
MCM_SHIM = "FO4Archipelago.esp|F99"  # the shim quest the MCM calls (FO4AP_ShimQuestScript)
LOCK_LEVELS = {"Novice", "Advanced", "Expert", "Master"}  # xEdit's names for a lock's level
TAB, NEWLINE = chr(9), chr(10)  # spelled out: the slot list is plain tab-separated text for xEdit
# Rule kind -> the rule field that holds its number (None: no number). Kinds not listed are rejected.
RULE_KINDS = {"quest_completed": None, "quest_stage": "stage", "item_acquired": None, "level_reached": "level",
              "kill_count": "count", "actor_killed": None, "item_equipped": None,
              "marker_discovered": None, "stat_threshold": "count", "workshop_owned": None,
              "location_cleared": None, "quest_stage_done": None,
              "counter_reached": "count", "perk_owned": None, "companion_active": None,
              "item_named": None, "check_sent": None, "checks_count": "count", "script_flag": None}
# rule kinds that do not point at a game form
NO_FORM_RULES = {"level_reached", "stat_threshold", "counter_reached", "check_sent", "checks_count"}
# rule.unless_faction: the trigger does not fire while the seed's base_game_faction is one of these (a faction's
# own checks are never killed when that faction is the goal). Only these detectors apply it.
# rule.unless_goal (true): the trigger does not fire when this check is one the seed's goal needs, so failing a
# quest never counts as finishing it.
UNLESS_KINDS = {"quest_stage_done", "check_sent"}
STATS_FILE = Path("data/pipboy_stats.json")  # the Pip-Boy stat labels stat_threshold rows may name
HANDLER_KINDS = {"add_form", "spawn_actor", "force_weather", "collectible", "story_item", "token_item", "spawn_token", "set_global", "progressive_perk",
                 "recruit_companion", "spawn_unique"}  # kinds the DLL has a delivery handler for
CLASSIFICATIONS = {"progression", "useful", "filler", "trap"}  # names of Archipelago's ItemClassification flags
SPECIAL = {"Strength", "Perception", "Endurance", "Charisma", "Intelligence", "Agility", "Luck"}  # collectible actor_value
REGIONS_FILE = Path("data/regions/regions.tsv")  # region names and levels (hand-made)
LEVELS_FILE = Path("data/logic/levels.json")      # level anchors: items the "Reached Level N" chain waits for
# logic.requires entries: comma-free tokens, "a|b" = a or b. Prefixed tokens take a key or a name after the colon.
REQUIRE_WORDS = {"kelloggs_key", "any_companion", "no_level", "relay_components"}
REQUIRE_PREFIXES = {"after", "via", "started", "item", "companion", "recruit", "perk"}
# Requirements accepted before their items exist; met automatically until then. Empty: every item exists.
PENDING_REQUIREMENTS: set[str] = set()


def cpp_str(s: str) -> str:
    # json.dumps escapes quotes, backslashes and non-ASCII the same way a C++ literal needs.
    return json.dumps(s, ensure_ascii=True)


def load(root: Path) -> tuple[list[dict], list[dict], dict]:
    registry = json.loads((root / "data" / "ids.json").read_text(encoding="utf-8"))
    return datafiles.location_rows(root), datafiles.item_rows(root), registry


def data_hash(locations: list[dict], items: list[dict], registry: dict) -> str:
    blob = json.dumps([locations, items, registry["locations"], registry["items"]], sort_keys=True)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:12]


def check_unique(rows: list[dict], what: str) -> None:
    for field in ("key", "name"):
        values = [r[field] for r in rows]
        dupes = sorted({v for v in values if values.count(v) > 1})
        if dupes:
            raise ValueError(f"duplicate {what} {field}s: " + ", ".join(dupes))


def ap_id(registry: dict, section: str, key: str) -> int:
    if key not in registry[section]:
        raise ValueError(f"{key}: no AP ID; run python tools/assign_ids.py")
    return registry[section][key]


def trigger_variants(row: dict) -> list[tuple[dict, dict]]:
    """Every (row, game form) pair that fires this check. The row's own rule with game and each
    game.also entry (copies of the same collectible), then each entry of "alternatives": another rule
    kind with its own game form, for checks that more than one event can complete (Weatherby: its
    marker on one quest ending, a quest stage on the other). An alternative may name another content pack
    ("dlc") when that pack's form stands in for this one; it does nothing without that plugin."""
    variants = []
    for source in [row, *row.get("alternatives", [])]:
        merged = {**row, "rule": source["rule"], "dlc": source.get("dlc", row.get("dlc", "base"))}  # {**a, "k": v}: copy of a with k replaced, like dict.merge
        game = source.get("game", {})
        variants += [(merged, entry) for entry in [game, *game.get("also", [])]]
    return variants


def location_to_cpp(row: dict, registry: dict) -> str:
    """One C++ row per trigger (see trigger_variants). They share the key and AP ID, so any of them
    fires the same check; the check queue ignores repeats."""
    return "\n".join(_cpp_row(r, entry, registry) for r, entry in trigger_variants(row))


def _cpp_row(row: dict, game: dict, registry: dict) -> str:
    rule = row["rule"]
    if rule["kind"] not in RULE_KINDS:
        raise ValueError(f"{row['key']}: unknown rule kind {rule['kind']!r}")
    if not row.get("category"):
        raise ValueError(f"{row['key']}: no category (set \"category\" at the top of its file)")
    plugin, local = "", "0"
    if rule["kind"] not in NO_FORM_RULES:
        form = game.get("form")
        if not form:
            raise ValueError(f"{row['key']}: game.form missing; run the list's validator with --write")
        plugin, _, local = form.rpartition(":")
    value_field = RULE_KINDS[rule["kind"]]
    value = int(rule[value_field]) if value_field else -1
    after_plugin, after_local, after_stage = after_gate(row)
    return (f"\t\t{{ {cpp_str(row['key'])}, {cpp_str(row['name'])}, {ap_id(registry, 'locations', row['key'])}, "
            f"{cpp_str(rule['kind'])}, {cpp_str(plugin)}, 0x{int(local, 16):06X}, "
            f"{cpp_str(game.get('edid') or '')}, {value}, {cpp_str(row.get('dlc', 'base'))}, "
            f"{cpp_str(after_plugin)}, 0x{after_local:06X}, {after_stage}, {cpp_str(rule_text(row))}, "
            f"{cpp_str(unless_faction(row))}, {unless_goal(row)} }},")


@functools.cache  # read the file once, like a GDScript static var filled on first use
def known_stats() -> frozenset[str]:
    return frozenset(json.loads((ROOT / STATS_FILE).read_text(encoding="utf-8"))["stats"])


@functools.cache
def known_counters() -> frozenset[str]:
    return frozenset(s["counter"] for s in datafiles.counter_sources(ROOT))


def rule_text(row: dict) -> str:
    """The rule's text parameter. stat_threshold: its Pip-Boy stat labels joined by '|' (the row fires
    when their sum reaches rule.count). quest_stage_done: its stages joined by '|' (any one fires the row).
    counter_reached: the counter's key (the row fires when that counter reaches rule.count).
    check_sent: the key of the check whose sending fires this row (rule.check).
    checks_count: the keys of rule.checks joined by '|' (the row fires once rule.count of them have fired).
    item_named: the in-game name of the item copy that fires it (a unique weapon's own name).
    script_flag: "script|variable", a bool in a script on the row's quest (the row fires when it is true).
    Empty for other rule kinds."""
    rule = row["rule"]
    if rule["kind"] == "check_sent":
        if not rule.get("check"):
            raise ValueError(f"{row['key']}: check_sent needs rule.check (a location key)")
        return rule["check"]
    if rule["kind"] == "checks_count":
        checks = rule.get("checks") or []
        if not checks or not 0 < int(rule.get("count", 0)) <= len(checks):
            raise ValueError(f"{row['key']}: checks_count needs rule.checks and 0 < rule.count <= len(checks)")
        return "|".join(checks)
    if rule["kind"] == "item_named":
        if not rule.get("name"):
            raise ValueError(f"{row['key']}: item_named needs rule.name (the item's in-game name)")
        return rule["name"]
    if rule["kind"] == "script_flag":
        parts = [rule.get("script") or "", rule.get("variable") or ""]
        if not all(parts) or "|" in "".join(parts):
            raise ValueError(f"{row['key']}: script_flag needs rule.script and rule.variable")
        return "|".join(parts)
    if rule["kind"] == "counter_reached":
        counter = rule.get("counter", "")
        if counter not in known_counters():
            raise ValueError(f"{row['key']}: counter_reached names unknown counter {counter!r}; see data/counter_sources/")
        return counter
    if rule["kind"] == "quest_stage_done":
        stages = [int(s) for s in rule.get("stages") or []]
        if not stages or min(stages) < 0:
            raise ValueError(f"{row['key']}: quest_stage_done needs rule.stages (non-negative)")
        return "|".join(str(s) for s in stages)
    if rule["kind"] != "stat_threshold":
        return ""
    stats = rule.get("stats") or []
    if not stats:
        raise ValueError(f"{row['key']}: stat_threshold needs rule.stats")
    unknown = [s for s in stats if s not in known_stats()]
    if unknown:
        raise ValueError(f"{row['key']}: unknown Pip-Boy stat(s) {unknown}; see {STATS_FILE}")
    return "|".join(stats)


def unless_faction(row: dict) -> str:
    """rule.unless_faction joined by '|' (empty: no condition). See UNLESS_KINDS."""
    factions = row["rule"].get("unless_faction") or []
    if not factions:
        return ""
    if row["rule"]["kind"] not in UNLESS_KINDS:
        raise ValueError(f"{row['key']}: rule.unless_faction is ignored by {row['rule']['kind']} (only {sorted(UNLESS_KINDS)})")
    unknown = sorted(set(factions) - KICKOUT_OPTIONS["base_game_faction"])
    if unknown:
        raise ValueError(f"{row['key']}: rule.unless_faction names unknown faction(s) {unknown}")
    return "|".join(factions)


def unless_goal(row: dict) -> str:
    """rule.unless_goal as a C++ bool. See UNLESS_KINDS."""
    value = row["rule"].get("unless_goal", False)
    if value and row["rule"]["kind"] not in UNLESS_KINDS:
        raise ValueError(f"{row['key']}: rule.unless_goal is ignored by {row['rule']['kind']} (only {sorted(UNLESS_KINDS)})")
    return "true" if value else "false"


def check_triggers(row: dict, keys: set[str]) -> None:
    """A check_sent trigger must name another existing location."""
    for merged, _ in trigger_variants(row):
        if merged["rule"]["kind"] == "check_sent" and (merged["rule"].get("check") not in keys or merged["rule"]["check"] == row["key"]):
            raise ValueError(f"{row['key']}: check_sent names {merged['rule'].get('check')!r}, not another location key")
        if merged["rule"]["kind"] == "checks_count":
            bad = [k for k in merged["rule"].get("checks") or [] if k not in keys or k == row["key"]]
            if bad:
                raise ValueError(f"{row['key']}: checks_count names {bad}, not other location keys")


AFTER_KINDS = {"marker_discovered", "workshop_owned"}  # detectors that apply rule.after (detect/QuestGate)


def after_gate(row: dict) -> tuple[str, int, int]:
    """rule.after: the check may only fire once a quest is completed ({"quest": form, "completed": true})
    or has reached a stage ({"quest": form, "stage": N}). Returns (plugin, local ID, stage); stage -1 means
    "completed", and an empty plugin means no gate. Only the detectors in AFTER_KINDS apply it."""
    after = row["rule"].get("after")
    if not after:
        return "", 0, 0
    if row["rule"]["kind"] not in AFTER_KINDS:
        raise ValueError(f"{row['key']}: rule.after is ignored by {row['rule']['kind']} (only {sorted(AFTER_KINDS)})")
    plugin, _, local = after.get("quest", "").rpartition(":")
    if not plugin:
        raise ValueError(f"{row['key']}: rule.after.quest must be 'Plugin.esm:0xID'")
    if bool(after.get("completed")) == ("stage" in after):
        raise ValueError(f"{row['key']}: rule.after needs exactly one of completed: true or stage")
    return plugin, int(local, 16), -1 if after.get("completed") else int(after["stage"])


def render_cpp(locations: list[dict], registry: dict, digest: str) -> str:
    body = "\n".join(location_to_cpp(r, registry) for r in locations)
    return f"""// GENERATED by tools/gen_tables.py from data/. Do not edit by hand.
#pragma once

#include <array>
#include <cstdint>
#include <string_view>

namespace generated
{{
	// Same value as DATA_HASH in the apworld; differs when the two were built from different data.
	inline constexpr std::string_view kDataHash = {cpp_str(digest)};

	// One row per check. The rule kind picks the detector; the other fields are its parameters.
	struct CheckRow
	{{
		std::string_view key;      // stable key, never renamed
		std::string_view name;     // display name (also the AP location name)
		std::int64_t     apId;     // AP location ID from data/ids.json
		std::string_view rule;     // detector kind, e.g. "quest_completed"
		std::string_view plugin;   // plugin that owns the form
		std::uint32_t    localId;  // local form ID inside that plugin
		std::string_view edid;     // editor ID, for logs only
		std::int32_t     value;    // the rule's number: quest_stage stage, level_reached level, kill_count count; -1 otherwise
		std::string_view dlc;      // content pack: "base", later one per DLC
		// Optional gate (rule.after): fire only once this quest is completed (afterStage -1) or has
		// reached afterStage. afterPlugin is empty when there is no gate.
		std::string_view afterPlugin;
		std::uint32_t    afterLocalId;
		std::int32_t     afterStage;
		std::string_view text;  // the rule's text parameter, '|'-separated: stat_threshold stat labels, quest_stage_done stages, counter_reached counter key, check_sent check key, checks_count check keys, script_flag script and variable; else empty
		std::string_view unlessFaction;  // '|'-separated base_game_faction values that block this trigger; empty = none
		bool             unlessGoal;     // this trigger is blocked when the seed's goal needs this check
	}};

	// std::to_array builds a fixed-size array and works out the length, like a GDScript const Array.
	inline constexpr auto kChecks = std::to_array<CheckRow>({{
{body}
	}});
}}
"""


def split_form(key: str, form: str, field: str) -> tuple[str, int]:
    plugin, _, local = form.rpartition(":")
    if not plugin:
        raise ValueError(f"{key}: {field} must be 'Plugin.esm:0xID'")
    return plugin, int(local, 16)


def check_link(row: dict, locations: dict[str, dict]) -> None:
    """link: the location this item stands for (collectibles, story items): picking that form up in the game
    sends the check, and the DLL takes the bonus or the item back. Same form as the location, except for a
    token_item: a stand-in form, given when the item arrives (or when the linked check fires and it is not in the seed)."""
    link = row.get("link")
    if link is None:
        return
    loc = locations.get(link)
    if loc is None:
        raise ValueError(f"{row['key']}: link {link!r} is not a location key")
    if row["handler"].get("kind") == "token_item":
        return
    if loc.get("game", {}).get("form", "").lower() != row["handler"].get("form", "").lower():
        raise ValueError(f"{row['key']}: handler.form differs from the form of its link {link}")


def item_to_cpp(row: dict, registry: dict) -> str:
    handler = row["handler"]
    if row.get("classification") not in CLASSIFICATIONS:
        raise ValueError(f"{row['key']}: classification must be one of {sorted(CLASSIFICATIONS)}")
    weight = row.get("weight", 0)
    if not isinstance(weight, int) or weight < 0:
        raise ValueError(f"{row['key']}: weight must be a whole number, 0 or more")
    # Linked items (collectibles) are placed once each for their location, never picked at random.
    if row["classification"] in ("filler", "trap") and weight == 0 and not row.get("link"):
        raise ValueError(f"{row['key']}: a {row['classification']} item needs a weight above 0, or it is never placed")
    if handler["kind"] not in HANDLER_KINDS:
        raise ValueError(f"{row['key']}: unknown handler kind {handler['kind']!r}")
    plugin, local = split_form(row["key"], handler.get("form", ""), "handler.form")
    count = int(handler.get("count", 1))
    perk_plugin, perk_local, actor_value = "", 0, handler.get("actor_value", "")
    if handler["kind"] == "collectible":
        # count 0 is allowed here: a magazine gives only its perk, not the magazine.
        if count < 0 or not row.get("link"):
            raise ValueError(f"{row['key']}: a collectible needs a link and a count of 0 or more")
        if bool(handler.get("perk")) == bool(actor_value):
            raise ValueError(f"{row['key']}: a collectible needs exactly one of handler.perk and handler.actor_value")
        if actor_value and actor_value not in SPECIAL:
            raise ValueError(f"{row['key']}: actor_value must be one of {sorted(SPECIAL)}")
        if handler.get("perk"):
            perk_plugin, perk_local = split_form(row["key"], handler["perk"], "handler.perk")
    elif count < 1:
        raise ValueError(f"{row['key']}: handler.count must be at least 1")
    if handler["kind"] in ("story_item", "token_item", "recruit_companion") and not row.get("link"):
        raise ValueError(f"{row['key']}: a {handler['kind']} needs a link (the location of the same item)")
    # text: the SPECIAL stat of a collectible, the in-game name a unique weapon gets (announced on delivery),
    # or the spawn pool of a spawn_token.
    text = actor_value
    if handler["kind"] == "spawn_token":
        text = handler.get("pool", "")
        if not text:
            raise ValueError(f"{row['key']}: a spawn_token needs handler.pool (a pool of data/spawn_pools/)")
    if handler["kind"] == "spawn_unique":
        text = handler.get("name", "")
        if not text:
            raise ValueError(f"{row['key']}: a spawn_unique needs handler.name (the in-game name)")
    return (f"\t\t{{ {cpp_str(row['key'])}, {cpp_str(row['name'])}, {ap_id(registry, 'items', row['key'])}, "
            f"{cpp_str(handler['kind'])}, {cpp_str(plugin)}, 0x{local:06X}, {count}, "
            f"{cpp_str(row.get('dlc', 'base'))}, {cpp_str(row.get('link', ''))}, "
            f"{cpp_str(perk_plugin)}, 0x{perk_local:06X}, {cpp_str(text)} }},")


def rank_to_cpp(rank: dict) -> str:
    plugin, local = split_form(rank["key"], rank["real"]["form"], "real.form")
    female = rank["real"].get("female")
    f_plugin, f_local = split_form(rank["key"], female["form"], "real.female.form") if female else ("", 0)
    return (f"\t\t{{ {cpp_str(rank['key'])}, {cpp_str(rank['perk'])}, {int(rank['rank'])}, {cpp_str(plugin)}, "
            f"0x{local:06X}, {cpp_str(rank['real']['edid'])}, {cpp_str(f_plugin)}, 0x{f_local:06X}, "
            f"{cpp_str(rank.get('dlc', 'base'))} }},")


def mods_to_cpp(items: list[dict]) -> str:
    """spawn_unique items: their mod list (FLST, attached whole) and single mods (OMOD), in order."""
    lines = []
    for r in items:
        handler = r["handler"]
        if handler["kind"] != "spawn_unique":
            continue
        entries = ([("list", handler["mod_list"])] if handler.get("mod_list") else []) + [("mod", m) for m in handler.get("mods", [])]
        for kind, form in entries:
            plugin, local = split_form(r["key"], form, f"handler.{kind}")
            lines.append(f"\t\t{{ {cpp_str(r['key'])}, {cpp_str(kind)}, {cpp_str(plugin)}, 0x{local:06X} }},")
    return "\n".join(lines)


def ammo_to_cpp(items: list[dict]) -> str:
    """spawn_unique items with handler.ammo: the rounds given with the weapon (handler.ammo_count of them)."""
    lines = []
    for r in items:
        handler = r["handler"]
        if not handler.get("ammo"):
            continue
        if handler["kind"] != "spawn_unique":
            raise ValueError(f"{r['key']}: handler.ammo is only read for spawn_unique items")
        count = handler.get("ammo_count")
        if not isinstance(count, int) or count < 1:
            raise ValueError(f"{r['key']}: handler.ammo needs ammo_count, a whole number above 0")
        plugin, local = split_form(r["key"], handler["ammo"], "handler.ammo")
        lines.append(f"\t\t{{ {cpp_str(r['key'])}, {cpp_str(plugin)}, 0x{local:06X}, {count} }},")
    return "\n".join(lines)


def render_items_cpp(items: list[dict], registry: dict, ranks: list[dict] = ()) -> str:
    body = "\n".join(item_to_cpp(r, registry) for r in items)
    rank_body = "\n".join(rank_to_cpp(r) for r in sorted(ranks, key=lambda r: (r["perk"], r["rank"])))
    mod_body = mods_to_cpp(items)
    # std::to_array cannot deduce an empty list, so an empty table is spelled out.
    mods_decl = (f"\tinline constexpr auto kItemMods = std::to_array<ItemModRow>({{\n{mod_body}\n\t}});" if mod_body
                 else "\tinline constexpr std::array<ItemModRow, 0> kItemMods{};")
    ammo_body = ammo_to_cpp(items)
    ammo_decl = (f"\tinline constexpr auto kItemAmmo = std::to_array<ItemAmmoRow>({{\n{ammo_body}\n\t}});" if ammo_body
                 else "\tinline constexpr std::array<ItemAmmoRow, 0> kItemAmmo{};")
    return f"""// GENERATED by tools/gen_tables.py from data/. Do not edit by hand.
#pragma once

#include <array>
#include <cstdint>
#include <string_view>

namespace generated
{{
	// One row per item. The handler kind picks the delivery handler; the other fields are its parameters.
	struct ItemRow
	{{
		std::string_view key;      // stable key, never renamed
		std::string_view name;     // display name (also the AP item name)
		std::int64_t     apId;     // AP item ID from data/ids.json
		std::string_view handler;  // delivery handler kind, e.g. "add_form"
		std::string_view plugin;   // plugin that owns the form
		std::uint32_t    localId;  // local form ID inside that plugin
		std::int32_t     count;    // how many to give
		std::string_view dlc;      // content pack: "base", later one per DLC
		// "collectible" rows only (empty / 0 otherwise):
		std::string_view link;         // check key whose pickup gives this bonus in the game
		std::string_view perkPlugin;   // the bonus perk (skill bobbleheads, magazines) ...
		std::uint32_t    perkLocalId;  // ... and its local form ID
		std::string_view text;         // collectible: the SPECIAL stat raised by 1 (SPECIAL bobbleheads);
		                               // spawn_unique: the in-game name the built weapon gets
	}};

	inline constexpr auto kItems = std::to_array<ItemRow>({{
{body}
	}});

	// One row per perk-chart rank. The chart shows a placeholder (the check key's perk_owned form); the real
	// rank is hidden and granted by its Progressive item: each copy gives the lowest rank the player lacks.
	struct PerkRankRow
	{{
		std::string_view key;      // check key of the slot, e.g. "perk.gunslinger.2"
		std::string_view perk;     // key of the Progressive item that grants it
		std::int32_t     rank;     // 1..N
		std::string_view plugin;   // the real rank's plugin ...
		std::uint32_t    localId;  // ... and local form ID
		std::string_view edid;     // for logs only
		std::string_view femalePlugin;   // gendered perks (Lady Killer / Black Widow, ...): the female
		std::uint32_t    femaleLocalId;  // player's record; empty / 0 otherwise
		std::string_view dlc;      // content pack
	}};

	inline constexpr auto kPerkRanks = std::to_array<PerkRankRow>({{
{rank_body}
	}});

	// spawn_unique items (unique weapons): what to attach when the item is built, in order. "list" is a
	// FormList of mods (CustomItemQuest's ModsFormlist), "mod" a single ObjectMod.
	struct ItemModRow
	{{
		std::string_view item;     // item key
		std::string_view kind;     // "list" or "mod"
		std::string_view plugin;
		std::uint32_t    localId;
	}};

{mods_decl}

	// spawn_unique items: ammunition given with the weapon (handler.ammo, handler.ammo_count).
	struct ItemAmmoRow
	{{
		std::string_view item;     // item key
		std::string_view plugin;   // the AMMO record's plugin ...
		std::uint32_t    localId;  // ... and local form ID
		std::int32_t     count;
	}};

{ammo_decl}
}}
"""


def counter_to_cpp(source: dict) -> str:
    lines = []
    for q in source["quests"]:
        plugin, _, local = q["form"].rpartition(":")
        stages = "|".join(str(int(s)) for s in q["stages"])
        if not plugin or not stages:
            raise ValueError(f"{source['counter']}: quest {q.get('edid')} needs form and stages")
        lines.append(f"\t\t{{ {cpp_str(source['counter'])}, {cpp_str(plugin)}, 0x{int(local, 16):06X}, "
                     f"{cpp_str(q.get('edid', ''))}, {cpp_str(stages)} }},")
    return "\n".join(lines)


def render_counters_cpp(sources: list[dict]) -> str:
    body = "\n".join(counter_to_cpp(s) for s in sources)
    return f"""// GENERATED by tools/gen_tables.py from data/counter_sources/. Do not edit by hand.
#pragma once

#include <array>
#include <cstdint>
#include <string_view>

namespace generated
{{
	// One row per quest that feeds a counter. Reaching one of its stages counts one completion.
	struct CounterSourceRow
	{{
		std::string_view counter;  // counter key, e.g. "radiant.minutemen"
		std::string_view plugin;   // plugin that owns the quest
		std::uint32_t    localId;  // local form ID of the quest
		std::string_view edid;     // editor ID, for logs only
		std::string_view stages;   // completion stages, '|'-separated
	}};

	inline constexpr auto kCounterSources = std::to_array<CounterSourceRow>({{
{body}
	}});
}}
"""


def render_spawn_pools_cpp(pools: list[dict]) -> str:
    rows = []
    seen = set()
    for pool in pools:
        if pool["pool"] in seen:
            raise ValueError(f"spawn pool {pool['pool']!r} is defined twice")
        seen.add(pool["pool"])
        if not pool["spawns"]:
            raise ValueError(f"spawn pool {pool['pool']!r} is empty")
        where = f"spawn pool {pool['pool']}"
        keyword = pool.get("keyword")
        kw_plugin, kw_local = split_form(where, keyword["form"], "keyword") if keyword else ("", 0)
        kw_edid = keyword.get("edid", "") if keyword else ""
        for spawn in pool["spawns"]:
            plugin, local = split_form(where, spawn["form"], "form")
            min_level = spawn.get("min_level", 1)
            if not isinstance(min_level, int) or not 1 <= min_level <= 65535:
                raise ValueError(f"{where}: {spawn.get('edid', '?')}: min_level must be a whole number 1 to 65535")
            rows.append(f"\t\t{{ {cpp_str(pool['pool'])}, {cpp_str(plugin)}, 0x{local:06X}, {cpp_str(spawn.get('edid', ''))}, "
                        f"{cpp_str(kw_plugin)}, 0x{kw_local:06X}, {cpp_str(kw_edid)}, {min_level} }},")
    body = "\n".join(rows)
    return f"""// GENERATED by tools/gen_tables.py from data/spawn_pools/. Do not edit by hand.
#pragma once

#include <array>
#include <cstdint>
#include <string_view>

namespace generated
{{
	// One row per source a spawn pool can spawn from (a spawn_token item picks one row of its pool at random).
	struct SpawnPoolRow
	{{
		std::string_view pool;       // pool name, the item's handler.pool
		std::string_view plugin;     // plugin that owns the form
		std::uint32_t    localId;    // local form ID of the leveled actor list (LVLN) or NPC
		std::string_view edid;       // editor ID, for logs only
		std::string_view kwPlugin;   // the pool's keyword: only NPCs with it are spawned ("" = any NPC)
		std::uint32_t    kwLocalId;  // its local form ID (KYWD), 0 when there is none
		std::string_view kwEdid;     // its editor ID, for logs only
		std::uint16_t    minLevel;   // not used below this player level (1 = whatever the list allows)
	}};

	inline constexpr auto kSpawnPools = std::to_array<SpawnPoolRow>({{
{body}
	}});
}}
"""


def read_packs(doc: dict, registry: dict) -> list[dict]:
    """data/packs.json, checked: every field present, base first, unique keys and goals, one ID block per pack."""
    packs = doc.get("packs")
    if not isinstance(packs, list) or not packs or packs[0].get("key") != "base":
        raise ValueError(f"{PACKS_FILE}: needs a \"packs\" list that starts with the base game (key \"base\")")
    for pack in packs:
        missing = [f for f in PACK_FIELDS if f not in pack]
        if missing:
            raise ValueError(f"{PACKS_FILE}: {pack.get('key', '?')} lacks {missing}")
        if not pack["masters"]:
            raise ValueError(f"{PACKS_FILE}: {pack['key']} has no masters")
        if pack["faction_option"] is not None and pack["faction_option"] not in KICKOUT_OPTIONS:
            raise ValueError(f"{PACKS_FILE}: {pack['key']}: faction_option must be one of {sorted(KICKOUT_OPTIONS)}")
    for field in ("key", "name"):
        values = [p[field] for p in packs]
        if len(values) != len(set(values)):
            raise ValueError(f"{PACKS_FILE}: duplicate pack {field}s")
    goals = [p["goal"] for p in packs if p["goal"]]
    if len(goals) != len(set(goals)):
        raise ValueError(f"{PACKS_FILE}: duplicate goals")
    keys, blocks = [p["key"] for p in packs], registry.get("blocks", {})
    if set(keys) != set(blocks):
        raise ValueError(f"{PACKS_FILE}: packs {sorted(keys)} differ from the ID blocks in ids.json {sorted(blocks)}")
    return packs


def form_plugins(value) -> set[str]:
    """Every plugin a row's forms name: "Plugin.esm:0x123" strings and "plugin" fields, at any depth."""
    if isinstance(value, dict):
        out = {value["plugin"]} if isinstance(value.get("plugin"), str) else set()
        for v in value.values():
            out |= form_plugins(v)
        return out
    if isinstance(value, list):
        return set().union(*(form_plugins(v) for v in value)) if value else set()
    if isinstance(value, str):
        match = FORM_RE.match(value)
        return {match.group(1)} if match else set()
    return set()


def check_pack(row: dict, packs: list[dict], what: str) -> None:
    """check_pack_forms for the row, then for each alternative that names a pack of its own."""
    alternatives = row.get("alternatives", [])
    own = [a for a in alternatives if "dlc" not in a]
    check_pack_forms({**row, "alternatives": own}, packs, what)
    for alternative in alternatives:
        if "dlc" in alternative:
            check_pack_forms({"key": f"{row['key']} alternative", **alternative}, packs, what)


def check_pack_forms(row: dict, packs: list[dict], what: str) -> None:
    """A row's dlc must be a known pack, and its forms may come from the base game or its own pack only (a base
    row that needs Far Harbor's forms would break every game without Far Harbor)."""
    pack = row.get("dlc", "base")
    keys = [p["key"] for p in packs]
    if pack not in keys:
        raise ValueError(f"{row['key']}: {what} dlc {pack!r} is not a content pack ({', '.join(keys)}; {PACKS_FILE})")
    owner = {}
    for p in packs:
        for plugin in p["masters"] + ([p["esp"]] if p["esp"] else []):
            owner[plugin.lower()] = p["key"]
    for plugin in sorted(form_plugins(row)):
        other = owner.get(plugin.lower())
        if other not in (None, "base", pack):
            raise ValueError(f"{row['key']}: {what} of pack {pack!r} uses {plugin}, which belongs to pack {other!r}; "
                             f"set \"dlc\": \"{other}\"")


def check_goal_rows(locations: list[dict], packs: list[dict]) -> None:
    """goal_for names values of the row's pack's faction option, or "all". A pack that is available and has a goal
    needs a goal row for every faction value (or one for "all")."""
    by_key = {p["key"]: p for p in packs}
    for row in locations:
        values = row.get("goal_for", [])
        if not values:
            continue
        pack = by_key[row.get("dlc", "base")]
        allowed = {ALL_FACTIONS} | KICKOUT_OPTIONS.get(pack["faction_option"], set())
        if not pack["goal"] or set(values) - allowed:
            raise ValueError(f"{row['key']}: goal_for {values} is not valid for pack {pack['key']!r} "
                             f"(goal {pack['goal']!r}; allowed {sorted(allowed)})")
    for pack in packs:
        if not (pack["available"] and pack["goal"]):
            continue
        covered = {v for row in locations if row.get("dlc", "base") == pack["key"] for v in row.get("goal_for", [])}
        needed = KICKOUT_OPTIONS.get(pack["faction_option"], {ALL_FACTIONS})
        if ALL_FACTIONS not in covered and not needed <= covered:
            raise ValueError(f"pack {pack['key']!r}: no goal row for {sorted(needed - covered)}")


def render_packs_cpp(packs: list[dict]) -> str:
    lines = [f"\t\t{{ {cpp_str(p['key'])}, {cpp_str(p['name'])}, {cpp_str('|'.join(p['masters']))} }},"
             for p in packs]
    body = "\n".join(lines)
    return f"""// GENERATED by tools/gen_tables.py from {PACKS_FILE.as_posix()}. Do not edit by hand.
#pragma once

#include <array>
#include <string_view>

namespace generated
{{
	// A content pack (base game, a DLC, Creation Club). Slot data "content_packs" lists the keys in the seed.
	struct PackRow
	{{
		std::string_view key;      // the rows' "dlc" value, e.g. "far_harbor"
		std::string_view name;     // for players, e.g. "Far Harbor"
		std::string_view masters;  // game plugins the pack needs, '|'-separated
	}};

	inline constexpr auto kPacks = std::to_array<PackRow>({{
{body}
	}});
}}
"""


def render_trap_blocks_cpp(rows: list[dict], packs: list[dict]) -> str:
    """data/logic/trap_blocks.json: one C++ row per form, so the DLL resolves each with LookupForm."""
    lines = []
    for row in rows:
        where = row.get("key", "?")
        if row.get("kind") not in TRAP_BLOCK_KINDS:
            raise ValueError(f"{where}: trap block kind must be one of {TRAP_BLOCK_KINDS}")
        if not row.get("forms") or not row.get("reason"):
            raise ValueError(f"{where}: a trap block needs forms and a reason")
        check_pack(row, packs, "trap block")
        for form in row["forms"]:
            plugin, local = split_form(where, form, "forms")
            lines.append(f"\t\t{{ {cpp_str(where)}, TrapBlockKind::k{''.join(w.title() for w in row['kind'].split('_'))}, "
                         f"{cpp_str(plugin)}, 0x{local:06X}, {cpp_str(row['reason'])} }},")
    body = "\n".join(lines)
    return f"""// GENERATED by tools/gen_tables.py from {TRAP_BLOCKS_FILE.as_posix()}. Do not edit by hand.
#pragma once

#include <array>
#include <cstdint>
#include <string_view>

namespace generated
{{
	enum class TrapBlockKind
	{{
		kQuestRunning,      // the quest (QUST) is running
		kInteriorLocation,  // the player is in an interior cell whose location is this LCTN
		kWorldspace         // the player is in this worldspace (WRLD)
	}};

	// A place where traps wait. A block with several forms has one row per form.
	struct TrapBlockRow
	{{
		std::string_view key;      // stable key, for logs
		TrapBlockKind    kind;
		std::string_view plugin;   // plugin that owns the form; rows of an unloaded plugin are skipped
		std::uint32_t    localId;  // local form ID
		std::string_view reason;   // shown in the log, after "trap: "
	}};

	inline constexpr std::array<TrapBlockRow, {len(lines)}> kTrapBlocks{{ {{
{body}
	}} }};
}}
"""


def render_goal_risks_cpp(rows: list[dict], packs: list[dict], location_keys: set[str]) -> str:
    """data/logic/goal_risks.json: a goal name, a quest and its stages, the check that makes it moot, a message."""
    goal_pack = {p["goal"]: p for p in packs if p["goal"]}
    lines = []
    for row in rows:
        where = row.get("key", "?")
        pack = goal_pack.get(row.get("goal"))
        if pack is None:
            raise ValueError(f"{where}: goal must be one of {sorted(goal_pack)}")
        if row.get("unless_check") not in location_keys:
            raise ValueError(f"{where}: unless_check {row.get('unless_check')!r} is not a location key")
        if not row.get("message") or not row.get("stages"):
            raise ValueError(f"{where}: needs stages and a message")
        if row.get("goal_check", "") not in location_keys | {""}:
            raise ValueError(f"{where}: goal_check {row['goal_check']!r} is not a location key")
        unless = row.get("unless_quest", {})
        check_pack({"key": where, "dlc": pack["key"], "quest": row["quest"], "unless": unless.get("form", row["quest"])},
                   packs, "goal risk")
        unless_plugin, unless_local = split_form(where, unless["form"], "unless_quest") if unless else ("", 0)
        plugin, local = split_form(where, row["quest"], "quest")
        stages = "|".join(str(int(x)) for x in row["stages"])
        lines.append(f"\t\t{{ {cpp_str(row['key'])}, {cpp_str(row['goal'])}, {cpp_str(plugin)}, 0x{local:06X}, "
                     f"{cpp_str(row.get('edid', ''))}, {cpp_str(stages)}, {cpp_str(row['unless_check'])}, {cpp_str(row.get('goal_check', ''))}, "
                     f"{cpp_str(unless_plugin)}, 0x{unless_local:06X}, {int(unless.get('stage', 0))}, {cpp_str(row['message'])} }},")
    body = "\n".join(lines)
    return f"""// GENERATED by tools/gen_tables.py from {GOAL_RISKS_FILE.as_posix()}. Do not edit by hand.
#pragma once

#include <array>
#include <cstdint>
#include <string_view>

namespace generated
{{
	// Something the player did that may make a chosen goal impossible on this save (no kick-out global for it).
	// When the seed's goals include goal, the quest has reached one of the stages and unlessCheck is not sent,
	// the message is shown.
	struct GoalRiskRow
	{{
		std::string_view key;          // stable key, for logs
		std::string_view goal;         // a Goals option value, e.g. "Far Harbor"
		std::string_view plugin;       // plugin that owns the quest
		std::uint32_t    localId;      // local form ID of the quest (QUST)
		std::string_view edid;         // editor ID, for logs only
		std::string_view stages;       // '|'-separated stages
		std::string_view unlessCheck;  // once this check is sent, the risk is moot
		std::string_view goalCheck;    // only when the goal needs this check; empty: always
		std::string_view unlessPlugin; // not when this quest is at or past unlessStage; empty: no such quest
		std::uint32_t    unlessLocalId;
		std::int32_t     unlessStage;
		std::string_view message;      // shown in a message box
	}};

	inline constexpr auto kGoalRisks = std::to_array<GoalRiskRow>({{
{body}
	}});
}}
"""


def render_kickouts_cpp(rows: list[dict]) -> str:
    lines = []
    for row in rows:
        where = row.get("key", "?")
        values = KICKOUT_OPTIONS.get(row.get("option"))
        if values is None or row.get("value") not in values:
            raise ValueError(f"{where}: option/value must be one of {KICKOUT_OPTIONS}")
        if not row.get("message"):
            raise ValueError(f"{where}: needs a message")
        plugin, local = split_form(where, row["global"], "global")
        lines.append(f"\t\t{{ {cpp_str(row['key'])}, {cpp_str(row['option'])}, {cpp_str(row['value'])}, {cpp_str(plugin)}, "
                     f"0x{local:06X}, {cpp_str(row.get('edid', ''))}, {cpp_str(row['message'])} }},")
    body = "\n".join(lines)
    return f"""// GENERATED by tools/gen_tables.py from {KICKOUTS_FILE.as_posix()}. Do not edit by hand.
#pragma once

#include <array>
#include <cstdint>
#include <string_view>

namespace generated
{{
	// A faction that can throw the player out. When the slot option has this value and the game sets the
	// global to 1 or more, the seed's goal cannot be finished on this save any more: the message is shown.
	struct KickoutRow
	{{
		std::string_view key;      // stable key, for logs
		std::string_view option;   // slot option, e.g. "base_game_faction"
		std::string_view value;    // the option value this row is for, e.g. "brotherhood"
		std::string_view plugin;   // plugin that owns the global
		std::uint32_t    localId;  // local form ID of the global (GLOB)
		std::string_view edid;     // editor ID, for logs only
		std::string_view message;  // shown in a message box
	}};

	inline constexpr auto kKickouts = std::to_array<KickoutRow>({{
{body}
	}});
}}
"""


def check_spawn_pools(items: list[dict], pools: list[dict]) -> None:
    names = {p["pool"] for p in pools}
    for row in items:
        pool = row["handler"].get("pool")
        if row["handler"]["kind"] == "spawn_token" and pool not in names:
            raise ValueError(f"{row['key']}: spawn pool {pool!r} is not in data/spawn_pools/")


def read_regions(root: Path) -> dict[str, int]:
    """data/regions/regions.tsv -> {region: level}, in file order."""
    lines = [l for l in (root / REGIONS_FILE).read_text(encoding="utf-8").splitlines() if l and not l.startswith("#")]
    rows = list(csv.DictReader(lines, delimiter="\t"))
    return {r["region"]: int(r["level"]) for r in rows}


def read_levels(root: Path) -> dict[int, list[str]]:
    """data/logic/levels.json -> {level: requirements (logic.requires tokens) of "Reached Level <level>"}."""
    doc = json.loads((root / LEVELS_FILE).read_text(encoding="utf-8"))
    return {int(level): list(tokens) for level, tokens in doc["anchors"].items()}


def check_requires(row: dict, keys: set[str], item_names: set[str], progression_names: set[str] = frozenset()) -> None:
    """progression_names: items classed progression (a perk: gate must name one, or fill would ignore it)."""
    for entry in row["logic"].get("requires", []):
        alternatives = entry.split("|")
        if "no_level" in alternatives and len(alternatives) > 1:
            raise ValueError(f"{row['key']}: no_level cannot be part of an a|b alternative")
        for token in alternatives:
            prefix, colon, value = token.partition(":")
            if not colon:
                if token not in REQUIRE_WORDS:
                    raise ValueError(f"{row['key']}: unknown requirement {token!r}")
                continue
            if prefix not in REQUIRE_PREFIXES:
                raise ValueError(f"{row['key']}: unknown requirement {token!r}")
            if prefix in ("after", "via", "started") and value not in keys:
                raise ValueError(f"{row['key']}: {token!r} names no location key")
            if prefix == "item" and value not in item_names and token not in PENDING_REQUIREMENTS:
                raise ValueError(f"{row['key']}: {token!r} names no item")
            if prefix == "perk":  # perk:<Perk>:<rank>, e.g. perk:Locksmith:3
                perk, _, rank = value.rpartition(":")
                if f"Progressive {perk}" not in item_names or not rank.isdigit() or int(rank) < 1:
                    raise ValueError(f"{row['key']}: {token!r} needs perk:<Perk>:<rank> with a Progressive <Perk> item")
                if f"Progressive {perk}" not in progression_names:
                    raise ValueError(f"{row['key']}: {token!r}: Progressive {perk} must be classification progression")
            if prefix in ("companion", "recruit") and f"Companion: {value}" not in item_names:
                raise ValueError(f"{row['key']}: {token!r} names no companion item")


def level_gate(row: dict, regions: dict[str, int]) -> tuple[int, bool]:
    """(level, glitchable) for a location. Perk slots open at their rank's level and level checks at theirs: those
    are hard limits. Everything else waits for its region's level, which the glitch item may skip (see rules.py).
    no_level in requires drops the region level."""
    region = row["logic"]["region"]
    if region not in regions:
        raise ValueError(f"{row['key']}: region {region!r} is not in {REGIONS_FILE}")
    if row["category"] == "perk_rank":
        return max(1, int(row.get("level", 0))), False
    if row["rule"]["kind"] == "level_reached":
        return int(row["rule"]["level"]), False
    if "no_level" in row["logic"].get("requires", []):
        return 1, False
    return max(1, regions[region]), True


SLOT_DATA_TYPES = {"bool", "int", "str", "list[str]"}


def read_slot_data(doc: dict) -> dict[str, str]:
    """The slot-data contract as {key: type}. Raises on an entry without a known type or a dll flag."""
    keys = doc.get("keys")
    if not isinstance(keys, dict) or not keys:
        raise ValueError(f"{SLOT_DATA_FILE}: needs a non-empty \"keys\" object")
    for key, entry in keys.items():
        if entry.get("type") not in SLOT_DATA_TYPES or not isinstance(entry.get("dll"), bool):
            raise ValueError(f"{SLOT_DATA_FILE}: {key} needs a type ({', '.join(sorted(SLOT_DATA_TYPES))}) and dll true/false")
    return {key: entry["type"] for key, entry in keys.items()}


def render_py(locations: list[dict], items: list[dict], registry: dict, digest: str,
              regions: dict[str, int] | None = None, levels: dict[int, list[str]] | None = None,
              slot_data: dict[str, str] | None = None, packs: list[dict] | None = None) -> str:
    regions = regions or {"Commonwealth": 1}
    locs = []
    for r in locations:
        r = {**r, "logic": r.get("logic") or {"region": "Commonwealth", "requires": []}}
        level, glitchable = level_gate(r, regions)
        locs.append({"key": r["key"], "name": r["name"], "id": ap_id(registry, "locations", r["key"]),
                     "category": r["category"], "dlc": r.get("dlc", "base"), "exclusive_to": r.get("exclusive_to", []),
                     "other_factions": r.get("other_factions", []),
                     "goal_for": r.get("goal_for", []),
                     "tier": r.get("tier", 0),  # tier: place in a counted series, 0 if none
                     # logic: region (a place), level (the "Reached Level N" it waits for; 1 = none), glitchable
                     # (the glitch item may skip that level), requires (story gates; see rules.py)
                     "region": r["logic"]["region"], "level": level, "glitchable": glitchable,
                     "requires": [e for e in r["logic"].get("requires", []) if e != "no_level"]})
    # weight: relative chance when the apworld fills the pool with filler or traps; 0 = never picked at random.
    its = [{"key": r["key"], "name": r["name"], "id": ap_id(registry, "items", r["key"]),
            "dlc": r.get("dlc", "base"), "classification": r["classification"],
            "category": r.get("category", ""), "weight": r.get("weight", 0),
            "link": r.get("link", ""),  # link: the location this item stands for (collectibles)
            "copies": r.get("copies", {})} for r in items]  # copies: progressive items, {dlc: copies in the pool}
    lines = ["# GENERATED by tools/gen_tables.py from data/. Do not edit by hand.", "",
             f"DATA_HASH = {digest!r}", "",
             "# Region -> level (data/regions/regions.tsv)", f"REGIONS = {regions!r}", "",
             "# Level -> what \"Reached Level N\" needs besides the level below it (data/logic/levels.json)",
             f"LEVEL_ANCHORS = {levels or {}!r}", "",
             "# Requirements met automatically until their items exist (later in phase 6h)",
             f"PENDING_REQUIREMENTS = {sorted(PENDING_REQUIREMENTS)!r}", "",
             "# Slot data the apworld must send: key -> type (data/slot_data.json)",
             f"SLOT_DATA = {slot_data or {}!r}", "",
             "# Content packs (data/packs.json): goal = the Goals value that finishes it, available = may be chosen",
             "PACKS = ["]
    lines += [f"    {({k: p[k] for k in ('key', 'name', 'goal', 'faction_option', 'available')})!r},"
              for p in (packs or [])]
    lines += ["]", "", "LOCATIONS = ["]
    lines += [f"    {loc!r}," for loc in locs]
    lines += ["]", "", "ITEMS = ["]
    lines += [f"    {it!r}," for it in its]
    lines += ["]", ""]
    return "\n".join(lines)


def with_copies(items: list[dict], ranks: list[dict]) -> list[dict]:
    """Progressive perk items get "copies": {dlc: number of rank rows of that perk in that content pack}.
    The apworld puts one copy in the pool per rank of the packs in the seed (DLC adds ranks to some perks)."""
    progressive = {r["key"] for r in items if r["handler"]["kind"] == "progressive_perk"}
    for rank in ranks:
        if rank.get("perk") not in progressive:
            raise ValueError(f"{rank['key']}: perk {rank.get('perk')!r} is not a progressive_perk item")
    out = []
    for r in items:
        if r["key"] in progressive:
            numbers = sorted(x["rank"] for x in ranks if x["perk"] == r["key"])
            if numbers != list(range(1, len(numbers) + 1)):
                raise ValueError(f"{r['key']}: ranks must be 1..N without gaps, got {numbers}")
            copies: dict[str, int] = {}
            for x in ranks:
                if x["perk"] == r["key"]:
                    copies[x.get("dlc", "base")] = copies.get(x.get("dlc", "base"), 0) + 1
            r = {**r, "copies": copies}
        out.append(r)
    return out


def render_perk_slots(ranks: list[dict], packs: list[dict]) -> str:
    """One line per placeholder: the real rank it copies, the next placeholder of the same chain (the chart links
    ranks in a ring: the last rank's next is rank 1), the chain's length, and the real rank 1 whose animation
    (Interface/Components/VaultBoys/Perks/PerkClip_<rank 1 form ID>.swf) the placeholder shows. Gendered perks
    have two chains: game + real, and game.also[0] + real.female.

    target: the ESP the line's links and rank count go into. The base game's ranks form rings in
    FO4Archipelago.esp. A DLC that adds ranks gets a second set of lines for each perk it extends, with the
    whole chain (base and DLC ranks) and its own ESP as target; new = 1 marks that DLC's own ranks, whose
    placeholders are created in FO4Archipelago.esp switched off (Playable = False) and switched on by the DLC ESP."""
    lines = ["# GENERATED by tools/gen_tables.py from data/perks. Do not edit by hand.",
             "# slot_local_id, slot_edid, real_plugin, real_local_id, rank, real_edid, next_slot_local_id, "
             "chain_length, clip_local_id, target_esp, new (tab-separated)"]
    esp_of = {p["key"]: p["esp"] for p in packs}

    def chain_lines(chain: list[dict], target: str, own: str) -> None:
        sides = [("game", "real")]
        if chain[0]["real"].get("female"):
            sides.append(("also", "female"))
        for slot_side, real_side in sides:
            def slot_of(x):
                return x["game"] if slot_side == "game" else x["game"]["also"][0]

            def real_of(x):
                return x["real"] if real_side == "real" else x["real"]["female"]

            _, clip = split_form(chain[0]["perk"], real_of(chain[0])["form"], "real.form")
            for i, x in enumerate(chain):
                slot, real = slot_of(x), real_of(x)
                s_plugin, s_local = split_form(x["key"], slot["form"], "game.form")
                if s_plugin.lower() != "fo4archipelago.esp":
                    raise ValueError(f"{x['key']}: a slot placeholder must be in FO4Archipelago.esp")
                r_plugin, r_local = split_form(x["key"], real["form"], "real.form")
                _, n_local = split_form(x["key"], slot_of(chain[(i + 1) % len(chain)])["form"], "game.form")
                new = "1" if x.get("dlc", "base") == own and own != "base" else "0"
                fields = [f"{s_local:06X}", slot["edid"], r_plugin, f"{r_local:06X}", str(x["rank"]), real["edid"],
                          f"{n_local:06X}", str(len(chain)), f"{clip:06X}", target, new]
                lines.append(TAB.join(fields))

    by_perk: dict[str, list[dict]] = {}
    for x in ranks:
        by_perk.setdefault(x["perk"], []).append(x)
    for perk in sorted(by_perk):
        base = sorted((x for x in by_perk[perk] if x.get("dlc", "base") == "base"), key=lambda x: x["rank"])
        if base:
            chain_lines(base, esp_of["base"], "base")
    for pack in packs[1:]:  # each DLC's extended chains, after every base line
        for perk in sorted(by_perk):
            own = [x for x in by_perk[perk] if x.get("dlc") == pack["key"]]
            if not own:
                continue
            if not pack["esp"]:
                raise ValueError(f"{perk}: {pack['key']} adds perk ranks but has no ESP of its own")
            chain = sorted((x for x in by_perk[perk] if x.get("dlc", "base") in ("base", pack["key"])), key=lambda x: x["rank"])
            if [x["rank"] for x in chain] != list(range(1, len(chain) + 1)):
                raise ValueError(f"{perk}: ranks of base + {pack['key']} are not 1..{len(chain)}")
            chain_lines(chain, pack["esp"], pack["key"])
    return NEWLINE.join(lines) + NEWLINE


def render_placement_forms(locations: list[dict]) -> str:
    """One line per (location, form) pair: the export finds where each form sits in the world (a placed
    reference itself, or the placed references of a base form) so locations can be put in regions."""
    lines = ["# GENERATED by tools/gen_tables.py from data/. Do not edit by hand.",
             "# key, rule, plugin, local_id, edid (tab-separated)"]
    for row in sorted(locations, key=lambda r: r["key"]):
        for merged, game in trigger_variants(row):
            if merged["rule"]["kind"] in NO_FORM_RULES or not game.get("form"):
                continue
            plugin, local = split_form(row["key"], game["form"], "game.form")
            lines.append(TAB.join([row["key"], merged["rule"]["kind"], plugin, f"{local:06X}", game.get("edid", "")]))
    return NEWLINE.join(lines) + NEWLINE


def render_locks(areas: list[dict]) -> str:
    """One line per locked door: door plugin and local ID, lock level, key plugin and local ID, label."""
    lines = ["# GENERATED by tools/gen_tables.py from data/esp/locks.json. Do not edit by hand.",
             "# door_plugin, door_local_id, level, key_plugin, key_local_id, label (tab-separated)"]
    for area in areas:
        for lock in area["locks"]:
            where = f"{area['name']}: {lock.get('label', '')}"
            if lock["level"] not in LOCK_LEVELS:
                raise ValueError(f"{where}: lock level must be one of {sorted(LOCK_LEVELS)}")
            d_plugin, d_local = split_form(where, lock["door"], "door")
            k_plugin, k_local = split_form(where, lock["key"], "key")
            lines.append(TAB.join([d_plugin, f"{d_local:06X}", lock["level"], k_plugin, f"{k_local:06X}", lock.get("label", "")]))
    return NEWLINE.join(lines) + NEWLINE


def render_deathlink_cpp(text: str) -> str:
    """The cause file, embedded whole in the DLL as its built-in defaults (used when the installed copy is
    missing or broken). The DLL parses it with the same code as the installed file; tests/cpp checks that
    every entry is valid there (placeholder names, "when" values)."""
    doc = json.loads(text)
    causes = doc.get("causes") if isinstance(doc, dict) else None
    if not causes:
        raise ValueError(f"{DEATHLINK_FILE}: causes must be a non-empty list")
    for c in causes:
        body = c if isinstance(c, str) else c.get("text") if isinstance(c, dict) else None
        if not isinstance(body, str) or not body.strip():
            raise ValueError(f"{DEATHLINK_FILE}: every cause needs text, got {c!r}")
    if "{slotname} died." not in causes:
        raise ValueError(f"{DEATHLINK_FILE}: keep the plain fallback \"{{slotname}} died.\" in the list")
    # One raw string literal per line: MSVC limits a single literal to about 16 KB, adjacent ones are joined.
    lines = "\n".join(f'\t\tR"fo4ap({line}\n)fo4ap"' for line in text.splitlines())
    if ")fo4ap" in text:
        raise ValueError(f"{DEATHLINK_FILE}: the text )fo4ap would end the embedded string early")
    return f"""// GENERATED by tools/gen_tables.py from {DEATHLINK_FILE.as_posix()}. Do not edit by hand.
#pragma once

#include <string_view>

namespace generated
{{
	// The DeathLink cause file built into the DLL. Players edit the installed copy instead.
	inline constexpr std::string_view kDeathLinkJson =
{lines};
}}
"""


def render_mcm(base: dict, items: list[dict]) -> str:
    """The MCM config: the base with each {"generated": "companion_summon_buttons"} entry replaced by one
    Summon button per recruit_companion item, in data order. The button passes the item key to MCM_Summon."""
    buttons = []
    for row in items:
        if row.get("handler", {}).get("kind") != "recruit_companion":
            continue
        name = row["name"].removeprefix("Companion: ")
        buttons.append({"text": f"Summon {name}", "type": "button",
                        "help": f"Recruits {name} and brings them to you, if unlocked: their item arrived, or (soft "
                                f"companion mode) the game has made them available.",
                        "action": {"type": "CallFunction", "form": MCM_SHIM, "function": "MCM_Summon",
                                   "params": [row["key"]]}})
    if not buttons:
        raise ValueError(f"{MCM_BASE}: no recruit_companion items for the Summon buttons")

    def expand(content: list) -> list:
        out = []
        for entry in content:
            kind = entry.get("generated")
            if kind is None:
                out.append(entry)
            elif kind == "companion_summon_buttons":
                out.extend(buttons)
            else:
                raise ValueError(f"{MCM_BASE}: unknown generated entry {kind!r}")
        return out

    config = {k: v for k, v in base.items() if k != "_comment"}  # JSON has no comments; MCM gets none
    config["content"] = expand(config.get("content", []))
    config["pages"] = [{**page, "content": expand(page["content"])} for page in config.get("pages", [])]
    return json.dumps(config, indent=2) + NEWLINE


def render_all(root: Path) -> dict[Path, str]:
    locations, items, registry = load(root)
    ranks = datafiles.perk_rank_rows(root)
    packs = read_packs(json.loads((root / PACKS_FILE).read_text(encoding="utf-8")), registry)
    for what, rows in (("location", locations), ("item", items), ("perk rank", ranks)):
        for r in rows:
            check_pack(r, packs, what)
    check_goal_rows(locations, packs)
    check_unique(locations, "location")
    check_unique(items, "item")
    check_unique(ranks, "perk rank")
    items = with_copies(items, ranks)
    by_key = {r["key"]: r for r in locations}
    for r in items:
        check_link(r, by_key)
    for r in locations:
        check_triggers(r, set(by_key))
    regions, levels = read_regions(root), read_levels(root)
    item_names = {r["name"] for r in items}
    progression_names = {r["name"] for r in items if r.get("classification") == "progression"}
    for r in locations:
        if r.get("logic"):
            check_requires(r, set(by_key), item_names, progression_names)
            level_gate(r, regions)
    for level, tokens in levels.items():
        check_requires({"key": f"{LEVELS_FILE} level {level}", "logic": {"requires": tokens}}, set(by_key), item_names)
    pools = datafiles.spawn_pools(root)
    check_spawn_pools(items, pools)
    digest = data_hash(locations, items, registry)
    return {OUT_CPP: render_cpp(locations, registry, digest),
            OUT_ITEMS_CPP: render_items_cpp(items, registry, ranks),
            OUT_COUNTERS_CPP: render_counters_cpp(datafiles.counter_sources(root)),
            OUT_SPAWN_POOLS_CPP: render_spawn_pools_cpp(pools),
            OUT_KICKOUTS_CPP: render_kickouts_cpp(json.loads((root / KICKOUTS_FILE).read_text(encoding="utf-8"))["kickouts"]),
            OUT_PY: render_py(locations, items, registry, digest, regions, levels,
                              read_slot_data(json.loads((root / SLOT_DATA_FILE).read_text(encoding="utf-8"))), packs),
            OUT_PACKS_CPP: render_packs_cpp(packs),
            OUT_GOAL_RISKS_CPP: render_goal_risks_cpp(
                json.loads((root / GOAL_RISKS_FILE).read_text(encoding="utf-8"))["risks"], packs, set(by_key)),
            OUT_TRAP_BLOCKS_CPP: render_trap_blocks_cpp(
                json.loads((root / TRAP_BLOCKS_FILE).read_text(encoding="utf-8"))["blocks"], packs),
            OUT_PERK_SLOTS: render_perk_slots(ranks, packs),
            OUT_PLACEMENT_FORMS: render_placement_forms(locations),
            OUT_LOCKS: render_locks(json.loads((root / LOCKS_FILE).read_text(encoding="utf-8"))["areas"]),
            OUT_DEATHLINK_CPP: render_deathlink_cpp((root / DEATHLINK_FILE).read_text(encoding="utf-8")),
            OUT_MCM: render_mcm(json.loads((root / MCM_BASE).read_text(encoding="utf-8")), items)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="fail if an output is out of date")
    ap.add_argument("--root", type=Path, default=ROOT, help=argparse.SUPPRESS)
    args = ap.parse_args()

    stale = False
    for rel, text in render_all(args.root).items():
        out = args.root / rel
        current = out.read_text(encoding="utf-8") if out.exists() else None
        if current == text:
            continue
        if args.check:
            print(f"{rel} is stale; run python tools/gen_tables.py", file=sys.stderr)
            stale = True
        else:  # only touch files that change, so builds stay incremental
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(text, encoding="utf-8", newline="\n")
            print(f"wrote {rel}")
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main())
