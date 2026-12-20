"""Tests for tools/gen_tables.py. Run: python -m unittest discover -s tools/tests"""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import gen_tables as gt  # noqa: E402

TAB, NEWLINE = chr(9), chr(10)

REGISTRY = {"locations": {"mq.a": 1, "mq.b": 2, 'mq."q"': 3}, "items": {"filler.caps": 1, "bobblehead.luck": 2}}


def row(key, rule, form="Fallout4.esm:0x01ED86", name=None, **extra):
    return {"key": key, "name": name or key.title(), "kind": "location", "game": {"edid": "MQ101", "form": form},
            "rule": rule, "dlc": "base", "category": "main_quest", **extra}


class GenTablesTest(unittest.TestCase):
    def test_committed_outputs_are_current(self):
        # Regenerating from the committed data must give the committed files (no drift).
        for rel, text in gt.render_all(gt.ROOT).items():
            self.assertEqual((gt.ROOT / rel).read_text(encoding="utf-8"), text, f"{rel} is stale")

    def test_cpp_row_fields(self):
        text = gt.render_cpp([row("mq.a", {"kind": "quest_completed"}),
                              row("mq.b", {"kind": "quest_stage", "stage": 1100})], REGISTRY, "abc")
        self.assertIn('{ "mq.a", "Mq.A", 1, "quest_completed", "Fallout4.esm", 0x01ED86, "MQ101", -1, "base", "", 0x000000, 0, "", "", false },', text)
        self.assertIn('{ "mq.b", "Mq.B", 2, "quest_stage", "Fallout4.esm", 0x01ED86, "MQ101", 1100, "base", "", 0x000000, 0, "", "", false },', text)
        self.assertIn('kDataHash = "abc"', text)

    def test_py_tables(self):
        items = [{"key": "filler.caps", "name": "Caps", "kind": "item", "classification": "filler", "dlc": "base"}]
        text = gt.render_py([row("mq.a", {"kind": "quest_completed"}, exclusive_to=["railroad"], goal_for=["railroad"])],
                            items, REGISTRY, "abc")
        ns = {}
        exec(text, ns)  # the generated module must be valid Python
        self.assertEqual(ns["DATA_HASH"], "abc")
        self.assertEqual(ns["LOCATIONS"][0], {"key": "mq.a", "name": "Mq.A", "id": 1, "category": "main_quest", "dlc": "base",
                                              "exclusive_to": ["railroad"], "other_factions": [], "goal_for": ["railroad"], "tier": 0,
                                              "region": "Commonwealth", "level": 1, "glitchable": True, "requires": []})
        self.assertEqual(ns["ITEMS"][0]["id"], 1)
        self.assertEqual((ns["ITEMS"][0]["category"], ns["ITEMS"][0]["weight"]), ("", 0))

    def test_logic_level_gates(self):
        regions = {"Commonwealth": 1, "Boston": 10}
        boston = row("mq.a", {"kind": "quest_completed"})
        boston["logic"] = {"region": "Boston", "requires": []}
        self.assertEqual(gt.level_gate(boston, regions), (10, True))  # region level; the glitch item may skip it
        boston["logic"]["requires"] = ["no_level"]
        self.assertEqual(gt.level_gate(boston, regions), (1, False))
        level = row("mq.a", {"kind": "level_reached", "level": 25})
        level["logic"] = {"region": "Commonwealth", "requires": []}
        self.assertEqual(gt.level_gate(level, regions), (25, False))  # a hard limit: no glitch
        perk = {**level, "category": "perk_rank", "level": 18, "rule": {"kind": "perk_owned"}}
        self.assertEqual(gt.level_gate(perk, regions), (18, False))
        boston["logic"]["region"] = "Nowhere"
        with self.assertRaises(ValueError):
            gt.level_gate(boston, regions)

    def test_logic_requires_checked(self):
        r = row("mq.a", {"kind": "quest_completed"})
        ok = ["after:mq.b", "via:mq.b", "started:mq.b|kelloggs_key", "item:Caps", "companion:Piper", "recruit:Piper",
              "any_companion", "no_level", "perk:Locksmith:3"]
        names = {"Caps", "Companion: Piper", "Progressive Locksmith", "Progressive Hacker"}
        r["logic"] = {"region": "Commonwealth", "requires": ok}
        gt.check_requires(r, {"mq.a", "mq.b"}, names, {"Progressive Locksmith"})
        for bad in ("after:mq.zzz", "via:mq.zzz", "item:Nothing", "companion:Nobody", "wish", "maybe:x",
                    "no_level|kelloggs_key", "perk:Nothing:1", "perk:Locksmith", "perk:Locksmith:0",
                    "perk:Hacker:1"):  # the last: Hacker is not a progression item here
            r["logic"]["requires"] = [bad]
            with self.assertRaises(ValueError, msg=bad):
                gt.check_requires(r, {"mq.a", "mq.b"}, names, {"Progressive Locksmith"})

    def test_level_row_needs_no_form(self):
        text = gt.render_cpp([row("mq.a", {"kind": "level_reached", "level": 25}, form=None)], REGISTRY, "")
        self.assertIn('{ "mq.a", "Mq.A", 1, "level_reached", "", 0x000000, "MQ101", 25, "base", "", 0x000000, 0, "", "", false },', text)

    def test_also_forms_share_key_and_id(self):
        r = row("mq.a", {"kind": "item_acquired"})
        r["game"]["also"] = [{"edid": "Copy", "form": "Fallout4.esm:0x000ABC"}]
        lines = gt.render_cpp([r], REGISTRY, "").splitlines()
        self.assertIn('\t\t{ "mq.a", "Mq.A", 1, "item_acquired", "Fallout4.esm", 0x01ED86, "MQ101", -1, "base", "", 0x000000, 0, "", "", false },', lines)
        self.assertIn('\t\t{ "mq.a", "Mq.A", 1, "item_acquired", "Fallout4.esm", 0x000ABC, "Copy", -1, "base", "", 0x000000, 0, "", "", false },', lines)

    def test_quest_stage_done_stages_in_text(self):
        text = gt.render_cpp([row("mq.a", {"kind": "quest_stage_done", "stages": [500, 1100]})], REGISTRY, "")
        self.assertIn('"quest_stage_done", "Fallout4.esm", 0x01ED86, "MQ101", -1, "base", "", 0x000000, 0, "500|1100", "", false }', text)
        with self.assertRaises(ValueError):
            gt.render_cpp([row("mq.a", {"kind": "quest_stage_done"})], REGISTRY, "")

    def test_script_flag_script_and_variable_in_text(self):
        rule = {"kind": "script_flag", "script": "DLC02:SomeScript", "variable": "bDone"}
        text = gt.render_cpp([row("mq.a", rule)], REGISTRY, "")
        self.assertIn('"script_flag", "Fallout4.esm", 0x01ED86, "MQ101", -1, "base", "", 0x000000, 0, "DLC02:SomeScript|bDone", "", false }', text)
        for missing in ("script", "variable"):
            with self.assertRaises(ValueError):
                gt.render_cpp([row("mq.a", {k: v for k, v in rule.items() if k != missing})], REGISTRY, "")

    def test_counter_reached_names_a_known_counter(self):
        text = gt.render_cpp([row("mq.a", {"kind": "counter_reached", "count": 3, "counter": "radiant.minutemen"}, form=None)],
                             REGISTRY, "")
        self.assertIn('"counter_reached", "", 0x000000, "MQ101", 3, "base", "", 0x000000, 0, "radiant.minutemen", "", false }', text)
        with self.assertRaises(ValueError):
            gt.render_cpp([row("mq.a", {"kind": "counter_reached", "count": 3, "counter": "nope"}, form=None)], REGISTRY, "")

    def test_counter_sources_render(self):
        text = gt.render_counters_cpp([{"counter": "radiant.x", "quests": [
            {"edid": "BoSR01", "form": "Fallout4.esm:0x064EC7", "stages": [255]},
            {"edid": "InstR03NEW", "form": "Fallout4.esm:0x0EDCEF", "stages": [900, 1000]}]}])
        self.assertIn('{ "radiant.x", "Fallout4.esm", 0x064EC7, "BoSR01", "255" },', text)
        self.assertIn('{ "radiant.x", "Fallout4.esm", 0x0EDCEF, "InstR03NEW", "900|1000" },', text)

    def test_perk_owned_needs_a_form(self):
        text = gt.render_cpp([row("mq.a", {"kind": "perk_owned"}, form="Fallout4.esm:0x004A0A")], REGISTRY, "")
        self.assertIn('"perk_owned", "Fallout4.esm", 0x004A0A, "MQ101", -1,', text)
        with self.assertRaises(ValueError):
            gt.render_cpp([row("mq.a", {"kind": "perk_owned"}, form=None)], REGISTRY, "")

    def test_alternatives_add_rows_with_their_own_rule(self):
        r = row("location.w", {"kind": "marker_discovered"})
        r["alternatives"] = [{"rule": {"kind": "quest_stage", "stage": 1300},
                              "game": {"edid": "MS11", "form": "Fallout4.esm:0x022A02"}}]
        lines = gt.location_to_cpp(r, {"locations": {"location.w": 7}}).splitlines()
        self.assertEqual(len(lines), 2)
        self.assertIn('"quest_stage", "Fallout4.esm", 0x022A02, "MS11", 1300', lines[1])
        self.assertTrue(all(", 7, " in line for line in lines))

    def test_checks_count(self):
        r = row("ach.x", {"kind": "checks_count", "count": 2, "checks": ["ws.a", "ws.b", "ws.c"]}, form=None)
        text = gt.render_cpp([r], {"locations": {"ach.x": 5}}, "")
        self.assertIn('"checks_count", "", 0x000000, "MQ101", 2, "base", "", 0x000000, 0, "ws.a|ws.b|ws.c", "", false },', text)
        gt.check_triggers(r, {"ach.x", "ws.a", "ws.b", "ws.c"})
        with self.assertRaises(ValueError):  # a named check that is not a location
            gt.check_triggers(r, {"ach.x", "ws.a", "ws.b"})
        for bad in ({"count": 4}, {"count": 0}, {"checks": []}):  # count must fit the list
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                gt.render_cpp([row("ach.x", {**r["rule"], **bad}, form=None)], {"locations": {"ach.x": 5}}, "")

    def test_check_sent_and_unless_faction(self):
        banished = row("mq.banished", {"kind": "quest_completed"})
        r = row("mq.synth", {"kind": "quest_completed"})
        r["alternatives"] = [{"rule": {"kind": "check_sent", "check": "mq.banished", "unless_faction": ["institute"]}},
                             {"rule": {"kind": "quest_stage_done", "stages": [355], "unless_faction": ["brotherhood", "railroad"]},
                              "game": {"edid": "BoS200", "form": "Fallout4.esm:0x02BF20"}}]
        lines = gt.location_to_cpp(r, {"locations": {"mq.synth": 7}}).splitlines()
        self.assertTrue(lines[0].endswith('"", "", false },'))  # the row's own trigger: no condition
        self.assertIn('"check_sent", "", 0x000000, "", -1, "base", "", 0x000000, 0, "mq.banished", "institute", false },', lines[1])
        self.assertIn('"355", "brotherhood|railroad", false },', lines[2])
        gt.check_triggers(r, {"mq.banished", "mq.synth"})
        for bad in ("mq.nothing", "mq.synth"):  # unknown, or itself
            r["alternatives"][0]["rule"]["check"] = bad
            with self.assertRaises(ValueError):
                gt.check_triggers(r, {"mq.banished", "mq.synth"})
        with self.assertRaises(ValueError):  # check_sent needs a check
            gt.render_cpp([row("mq.a", {"kind": "check_sent"}, form=None)], REGISTRY, "")
        with self.assertRaises(ValueError):  # unknown faction
            gt.render_cpp([row("mq.a", {"kind": "quest_stage_done", "stages": [1], "unless_faction": ["enclave"]})], REGISTRY, "")
        with self.assertRaises(ValueError):  # a detector that does not apply it
            gt.render_cpp([row("mq.a", {"kind": "quest_completed", "unless_faction": ["institute"]})], REGISTRY, "")
        gt.render_cpp([banished], {"locations": {"mq.banished": 3}}, "")

    def test_unless_goal(self):
        r = row("vt.end", {"kind": "quest_stage_done", "stages": [600]}, dlc="vault_tec_workshop")
        r["alternatives"] = [{"rule": {"kind": "quest_stage_done", "stages": [9000], "unless_goal": True}, "game": r["game"]}]
        lines = gt.location_to_cpp(r, {"locations": {"vt.end": 7}}).splitlines()
        self.assertTrue(lines[0].endswith('"600", "", false },'))
        self.assertTrue(lines[1].endswith('"9000", "", true },'))
        with self.assertRaises(ValueError):  # a detector that does not apply it
            gt.render_cpp([row("mq.a", {"kind": "quest_completed", "unless_goal": True})], REGISTRY, "")

    def test_alternative_from_another_pack(self):
        r = row("location.a", {"kind": "marker_discovered"})
        stand_in = {"rule": {"kind": "marker_discovered"}, "game": {"form": "DLCCoast.esm:0x001234"}}
        with self.assertRaises(ValueError):  # must say which pack it belongs to
            gt.check_pack({**r, "alternatives": [stand_in]}, PACKS, "location")
        with self.assertRaises(ValueError):  # and name the right one
            gt.check_pack({**r, "alternatives": [{**stand_in, "dlc": "nuka_world"}]}, PACKS, "location")
        r["alternatives"] = [{**stand_in, "dlc": "far_harbor"}]
        gt.check_pack(r, PACKS, "location")
        lines = gt.location_to_cpp(r, {"locations": {"location.a": 7}}).splitlines()
        self.assertIn('"base"', lines[0])
        self.assertIn('"far_harbor"', lines[1])

    def test_after_gate(self):
        done = row("mq.a", {"kind": "marker_discovered", "after": {"quest": "Fallout4.esm:0x01ED86", "completed": True}})
        staged = row("mq.b", {"kind": "workshop_owned", "after": {"quest": "Fallout4.esm:0x01CC2A", "stage": 10}})
        text = gt.render_cpp([done, staged], REGISTRY, "")
        self.assertIn('"base", "Fallout4.esm", 0x01ED86, -1, "", "", false },', text)
        self.assertIn('"base", "Fallout4.esm", 0x01CC2A, 10, "", "", false },', text)
        for bad in ({"quest": "0x01"}, {"quest": "Fallout4.esm:0x01"},
                    {"quest": "Fallout4.esm:0x01", "completed": True, "stage": 5}):
            with self.assertRaises(ValueError):
                gt.render_cpp([row("mq.a", {"kind": "marker_discovered", "after": bad})], REGISTRY, "")
        # A detector that does not apply rule.after would fire the check too early: refused.
        with self.assertRaises(ValueError):
            gt.render_cpp([row("mq.a", {"kind": "quest_completed", "after": {"quest": "Fallout4.esm:0x01", "stage": 1}})], REGISTRY, "")

    def test_stat_threshold_row(self):
        r = row("mq.a", {"kind": "stat_threshold", "count": 300, "stats": ["Animals Killed", "Creatures Killed"]}, form=None)
        text = gt.render_cpp([r], REGISTRY, "")
        self.assertIn('"stat_threshold", "", 0x000000, "MQ101", 300, "base", "", 0x000000, 0, "Animals Killed|Creatures Killed", "", false },', text)
        for bad in ({"kind": "stat_threshold", "count": 5}, {"kind": "stat_threshold", "count": 5, "stats": ["Kills Of Doom"]}):
            with self.assertRaises(ValueError):
                gt.render_cpp([row("mq.a", bad, form=None)], REGISTRY, "")

    def test_category_from_file(self):
        import datafiles
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "data" / "achievements"
            folder.mkdir(parents=True)
            (folder / "x.json").write_text('{"category": "level_goal", "rows": ['
                                           '{"key": "a", "kind": "location"}, '
                                           '{"key": "b", "kind": "location", "category": "other"}]}')
            rows = datafiles.location_rows(Path(tmp))
        self.assertEqual([r["category"] for r in rows], ["level_goal", "other"])

    def test_rejects_bad_rows(self):
        with self.assertRaises(ValueError):
            gt.render_cpp([row("mq.a", {"kind": "no_such_detector"})], REGISTRY, "")
        with self.assertRaises(ValueError):
            gt.render_cpp([row("mq.a", {"kind": "quest_completed"}, form=None)], REGISTRY, "")
        with self.assertRaises(ValueError):
            gt.render_cpp([row("mq.a", {"kind": "quest_completed"}, category=None)], REGISTRY, "")
        with self.assertRaises(ValueError):
            gt.render_cpp([row("mq.zzz", {"kind": "quest_completed"})], REGISTRY, "")  # no AP ID
        with self.assertRaises(ValueError):
            gt.check_unique([row("mq.a", {}, name="X"), row("mq.b", {}, name="X")], "location")

    def test_unique_weapon_ammo(self):
        gun = {"key": "weapon.x", "handler": {"kind": "spawn_unique", "form": "Fallout4.esm:0x000001",
                                             "ammo": "Fallout4.esm:0x01F276", "ammo_count": 100}}
        self.assertEqual(gt.ammo_to_cpp([gun]), '\t\t{ "weapon.x", "Fallout4.esm", 0x01F276, 100 },')
        self.assertEqual(gt.ammo_to_cpp([{"key": "weapon.y", "handler": {"kind": "spawn_unique"}}]), "")
        for bad in ({**gun["handler"], "ammo_count": 0}, {**gun["handler"], "kind": "add_form"}):
            with self.assertRaises(ValueError):
                gt.ammo_to_cpp([{"key": "weapon.x", "handler": bad}])

    def test_item_rows(self):
        item = {"key": "filler.caps", "name": "Caps", "kind": "item", "classification": "filler", "dlc": "base", "weight": 5,
                "handler": {"kind": "add_form", "form": "Fallout4.esm:0x00000F", "count": 25}}
        text = gt.render_items_cpp([item], REGISTRY)
        self.assertIn('{ "filler.caps", "Caps", 1, "add_form", "Fallout4.esm", 0x00000F, 25, "base", "", "", 0x000000, "" },', text)
        for bad in ({"kind": "no_such_handler", "form": "Fallout4.esm:0x0F"},
                    {"kind": "add_form", "form": "0x0F"},
                    {"kind": "add_form", "form": "Fallout4.esm:0x0F", "count": 0}):
            with self.assertRaises(ValueError):
                gt.render_items_cpp([{**item, "handler": bad}], REGISTRY)
        self.assertIn('"Caps"', gt.render_items_cpp([{**item, "classification": "trap"}], REGISTRY))
        with self.assertRaises(ValueError):
            gt.render_items_cpp([{**item, "classification": "junk"}], REGISTRY)
        for bad_weight in (0, -1, 1.5):  # filler needs a positive whole weight
            with self.assertRaises(ValueError):
                gt.render_items_cpp([{**item, "weight": bad_weight}], REGISTRY)
        self.assertIn('"spawn_actor"', gt.render_items_cpp(
            [{**item, "classification": "trap", "handler": {"kind": "spawn_actor", "form": "Fallout4.esm:0x07533D"}}], REGISTRY))

    def test_collectible_rows(self):
        luck = {"key": "bobblehead.luck", "name": "Luck Bobblehead", "kind": "item", "classification": "useful",
                "link": "bobblehead.luck", "dlc": "base",
                "handler": {"kind": "collectible", "form": "Fallout4.esm:0x178B5A", "count": 1, "actor_value": "Luck"}}
        text = gt.render_items_cpp([luck], REGISTRY)
        self.assertIn('"collectible", "Fallout4.esm", 0x178B5A, 1, "base", "bobblehead.luck", "", 0x000000, "Luck" },', text)
        mag = {**luck, "handler": {"kind": "collectible", "form": "Fallout4.esm:0x178B5A", "count": 0,
                                   "perk": "Fallout4.esm:0x092A82"}}
        self.assertIn('0, "base", "bobblehead.luck", "Fallout4.esm", 0x092A82, "" },', gt.render_items_cpp([mag], REGISTRY))
        # A linked filler item needs no weight: it is placed once for its location.
        self.assertIn('"collectible"', gt.render_items_cpp([{**mag, "classification": "filler"}], REGISTRY))
        for bad in ({**luck, "link": ""},                                                       # no link
                    {**luck, "handler": {**luck["handler"], "perk": "Fallout4.esm:0x092A82"}},  # perk and stat
                    {**luck, "handler": {**luck["handler"], "actor_value": "Luk"}},             # not a SPECIAL
                    {**luck, "handler": {**luck["handler"], "count": -1}}):
            with self.assertRaises(ValueError):
                gt.render_items_cpp([bad], REGISTRY)

    def test_link_must_match_location_form(self):
        locs = {"bobblehead.luck": row("bobblehead.luck", {"kind": "item_acquired"}, form="Fallout4.esm:0x178B5A")}
        item = {"key": "bobblehead.luck", "link": "bobblehead.luck", "handler": {"form": "Fallout4.esm:0x178B5A"}}
        gt.check_link(item, locs)
        for bad in ({**item, "link": "bobblehead.none"}, {**item, "handler": {"form": "Fallout4.esm:0x000001"}}):
            with self.assertRaises(ValueError):
                gt.check_link(bad, locs)
        # A token stands in for the item: any form, but the link must still exist.
        token = {**item, "handler": {"kind": "token_item", "form": "FO4Archipelago.esp:0x00C001"}}
        gt.check_link(token, locs)
        with self.assertRaises(ValueError):
            gt.check_link({**token, "link": "bobblehead.none"}, locs)

    def test_spawn_pools(self):
        pools = [{"pool": "legendary", "spawns": [{"edid": "LCharRaiderLegendary", "form": "Fallout4.esm:0x184756"}]}]
        text = gt.render_spawn_pools_cpp(pools)
        self.assertIn('{ "legendary", "Fallout4.esm", 0x184756, "LCharRaiderLegendary", "", 0x000000, "", 1 },', text)
        keyed = [{**pools[0], "keyword": {"edid": "EncTypeLegendary", "form": "Fallout4.esm:0x1CF26C"}}]
        self.assertIn('0x184756, "LCharRaiderLegendary", "Fallout4.esm", 0x1CF26C, "EncTypeLegendary", 1 },',
                      gt.render_spawn_pools_cpp(keyed))
        late = [{"pool": "legendary", "spawns": [{**pools[0]["spawns"][0], "min_level": 20}]}]
        self.assertIn('"LCharRaiderLegendary", "", 0x000000, "", 20 },', gt.render_spawn_pools_cpp(late))
        for bad in (0, "20", 2.5):
            with self.assertRaises(ValueError):
                gt.render_spawn_pools_cpp([{"pool": "legendary", "spawns": [{**pools[0]["spawns"][0], "min_level": bad}]}])
        token = {"key": "filler.t", "handler": {"kind": "spawn_token", "form": "FO4Archipelago.esp:0x00C010", "pool": "legendary"}}
        gt.check_spawn_pools([token], pools)
        with self.assertRaises(ValueError):
            gt.check_spawn_pools([{**token, "handler": {**token["handler"], "pool": "nope"}}], pools)
        for bad in ([{"pool": "a", "spawns": []}], pools + pools):  # empty, defined twice
            with self.assertRaises(ValueError):
                gt.render_spawn_pools_cpp(bad)
        row = {"key": "filler.t", "name": "T", "kind": "item", "classification": "filler", "weight": 1,
               "handler": token["handler"]}
        self.assertIn('"spawn_token"', gt.render_items_cpp([row], {"items": {"filler.t": 1}}))
        with self.assertRaises(ValueError):  # no pool
            gt.render_items_cpp([{**row, "handler": {"kind": "spawn_token", "form": "FO4Archipelago.esp:0x00C010"}}],
                                {"items": {"filler.t": 1}})

    def test_legendary_pool_keeps_its_keyword(self):
        # The LChar*Legendary lists give normal enemies at low levels; without the keyword the token spawns them.
        pools = {p["pool"]: p for p in gt.datafiles.spawn_pools(gt.ROOT)}
        self.assertEqual(pools["legendary"]["keyword"]["edid"], "EncTypeLegendary")
        late = {s["edid"] for s in pools["legendary"]["spawns"] if s.get("min_level", 1) >= 20}
        self.assertEqual(late, {"LCharDeathclawLegendary", "LCharAssaultronLegendary", "LCharMrGutsyLegendary",
                                "LCharFeralGhoulGlowingOneLegendary"})  # Lucas: none of these before level 20

    def test_deathlink_causes(self):
        good = {"causes": ["{slotname} was killed by {killer}.", {"text": "{slotname} drowned.", "when": {"worldspace": "Nuka-World"}}, "{slotname} died."]}
        text = gt.render_deathlink_cpp(json.dumps(good, indent=2))
        self.assertIn('R"fo4ap(    "{slotname} was killed by {killer}.",\n)fo4ap"', text)
        bad = ({}, {"causes": []}, {"causes": ["{slotname} fell.", ""]}, {"causes": [{"when": {}}, "{slotname} died."]},
               {"causes": ["{slotname} fell."]}, {"causes": ["x )fo4ap", "{slotname} died."]})
        for doc in bad:  # missing, empty, an empty entry, an object without text, no plain fallback, the delimiter
            with self.assertRaises(ValueError):
                gt.render_deathlink_cpp(json.dumps(doc))

    def test_kickouts(self):
        row = {"key": "kickout.brotherhood", "option": "base_game_faction", "value": "brotherhood",
               "global": "Fallout4.esm:0x0C9B0C", "edid": "PlayerBoS_KickedOut", "message": "Gone."}
        self.assertIn('{ "kickout.brotherhood", "base_game_faction", "brotherhood", "Fallout4.esm", 0x0C9B0C, '
                      '"PlayerBoS_KickedOut", "Gone." },', gt.render_kickouts_cpp([row]))
        for bad in ({**row, "value": "enclave"}, {**row, "option": "goal"}, {**row, "message": ""}):
            with self.assertRaises(ValueError):
                gt.render_kickouts_cpp([bad])

    def test_kickout_data_covers_factions_that_can_kick(self):
        rows = json.loads((gt.ROOT / gt.KICKOUTS_FILE).read_text(encoding="utf-8"))["kickouts"]
        self.assertEqual({r["value"] for r in rows if r["option"] == "base_game_faction"},
                         {"brotherhood", "institute", "railroad"})  # the Minutemen never throw you out

    def test_mcm_summon_buttons(self):
        items = [{"key": "companion.piper", "name": "Companion: Piper", "handler": {"kind": "recruit_companion"}},
                 {"key": "filler.caps", "name": "Caps", "handler": {"kind": "add_form"}}]
        base = {"_comment": "x", "content": [], "pages": [
            {"pageDisplayName": "Companions", "content": [{"text": "a", "type": "text"},
                                                           {"generated": "companion_summon_buttons"}]}]}
        config = json.loads(gt.render_mcm(base, items))
        self.assertNotIn("_comment", config)
        content = config["pages"][0]["content"]
        self.assertEqual([e.get("text") for e in content], ["a", "Summon Piper"])
        self.assertEqual(content[1]["action"]["function"], "MCM_Summon")
        self.assertEqual(content[1]["action"]["params"], ["companion.piper"])
        with self.assertRaises(ValueError):  # no companions at all: the generator is looking at the wrong data
            gt.render_mcm(base, items[1:])
        with self.assertRaises(ValueError):
            gt.render_mcm({"content": [{"generated": "nope"}]}, items)

    def test_mcm_has_a_button_per_companion_item(self):
        config = json.loads((gt.ROOT / gt.OUT_MCM).read_text(encoding="utf-8"))
        params = [e["action"]["params"][0] for page in config["pages"] for e in page["content"]
                  if e.get("action", {}).get("function") == "MCM_Summon"]
        rows = [r for name in ("companions.json", "far_harbor_companions.json")  # base first, then each DLC's
                for r in json.loads((gt.ROOT / "data/items" / name).read_text(encoding="utf-8"))["rows"]]
        self.assertEqual(params, [r["key"] for r in rows])

    def test_progressive_copies_slots_and_rank_table(self):
        item = {"key": "perk.gunslinger", "name": "Progressive Gunslinger", "classification": "useful",
                "handler": {"kind": "progressive_perk", "form": "Fallout4.esm:0x04A09F"}}

        def rank(n, dlc="base"):
            return {"key": f"perk.gunslinger.{n}", "perk": "perk.gunslinger", "rank": n, "dlc": dlc,
                    "game": {"edid": f"FO4AP_Slot_Gunslinger{n}", "form": f"FO4Archipelago.esp:0x00B00{n}"},
                    "real": {"edid": f"Gunslinger0{n}", "form": f"Fallout4.esm:0x04A0{n:02X}"}}

        out = gt.with_copies([item], [rank(1), rank(2), rank(3, "far_harbor")])
        self.assertEqual(out[0]["copies"], {"base": 2, "far_harbor": 1})
        slots = gt.render_perk_slots([rank(2), rank(1), rank(3)], PACKS)
        # Sorted by rank; each slot names the next one, and the last wraps to rank 1 (the chart's ring).
        self.assertIn(TAB.join(["00B001", "FO4AP_Slot_Gunslinger1", "Fallout4.esm", "04A001", "1", "Gunslinger01", "00B002", "3", "04A001", "FO4Archipelago.esp", "0"]), slots)
        self.assertIn(TAB.join(["00B003", "FO4AP_Slot_Gunslinger3", "Fallout4.esm", "04A003", "3", "Gunslinger03", "00B001", "3", "04A001", "FO4Archipelago.esp", "0"]), slots)
        self.assertLess(slots.index("FO4AP_Slot_Gunslinger1"), slots.index("FO4AP_Slot_Gunslinger2"))
        table = gt.render_items_cpp([], REGISTRY, [rank(2), rank(1)])
        self.assertIn('{ "perk.gunslinger.1", "perk.gunslinger", 1, "Fallout4.esm", 0x04A001, "Gunslinger01", "", 0x000000, "base" },', table)
        with self.assertRaises(ValueError):  # a gap in the ranks
            gt.with_copies([item], [rank(1), rank(3)])
        with self.assertRaises(ValueError):  # a rank of an unknown perk
            gt.with_copies([item], [{**rank(1), "perk": "perk.none"}])
        with self.assertRaises(ValueError):  # placeholders live in our own ESP
            gt.render_perk_slots([{**rank(1), "game": {"edid": "X", "form": "Fallout4.esm:0x00B001"}}], PACKS)

    def test_dlc_ranks_get_a_chain_in_their_esp(self):
        def rank(n, dlc="base"):
            return {"key": f"perk.scrapper.{n}", "perk": "perk.scrapper", "rank": n, "dlc": dlc,
                    "game": {"edid": f"FO4AP_Slot_Scrapper{n}", "form": f"FO4Archipelago.esp:0x00B09{n}"},
                    "real": {"edid": f"Scrapper0{n}", "form": f"{'DLCCoast.esm' if dlc != 'base' else 'Fallout4.esm'}:0x0000{n}0"}}

        slots = gt.render_perk_slots([rank(1), rank(2), rank(3, "far_harbor")], PACKS).splitlines()
        fh = "FO4Archipelago - Far Harbor.esp"
        # The base ring stays as it is without the DLC: rank 2 wraps to rank 1, two ranks.
        self.assertIn(TAB.join(["00B092", "FO4AP_Slot_Scrapper2", "Fallout4.esm", "000020", "2", "Scrapper02", "00B091", "2", "000010", "FO4Archipelago.esp", "0"]), slots)
        # The DLC ESP's chain: rank 2 now leads to the DLC rank, which wraps to rank 1; three ranks; only rank 3 is new.
        self.assertIn(TAB.join(["00B092", "FO4AP_Slot_Scrapper2", "Fallout4.esm", "000020", "2", "Scrapper02", "00B093", "3", "000010", fh, "0"]), slots)
        self.assertIn(TAB.join(["00B093", "FO4AP_Slot_Scrapper3", "DLCCoast.esm", "000030", "3", "Scrapper03", "00B091", "3", "000010", fh, "1"]), slots)
        self.assertEqual(len(slots), 2 + 2 + 3)  # header, base ring, DLC chain
        with self.assertRaises(ValueError):  # a DLC rank that does not continue the base ranks
            gt.render_perk_slots([rank(1), {**rank(3, "far_harbor"), "rank": 4}], PACKS)

    def test_gendered_perk_has_two_chains(self):
        def rank(n):
            return {"key": f"perk.lady_killer.{n}", "perk": "perk.lady_killer", "rank": n, "dlc": "base",
                    "game": {"edid": f"FO4AP_Slot_LadyKiller{n}", "form": f"FO4Archipelago.esp:0x00B07{n * 2 - 2}",
                             "also": [{"edid": f"FO4AP_Slot_BlackWidow{n}", "form": f"FO4Archipelago.esp:0x00B07{n * 2 - 1}"}]},
                    "real": {"edid": f"LadyKiller0{n}", "form": f"Fallout4.esm:0x019AA{n}",
                             "female": {"edid": f"BlackWidow0{n}", "form": f"Fallout4.esm:0x04A0D{n}"}}}

        slots = gt.render_perk_slots([rank(1), rank(2)], PACKS)
        self.assertIn(TAB.join(["00B070", "FO4AP_Slot_LadyKiller1", "Fallout4.esm", "019AA1", "1", "LadyKiller01", "00B072", "2", "019AA1", "FO4Archipelago.esp", "0"]), slots)
        self.assertIn(TAB.join(["00B073", "FO4AP_Slot_BlackWidow2", "Fallout4.esm", "04A0D2", "2", "BlackWidow02", "00B071", "2", "04A0D1", "FO4Archipelago.esp", "0"]), slots)
        table = gt.render_items_cpp([], REGISTRY, [rank(1)])
        self.assertIn('"LadyKiller01", "Fallout4.esm", 0x04A0D1, "base" },', table)

    def test_escaping(self):
        text = gt.render_cpp([row('mq."q"', {"kind": "quest_completed"})], REGISTRY, "")
        self.assertIn(r'"mq.\"q\""', text)



