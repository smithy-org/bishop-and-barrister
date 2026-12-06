# Test scenarios from official rulings

Every official ruling (Wizards', level 1) that names a second card, or a mechanic its card doesn't have, is an
interaction test whose answer Wizards wrote. `judge.py scenarios` exports each official ruling as a structured
scenario: the cards, the situation, the expected outcome, the ruling verbatim, and the rules it points to. It is
for anyone building or testing a Magic rules engine, or studying how cards interact.

```bash
python scripts/judge.py scenarios --kind interaction > interactions.jsonl
python scripts/judge.py scenarios --card "Blood Moon" --format text
python scripts/judge.py scenarios --kind interaction --kind mechanic --format json
python scripts/judge.py scenarios --stats
```

| Option              | What it does                                                                        |
| ------------------- | ----------------------------------------------------------------------------------- |
| `--card X`          | Only scenarios involving this card, as its subject or named in it (repeatable; `[[X]]` works) |
| `--kind K`          | Only this kind: `interaction`, `mechanic`, `clarification`, `vague` (repeatable)    |
| `--format F`        | `jsonl` (default, one scenario a line), `json` (one array) or `text` (for people)    |
| `--needs FIELD`     | Only scenarios with a case whose `situation` or `expected_outcome` the parse left empty |
| `--annotations F`   | Fill empty fields from a file of model-written ones (see below)                     |
| `--limit N`         | Print at most N                                                                     |
| `--stats`           | Counts by kind and confidence instead of the scenarios                              |
| `--cards-file F`    | Load card names from a local copy of Scryfall's `oracle_cards` bulk file            |
| `--refresh-cards`   | Download the card names again                                                       |

It needs the record (`judge.py build`) and the Comprehensive Rules (`sources.py update`). The first run downloads
Scryfall's card names (the `oracle_cards` bulk file, about 25 MB), because the bulk rulings file has only Oracle
IDs. It goes through the same client as `card.py`, with Scryfall's headers and pacing, and is kept in the
record's `objects/`; it is downloaded again with `--refresh-cards`, or when the official rulings are more than a
week newer than the names. Bulk files are what Scryfall asks programs to use instead of many single requests.

## A scenario

```json
{
  "id": "scn-66c70c779673ca65",
  "kind": "interaction",
  "confidence": "high",
  "cards": [
    {"name": "Urborg, Tomb of Yawgmoth", "oracle_id": "db6174d7-211d-4817-b8e4-8384594c83f9", "role": "subject"},
    {"name": "Magus of the Moon", "oracle_id": "6800d01c-345d-4932-a2a4-8df0fb1902f2", "role": "named",
     "as_written": "Magus of the Moon", "ambiguous": false}
  ],
  "mechanics": [],
  "cases": [
    {"method": "if",
     "situation": {"text": "an effect such as that of Magus of the Moon causes Urborg to lose its abilities by setting it to a basic land type not in addition to its other types",
                   "written_by": "parser", "verbatim": true},
     "expected_outcome": {"text": "it won't turn lands into Swamps, no matter in what order those effects started to apply",
                          "written_by": "parser", "verbatim": true}}
  ],
  "rules": [
    {"ref": "305", "basis": "inferred", "via": "basic land type"},
    {"ref": "205.3i", "basis": "inferred", "via": "land type"}
  ],
  "ruling": {
    "id": "wotc-003aec188ad8a6f5", "source": "wotc", "level": 1, "published": "2021-03-19",
    "text": "If an effect such as that of Magus of the Moon causes Urborg to lose its abilities by setting it to a basic land type not in addition to its other types, it won't turn lands into Swamps, no matter in what order those effects started to apply.",
    "text_sha256": "1e1da44dc0b80dc84eb4f250a840472a9bb1062c8b42f7a875465f7f4d037e37"
  }
}
```

(Laid out for reading; the export prints each scenario on one line, keys sorted.)

| Field        | What it holds                                                                          |
| ------------ | -------------------------------------------------------------------------------------- |
| `id`         | `scn-` and 16 hex digits of SHA-256 over the ruling's date, its card's Oracle ID, the other cards' Oracle IDs (sorted) and the text's SHA-256 |
| `kind`       | See "Kinds"                                                                            |
| `confidence` | `high`: every case has a situation from the parse. `medium`: some case is a plain statement. `low`: the kind is `vague` |
| `cards`      | The ruling's own card (`role: subject`) first, then each card its text names (`role: named`), by name and Oracle ID; `as_written` is the name as the ruling spells it |
| `mechanics`  | Keyword abilities and actions (CR 702, 701) the text names, each with its rule; `on_card` says whether the subject card has it |
| `cases`      | The ruling cut into cases, each a `situation` and an `expected_outcome` (see "The parse") |
| `rules`      | Comprehensive Rules the text points to (see "Rules")                                   |
| `ruling`     | The official ruling: its record id (`judge.py show <id>`), date, verbatim text and the text's hash |

## Authority

The ruling is level 1: its `text` is Wizards' own words, and it governs. Everything else is derived from it and
says how:

- **`written_by: parser`, `verbatim: true`**: an exact excerpt of the ruling, cut by the deterministic parse. The
  words are Wizards'; only the cut is the parser's.
- **`written_by: model`, `verbatim: false`**: written by a model from an annotations file. Not official. Check it
  against the ruling beside it.
- **`text: null`**: the ruling doesn't state that part, and nothing is invented to fill it.
- **`rules`**: never official. `basis: stated` is a rule number written in the ruling itself; `basis: inferred`
  was found by lookup, and `via` names the words that led to it.

## Kinds

| Kind            | The ruling's text                                                                   |
| --------------- | ----------------------------------------------------------------------------------- |
| `interaction`   | Names at least one card other than its own: two cards, counting its own             |
| `mechanic`      | Names no other card, but a keyword ability or action its own card doesn't have      |
| `clarification` | Names neither: it explains its own card                                             |
| `vague`         | Names another card only ambiguously (see below), and no outside mechanic            |

Cards are found by their full English names, case-sensitively, or the name of one face of a card with several.
A name is **ambiguous** when the rules use it for something else: a one-word name the Comprehensive Rules use as
a word, subtype, token or Role (Oracle, Blood, Desert, Cursed), a one-word face of a card with several (Fire), or
a name that begins a glossary term or section heading (Two-Headed Giant). A one-word name opening a sentence
isn't counted at all, since its capital letter says nothing. Tokens, emblems, art cards, planes, schemes,
vanguards, digital-only and joke-set cards are never matched, nor the basic land names, which are also land
types. Mentions of the subject card under a shorter name (Urborg for Urborg, Tomb of Yawgmoth) count as its own.

A keyword that is also an ordinary English word (reach, flash, storm, crew) counts only in a keyword context:
after "with", "has", "gains" and the like, before "ability", "cost", "spell" and the like, before a number or a
cost ("Crew 3"), or capitalized mid-sentence. Keyword actions that are ordinary verbs (destroy, exile, sacrifice,
cast) are left out. A mechanic inside a card's name (Ahn-Crop Champion) isn't a mention of it.

## The parse

Each sentence of the ruling is read for a condition, in this order:

| `method`                  | Sentence shape                    | Situation | Expected outcome |
| ------------------------- | --------------------------------- | --------- | ---------------- |
| `if`, `while`, `once`, `when`, `whenever`, `after`, `before`, `until`, `as-long-as`, `even-if` | "If X, Y." | X | Y |
| `even-if`, `only-if`, `trailing-if` | "Y even if X." / "Y only if X." / "Y if X." | X | Y |
| `statement`               | No condition                      | `null`    | The sentence     |

- A connective before the condition ("For example, if X, Y") is skipped.
- The condition ends at the first comma outside a card name, a quotation or brackets that isn't followed by a word
  carrying the condition on ("and", "each", "such"...). In a list ("If you control a Swamp, an Island, and a
  Forest, you..."), it ends after the last item.
- A mid-sentence "if" that asks rather than sets a condition ("to determine if", "if any") doesn't count.
- A sentence without a condition that follows an "If X, Y" sentence joins its outcome, so the outcome stays one
  excerpt. After any other case, it opens a statement case of its own.
- A leading "then" and the final full stop are trimmed; nothing else is changed.

The parse is deliberately literal. It doesn't resolve pronouns ("it won't turn lands into Swamps"), and an
outcome can include the reason the ruling gives. The verbatim ruling is always beside it.

## Rules

Each mechanic's rule (`702.19` for trample), and the "See rule" references of the Comprehensive Rules glossary
terms the text uses: every multi-word term (state-based actions, triggered ability, mana value) and a few precise
one-word ones (dependency, layer, priority, monarch). Terms inside card names don't count. They are found against
the CR installed now, so they can change when it does; `ruling.text_sha256` doesn't.

## Model-written fields

Where the parse leaves a field empty (most often the situation of a statement), a model can fill it, and the
export marks it as the model's. Ask for the scenarios that need it, write one line per case, then export again
with the file:

```bash
python scripts/judge.py scenarios --kind interaction --needs situation > todo.jsonl
python scripts/judge.py scenarios --kind interaction --annotations notes.jsonl
```

```json
{"id": "scn-…", "text_sha256": "…", "case": 0, "situation": "Blood Moon and Urborg are both on the battlefield"}
```

An annotation is refused, with the reason on stderr, when the ruling's text has changed since (`text_sha256`),
when the field already holds the ruling's own words (an excerpt is never replaced), or when it names a card or a
number the ruling doesn't. Write only what the ruling says or plainly assumes; never an outcome it doesn't state.
Annotations stay in your file: nothing a model writes enters the record.

## Diffing releases

The output is deterministic: scenarios ordered by card name, date and id; keys sorted; ids stable. An id changes
only when the ruling's date, its text, or the cards found in it change, so two exports diff cleanly:

```bash
python scripts/judge.py scenarios > before.jsonl
python scripts/judge.py build && python scripts/judge.py scenarios --refresh-cards > after.jsonl
diff before.jsonl after.jsonl
```

## Quality

`evals/scenarios/` in the repository measures the parse against a sample of rulings labelled by a separate model
agent, blind to the parse; its README has the latest result.

Official rulings and card data come from Scryfall; the rulings are Wizards of the Coast's. An export is for your
own testing and study. Scryfall's terms limit how its data may be redistributed: read them
(scryfall.com/docs/api) before you publish an export.
