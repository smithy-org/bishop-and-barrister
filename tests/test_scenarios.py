"""Tests for scripts/scenarios.py: official rulings exported as test scenarios (judge.py scenarios).

The command-line tests build a temporary record from fixture rulings, a fixture Comprehensive Rules file and a
fixture card-names file, with BISHOP_AND_BARRISTER_OFFLINE set, so nothing touches the network. The unit tests
call the parse directly.

    python -m unittest discover -s tests
"""

import gzip
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "plugin" / "skills" / "bishop-and-barrister" / "scripts"
JUDGE = SCRIPTS / "judge.py"
sys.path.insert(0, str(SCRIPTS))
import scenarios  # noqa: E402

CR = """Magic: The Gathering Comprehensive Rules

These rules are effective as of September 25, 2026.

Contents
100. General

100. General

100.1. These Magic rules apply to any Magic game with two or more players.

305. Lands

305.1. A player who has priority may play a land card from their hand.

613. Interaction of Continuous Effects

613.8. Within a layer or sublayer, determining which order effects are applied in is sometimes done using a dependency system.

701. Keyword Actions

701.17. Mill

701.17a For a player to mill a number of cards, that player puts that many cards from the top of their library into their graveyard.

702. Keyword Abilities

702.17. Reach

702.17a Reach is a static ability.

702.19. Trample

702.19a Trample is a static ability that modifies the rules for assigning an attacking creature's combat damage.

702.19b The controller of an attacking creature with trample first assigns damage to the creature(s) blocking it.

704. State-Based Actions

704.1. State-based actions are game actions that happen automatically whenever certain conditions are met.

Glossary

Basic Land Type
One of the subtypes Plains, Island, Swamp, Mountain, and Forest. See rule 305.

Dependency
A relationship between continuous effects. See rule 613.8.

State-Based Actions
Game actions that happen automatically whenever certain conditions are met. See rule 704.

Trample
A keyword ability that modifies how a creature assigns combat damage. See rule 702.19, "Trample."

Credits
"""

CARDS = [
    {"oracle_id": "u", "name": "Urborg, Tomb of Yawgmoth", "layout": "normal", "set_type": "expansion", "games": ["paper"], "keywords": []},
    {"oracle_id": "b", "name": "Blood Moon", "layout": "normal", "set_type": "expansion", "games": ["paper"], "keywords": []},
    {"oracle_id": "t", "name": "Colossal Beast", "layout": "normal", "set_type": "expansion", "games": ["paper"], "keywords": ["Trample"]},
    {"oracle_id": "p", "name": "Plain Bear", "layout": "normal", "set_type": "core", "games": ["paper"], "keywords": []},
    {"oracle_id": "l", "name": "Library", "layout": "normal", "set_type": "expansion", "games": ["paper"], "keywords": []},
    {"oracle_id": "f", "name": "Fire // Ice", "layout": "split", "set_type": "expansion", "games": ["paper"], "keywords": [],
     "card_faces": [{"name": "Fire"}, {"name": "Ice"}]},
    {"oracle_id": "g", "name": "Goblin Token", "layout": "token", "set_type": "token", "games": ["paper"], "keywords": []},
    {"oracle_id": "d", "name": "Digital Duelist", "layout": "normal", "set_type": "alchemy", "games": ["arena"], "keywords": []},
]

URBORG = "If an effect such as Blood Moon sets Urborg, Tomb of Yawgmoth to a basic land type, it won't turn lands into Swamps."
OFFICIAL = [
    {"oracle_id": "u", "source": "wotc", "published_at": "2021-03-19", "comment": URBORG},
    {"oracle_id": "p", "source": "wotc", "published_at": "2020-01-01", "comment": "If Plain Bear gains trample, it assigns excess damage to the player."},
    {"oracle_id": "t", "source": "wotc", "published_at": "2020-01-01", "comment": "Colossal Beast's trample works as usual."},
    {"oracle_id": "p", "source": "wotc", "published_at": "2020-01-02", "comment": "Cards in your Library aren't affected by Plain Bear."},
    {"oracle_id": "b", "source": "wotc", "published_at": "2020-08-07", "comment": "Blood Moon doesn't affect basic lands. It also doesn't change names."},
    {"oracle_id": "b", "source": "wotc", "published_at": "2020-08-08", "comment": "Blood Moon still applies even if it entered after the land."},
    {"oracle_id": "t", "source": "wotc", "published_at": "2020-01-03", "comment": "The damage is assigned as rule 702.19b says if Colossal Beast is blocked."},
    {"oracle_id": "p", "source": "wotc", "published_at": "2020-01-04", "comment": "State-based actions check Plain Bear's toughness. Goblin Token and Digital Duelist don't matter."},
    {"oracle_id": "t", "source": "scryfall", "published_at": "2020-01-05", "comment": "Scryfall's own note about Blood Moon."},
]


class ScenariosCliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.home = root / "home"
        (root / "cr.txt").write_text(CR, encoding="utf-8")
        bulk = root / "rulings.jsonl.gz"
        bulk.write_bytes(gzip.compress("\n".join(json.dumps({"object": "ruling", **r}) for r in OFFICIAL).encode("utf-8")))
        self.cards = root / "oracle-cards.json"
        self.cards.write_text(json.dumps(CARDS), encoding="utf-8")
        self.env = {**os.environ, "BISHOP_AND_BARRISTER_HOME": str(self.home), "BISHOP_AND_BARRISTER_CR": str(root / "cr.txt"),
                    "BISHOP_AND_BARRISTER_OFFLINE": "1", "BISHOP_AND_BARRISTER_AUTO_SYNC": "0"}
        self.run_ok("build", "--rulings-file", str(bulk))
        self.all = self.export("--cards-file", str(self.cards))

    def tearDown(self):
        self.tmp.cleanup()

    def run_judge(self, *args):
        return subprocess.run([sys.executable, str(JUDGE), *args], capture_output=True, text=True, encoding="utf-8", env=self.env)

    def run_ok(self, *args):
        result = self.run_judge(*args)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        return result.stdout

    def export(self, *args):
        return [json.loads(line) for line in self.run_ok("scenarios", *args).splitlines()]

    def by_text(self, start):
        return next(s for s in self.all if s["ruling"]["text"].startswith(start))

    def test_only_wizards_rulings_become_scenarios(self):
        self.assertEqual(len(self.all), 8)
        self.assertTrue(all(s["ruling"]["source"] == "wotc" and s["ruling"]["level"] == 1 for s in self.all))

    def test_kinds(self):
        self.assertEqual(self.by_text("If an effect such as Blood Moon")["kind"], "interaction")
        self.assertEqual(self.by_text("If Plain Bear gains trample")["kind"], "mechanic")
        self.assertEqual(self.by_text("Colossal Beast's trample")["kind"], "clarification")  # its own keyword
        vague = self.by_text("Cards in your Library")
        self.assertEqual(vague["kind"], "vague")
        self.assertEqual(vague["confidence"], "low")
        self.assertTrue(vague["cards"][1]["ambiguous"])

    def test_interaction_scenario_in_full(self):
        s = self.by_text("If an effect such as Blood Moon")
        self.assertEqual([(c["name"], c["oracle_id"], c["role"]) for c in s["cards"]],
                         [("Urborg, Tomb of Yawgmoth", "u", "subject"), ("Blood Moon", "b", "named")])
        self.assertEqual(s["confidence"], "high")
        (case,) = s["cases"]
        self.assertEqual(case["method"], "if")
        # The comma inside the card's name doesn't end the condition.
        self.assertEqual(case["situation"]["text"], "an effect such as Blood Moon sets Urborg, Tomb of Yawgmoth to a basic land type")
        self.assertEqual(case["expected_outcome"], {"text": "it won't turn lands into Swamps", "written_by": "parser", "verbatim": True})
        self.assertEqual(s["ruling"]["text"], URBORG)
        self.assertEqual(s["ruling"]["text_sha256"], hashlib.sha256(URBORG.encode("utf-8")).hexdigest())
        self.assertIn({"ref": "305", "basis": "inferred", "via": "basic land type"}, s["rules"])
        key = f"2021-03-19|u|b|{s['ruling']['text_sha256']}"
        self.assertEqual(s["id"], "scn-" + hashlib.sha256(key.encode("utf-8")).hexdigest()[:16])

    def test_every_parsed_field_is_verbatim(self):
        for s in self.all:
            for case in s["cases"]:
                for field in ("situation", "expected_outcome"):
                    if case[field]["text"] is not None:
                        self.assertTrue(case[field]["verbatim"])
                        self.assertIn(case[field]["text"], s["ruling"]["text"])

    def test_statement_sentences_join_and_leave_the_situation_empty(self):
        (case,) = self.by_text("Blood Moon doesn't affect")["cases"]
        self.assertEqual(case["method"], "statement")
        self.assertEqual(case["situation"], {"text": None, "written_by": None, "verbatim": False})
        self.assertEqual(case["expected_outcome"]["text"], "Blood Moon doesn't affect basic lands. It also doesn't change names")
        self.assertEqual(self.by_text("Blood Moon doesn't affect")["confidence"], "medium")

    def test_trailing_conditions_and_stated_rules(self):
        (case,) = self.by_text("Blood Moon still applies")["cases"]
        self.assertEqual((case["method"], case["situation"]["text"], case["expected_outcome"]["text"]),
                         ("even-if", "it entered after the land", "Blood Moon still applies"))
        s = self.by_text("The damage is assigned")
        self.assertEqual(s["cases"][0]["method"], "trailing-if")
        self.assertEqual(s["rules"][0], {"ref": "702.19b", "basis": "stated", "via": "rule 702.19b"})

    def test_mechanics_and_glossary_rules(self):
        s = self.by_text("If Plain Bear gains trample")
        self.assertEqual(s["mechanics"], [{"name": "Trample", "rule": "702.19", "kind": "keyword ability", "on_card": False}])
        self.assertEqual(s["rules"], [{"ref": "702.19", "basis": "inferred", "via": "trample"}])
        s = self.by_text("State-based actions")
        self.assertEqual(s["rules"], [{"ref": "704", "basis": "inferred", "via": "state-based actions"}])
        self.assertEqual(len(s["cards"]), 1)  # tokens and digital-only cards are never matched

    def test_ordered_and_deterministic(self):
        names = [(s["cards"][0]["name"].casefold(), s["ruling"]["published"], s["id"]) for s in self.all]
        self.assertEqual(names, sorted(names))
        self.assertEqual(self.run_ok("scenarios"), self.run_ok("scenarios"))

    def test_the_names_are_kept_in_the_record(self):
        manifest = json.loads((self.home / "sources" / "manifest.json").read_text(encoding="utf-8"))
        self.assertTrue((self.home / "objects" / manifest["scryfall_cards"]).exists())
        self.assertEqual(len(self.export()), 8)  # offline, without --cards-file

    def test_offline_without_names_stops(self):
        other = {**self.env, "BISHOP_AND_BARRISTER_HOME": str(Path(self.tmp.name) / "empty")}
        subprocess.run([sys.executable, str(JUDGE), "build", "--rulings-file", str(Path(self.tmp.name) / "rulings.jsonl.gz")],
                       capture_output=True, env=other, check=True)
        result = subprocess.run([sys.executable, str(JUDGE), "scenarios"], capture_output=True, text=True, encoding="utf-8", env=other)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("--cards-file", result.stderr)

    def test_filters(self):
        moon = self.export("--card", "[[Blood Moon]]")
        self.assertEqual(len(moon), 3)  # its own two, and Urborg's naming it
        self.assertEqual({s["kind"] for s in self.export("--kind", "interaction", "--kind", "mechanic")}, {"interaction", "mechanic"})
        self.assertTrue(all(any(c["situation"]["text"] is None for c in s["cases"]) for s in self.export("--needs", "situation")))
        self.assertEqual(len(self.export("--limit", "2")), 2)
        result = self.run_judge("scenarios", "--card", "No Such Card")
        self.assertNotEqual(result.returncode, 0)
        result = self.run_judge("scenarios", "--card", "Plain Bear", "--kind", "interaction")
        self.assertEqual(result.returncode, 1)

    def test_formats_and_stats(self):
        data = json.loads(self.run_ok("scenarios", "--format", "json"))
        self.assertEqual(data, self.all)
        text = self.run_ok("scenarios", "--format", "text", "--card", "Urborg, Tomb of Yawgmoth")
        self.assertIn("interaction, high confidence: Urborg, Tomb of Yawgmoth, Blood Moon", text)
        self.assertIn("Rules (inferred, not official): 305", text)
        stats = json.loads(self.run_ok("scenarios", "--stats"))
        self.assertEqual(stats["scenarios"], 8)
        self.assertEqual(stats["by_kind"], {"interaction": 1, "mechanic": 1, "clarification": 5, "vague": 1})

    def test_annotations_fill_only_empty_fields_and_are_marked(self):
        target = self.by_text("Blood Moon doesn't affect")
        urborg = self.by_text("If an effect such as Blood Moon")
        sha = target["ruling"]["text_sha256"]
        notes = [
            {"id": target["id"], "text_sha256": sha, "situation": "Plain Bear and Blood Moon are out"},  # a card it doesn't name
            {"id": target["id"], "text_sha256": sha, "situation": "three lands are out"},  # a number it doesn't have
            {"id": target["id"], "text_sha256": "0" * 64, "situation": "anything"},  # older text
            {"id": urborg["id"], "text_sha256": urborg["ruling"]["text_sha256"], "expected_outcome": "lands become Swamps"},
            {"id": "scn-nope", "text_sha256": sha, "situation": "x"},
            {"id": target["id"], "text_sha256": sha, "case": 5, "situation": "x"},
            {"id": target["id"], "text_sha256": sha},
            {"id": target["id"], "text_sha256": sha, "case": 0, "situation": "Blood Moon is on the battlefield"},
            {"id": target["id"], "text_sha256": sha, "situation": "Blood Moon is out"},
        ]
        path = Path(self.tmp.name) / "notes.jsonl"
        path.write_text("\n".join(json.dumps(n) for n in notes), encoding="utf-8")
        result = self.run_judge("scenarios", "--annotations", str(path), "--card", "Blood Moon")
        self.assertEqual(result.returncode, 0, result.stderr)
        filled = next(json.loads(line) for line in result.stdout.splitlines() if target["id"] in line)
        self.assertEqual(filled["cases"][0]["situation"], {"text": "Blood Moon is on the battlefield", "written_by": "model", "verbatim": False})
        for why in ("names Plain Bear", "has three", "text_sha256 differs", "never replaces", "no scenario", "no case 5", "fills no field",
                    "already filled by an earlier annotation"):
            self.assertIn(why, result.stderr)
        self.assertNotIn("Blood Moon is on the battlefield", (self.home / "sources" / "manifest.json").read_text(encoding="utf-8"))