def pack(key, goal=None, faction_option=None, masters=None, esp=None, available=True):
    return {"key": key, "name": key.title(), "goal": goal, "faction_option": faction_option,
            "masters": masters or [f"{key}.esm"], "esp": esp, "available": available}


PACKS = [pack("base", "Base Game", "base_game_faction", ["Fallout4.esm"], "FO4Archipelago.esp"),
         pack("far_harbor", "Far Harbor", masters=["DLCCoast.esm"], esp="FO4Archipelago - Far Harbor.esp"),
         pack("nuka_world", "Nuka-World", "nuka_world_faction", ["DLCNukaWorld.esm"], available=False)]


class PacksTest(unittest.TestCase):
    def test_committed_packs_match_id_blocks(self):
        registry = json.loads((gt.ROOT / "data/ids.json").read_text(encoding="utf-8"))
        packs = gt.read_packs(json.loads((gt.ROOT / gt.PACKS_FILE).read_text(encoding="utf-8")), registry)
        self.assertEqual([p["key"] for p in packs][0], "base")
        with self.assertRaises(ValueError):  # a pack without an ID block
            gt.read_packs({"packs": packs + [pack("new_dlc")]}, registry)
        with self.assertRaises(ValueError):  # base must come first
            gt.read_packs({"packs": packs[1:] + packs[:1]}, registry)

    def test_form_plugins(self):
        r = {"game": {"form": "DLCCoast.esm:0x00ABCD"}, "handler": {"plugin": "Fallout4.esm", "note": "x:0x1"},
             "alternatives": [{"game": {"form": "FO4Archipelago.esp:0x000F99"}}]}
        self.assertEqual(gt.form_plugins(r), {"DLCCoast.esm", "Fallout4.esm", "FO4Archipelago.esp"})

    def test_rows_use_their_own_pack(self):
        gt.check_pack(row("fh.a", {"kind": "quest_completed"}, form="DLCCoast.esm:0x001234", dlc="far_harbor"), PACKS, "location")
        gt.check_pack(row("fh.b", {"kind": "quest_completed"}, dlc="far_harbor"), PACKS, "location")  # base forms are fine
        gt.check_pack(row("fh.c", {"kind": "quest_completed"}, form="FO4Archipelago - Far Harbor.esp:0x000800",
                          dlc="far_harbor"), PACKS, "location")
        with self.assertRaises(ValueError):  # a base row that needs Far Harbor
            gt.check_pack(row("mq.x", {"kind": "quest_completed"}, form="dlccoast.esm:0x001234"), PACKS, "location")
        with self.assertRaises(ValueError):  # another DLC's form
            gt.check_pack(row("fh.d", {"kind": "quest_completed"}, form="DLCNukaWorld.esm:0x001234", dlc="far_harbor"),
                          PACKS, "location")
        with self.assertRaises(ValueError):
            gt.check_pack(row("x.e", {"kind": "quest_completed"}, dlc="no_such_pack"), PACKS, "location")

    def test_goal_rows(self):
        base = [row("mq.end", {"kind": "quest_completed"}, goal_for=["brotherhood", "institute", "railroad", "minutemen"])]
        fh_end = row("fh.end", {"kind": "quest_completed"}, dlc="far_harbor", goal_for=["all"])
        gt.check_goal_rows(base + [fh_end], PACKS)
        with self.assertRaises(ValueError):  # Far Harbor is available and has a goal, but no goal row
            gt.check_goal_rows(base, PACKS)
        with self.assertRaises(ValueError):  # base needs a row for every faction
            gt.check_goal_rows([row("mq.end", {"kind": "quest_completed"}, goal_for=["brotherhood"]), fh_end], PACKS)
        with self.assertRaises(ValueError):  # Far Harbor has no faction option
            gt.check_goal_rows(base + [{**fh_end, "goal_for": ["harbor"]}], PACKS)
        # Nuka-World is not available yet, so it needs no goal row; its rows may name its own factions
        gt.check_goal_rows(base + [fh_end, row("nw.end", {"kind": "quest_completed"}, dlc="nuka_world", goal_for=["raiders"])], PACKS)

    def test_outputs(self):
        cpp = gt.render_packs_cpp(PACKS)
        self.assertIn('{ "far_harbor", "Far_Harbor", "DLCCoast.esm" },', cpp)
        py = gt.render_py([], [], {"locations": {}, "items": {}}, "abc", packs=PACKS)
        self.assertIn("'key': 'nuka_world'", py)
        self.assertNotIn("masters", py)


class GoalRisksTest(unittest.TestCase):
    RISK = {"key": "risk.x", "goal": "Far Harbor", "quest": "DLCCoast.esm:0x013F39", "edid": "Q", "stages": [500],
            "unless_check": "fh.end", "message": "M"}

    def test_render(self):
        cpp = gt.render_goal_risks_cpp([self.RISK], PACKS, {"fh.end"})
        self.assertIn('{ "risk.x", "Far Harbor", "DLCCoast.esm", 0x013F39, "Q", "500", "fh.end", "", "", 0x000000, 0, "M" },', cpp)

    def test_optional_conditions(self):
        risk = {**self.RISK, "goal_check": "fh.end", "unless_quest": {"form": "DLCCoast.esm:0x001B43", "stage": 850}}
        cpp = gt.render_goal_risks_cpp([risk], PACKS, {"fh.end"})
        self.assertIn('"fh.end", "fh.end", "DLCCoast.esm", 0x001B43, 850, "M" },', cpp)

    def test_errors(self):
        for bad in ({"goal": "Nope"}, {"unless_check": "no.such"}, {"stages": []}, {"goal_check": "no.such"},
                    {"quest": "DLCNukaWorld.esm:0x000001"}):  # another DLC's quest
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                gt.render_goal_risks_cpp([{**self.RISK, **bad}], PACKS, {"fh.end"})