class ParseTest(unittest.TestCase):
    def cases(self, text, spans=()):
        return [(c["method"], text[c["situation"][0]:c["situation"][1]] if c["situation"] else None,
                 text[c["outcome"][0]:c["outcome"][1]]) for c in scenarios.parse_cases(text, list(spans))]

    def test_connective_before_the_condition(self):
        text = "For example, if you control two, you win."
        self.assertEqual(self.cases(text), [("if", "you control two", "you win")])

    def test_list_in_the_condition(self):
        text = "If you control a Swamp, an Island, and a Forest, you win."
        self.assertEqual(self.cases(text), [("if", "you control a Swamp, an Island, and a Forest", "you win")])

    def test_quoted_comma_ends_the_condition(self):
        text = 'If you cast a card "without paying its mana cost," you can\'t pay alternative costs.'
        spans = scenarios.protected(text, [])
        self.assertEqual(self.cases(text, spans), [("if", 'you cast a card "without paying its mana cost,"', "you can't pay alternative costs")])

    def test_full_stop_inside_a_quotation_ends_the_sentence(self):
        text = 'It refers to "the exiled card." When this happens, it gets two answers.'
        spans = scenarios.protected(text, [])
        self.assertEqual(self.cases(text, spans), [("statement", None, 'It refers to "the exiled card."'),
                                                   ("when", "this happens", "it gets two answers")])

    def test_second_condition_in_one_sentence(self):
        text = "If it loses its abilities, it is exiled, and if it would leave, it is exiled instead."
        self.assertEqual(self.cases(text), [("if", "it loses its abilities", "it is exiled"),
                                            ("if", "it would leave", "it is exiled instead")])
        text = "This doesn't grant haste, so if it becomes a creature, it can't attack."
        self.assertEqual(self.cases(text), [("statement", None, "This doesn't grant haste"),
                                            ("if", "it becomes a creature", "it can't attack")])

    def test_aside_after_if_and_then(self):
        self.assertEqual(self.cases("If, for example, you target it, nothing happens."), [("if", "you target it", "nothing happens")])
        self.assertEqual(self.cases("If X is 2, then its mana value is 4."), [("if", "X is 2", "its mana value is 4")])

    def test_an_if_that_asks_is_no_condition(self):
        self.assertEqual(self.cases("Check if any player has a card."), [("statement", None, "Check if any player has a card")])
        self.assertEqual(self.cases("Use it to determine if you can."), [("statement", None, "Use it to determine if you can")])
        self.assertEqual(self.cases("It works only if you pay."), [("only-if", "you pay", "It works")])

    def test_sentences_skip_abbreviations_and_conditions_without_comma(self):
        self.assertEqual(len(scenarios.sentences("Pay costs, e.g. mana. Then draw.", [])), 2)
        self.assertEqual(self.cases("If it dies then nothing."), [("statement", None, "If it dies then nothing")])

    def test_after_a_trailing_case_a_statement_is_its_own(self):
        self.assertEqual(self.cases("It works if you pay. It stays."), [("trailing-if", "you pay", "It works"), ("statement", None, "It stays")])