class TrapBlockTest(unittest.TestCase):
    BLOCK = {"key": "dimas_memories", "kind": "worldspace", "forms": ["DLCCoast.esm:0x004EA4"],
             "reason": "in DiMA's memories", "dlc": "far_harbor"}

    def test_render_one_row_per_form(self):
        cpp = gt.render_trap_blocks_cpp([self.BLOCK, {"key": "v", "kind": "interior_location", "reason": "R",
                                                      "forms": ["Fallout4.esm:0x01F3FE", "Fallout4.esm:0x01F400"]}], PACKS)
        self.assertIn('{ "dimas_memories", TrapBlockKind::kWorldspace, "DLCCoast.esm", 0x004EA4, "in DiMA\'s memories" },', cpp)
        self.assertIn('{ "v", TrapBlockKind::kInteriorLocation, "Fallout4.esm", 0x01F400, "R" },', cpp)
        self.assertIn("std::array<TrapBlockRow, 3>", cpp)

    def test_errors(self):
        for bad in ({"kind": "nope"}, {"forms": []}, {"reason": ""},
                    {"dlc": "base"}):  # a base row may not name Far Harbor's forms
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                gt.render_trap_blocks_cpp([{**self.BLOCK, **bad}], PACKS)


if __name__ == "__main__":
    unittest.main()