class HelpersTest(unittest.TestCase):
    def test_compact_cards_and_nameable(self):
        cards = {c["oracle_id"]: c for c in scenarios.compact_cards([*CARDS, {"name": "No id"}])}
        self.assertEqual(set(cards), {"u", "b", "t", "p", "l", "f", "g", "d"})
        self.assertEqual(cards["f"]["faces"], ["Fire", "Ice"])
        self.assertTrue(scenarios.nameable(cards["u"]))
        self.assertFalse(scenarios.nameable(cards["g"]))  # a token
        self.assertFalse(scenarios.nameable(cards["d"]))  # digital only
        self.assertFalse(scenarios.nameable({"name": "A-Thing", "layout": "normal"}))

    def test_read_bulk_and_pack(self):
        rows = [{"a": 1}, {"a": 2}]
        self.assertEqual(scenarios.read_bulk(json.dumps(rows).encode()), rows)
        self.assertEqual(scenarios.read_bulk(gzip.compress(b'{"a": 1}\n{"a": 2}\n')), rows)
        self.assertEqual(scenarios.pack(rows), scenarios.pack(rows))  # no timestamp in the gzip

    def test_names_ambiguity(self):
        cards = scenarios.compact_cards(CARDS + [{"oracle_id": "h", "name": "Two-Headed Giant", "layout": "normal",
                                                  "set_type": "expansion", "games": ["paper"]}])
        names = scenarios.Names(cards, {"library"}, {"two-headed giant variant"})
        found = {m["name"]: m["ambiguous"] for m in names.find("Put Blood Moon, Fire, Library and Two-Headed Giant here.")}
        self.assertEqual(found, {"Blood Moon": False, "Fire": True, "Library": True, "Two-Headed Giant": True})
        self.assertEqual(names.find("Library cards are fine."), [])  # one word opening a sentence
        self.assertEqual(names.find("Goblin Token and Island."), [])  # tokens and basic land names
        self.assertEqual(names.lookup["goblin token"], "g")  # --card still finds any card

    def test_self_names(self):
        card = {"name": "Urborg, Tomb of Yawgmoth", "faces": []}
        self.assertEqual(scenarios.self_names(card), {"Urborg, Tomb of Yawgmoth", "Urborg"})
        self.assertEqual(scenarios.self_names({"name": "Fire // Ice", "faces": ["Fire", "Ice"]}), {"Fire // Ice", "Fire", "Ice"})
        self.assertEqual(scenarios.self_names(None), set())

    def test_mechanic_patterns(self):
        mill = scenarios.mechanic_pattern("Mill", "keyword action")
        self.assertTrue(mill.search("they milled two cards"))
        scry = scenarios.mechanic_pattern("Scry", "keyword action")
        self.assertTrue(scry.search("you scried"))
        self.assertTrue(scenarios.mechanic_pattern("First Strike", "keyword ability").search("has first  strike"))
        self.assertFalse(scenarios.mechanic_pattern("Trample", "keyword ability").search("trampled"))

    def test_keyword_context(self):
        text = "a creature with reach can block. Crew 3 works. The Escape works. You reach the end."
        def at(word, nth=0):
            i = -1
            for _ in range(nth + 1):
                i = text.index(word, i + 1)
            return scenarios.keyword_context(text, i, i + len(word))
        self.assertTrue(at("reach"))
        self.assertTrue(at("Crew"))
        self.assertTrue(at("Escape"))
        self.assertFalse(at("reach", 1))

    def test_numbers_and_ids(self):
        self.assertEqual(scenarios.numbers("Deal 3 damage to two targets"), {"3", "two"})
        a = scenarios.scenario_id("2020-01-01", "x", ["b", "a"], "h")
        self.assertEqual(a, scenarios.scenario_id("2020-01-01", "x", ["a", "b"], "h"))
        self.assertNotEqual(a, scenarios.scenario_id("2020-01-02", "x", ["a", "b"], "h"))

    def test_names_outdated(self):
        manifest = {"scryfall_rulings": "r", "scryfall_cards": "c",
                    "objects": {"r": {"updated_at": "2026-02-01T00:00:00Z"}, "c": {"updated_at": "2026-01-01T00:00:00Z"}}}
        self.assertTrue(scenarios.names_outdated(manifest))
        manifest["objects"]["c"]["updated_at"] = "2026-01-30T00:00:00Z"
        self.assertFalse(scenarios.names_outdated(manifest))
        self.assertFalse(scenarios.names_outdated({"objects": {}}))


if __name__ == "__main__":
    unittest.main()
