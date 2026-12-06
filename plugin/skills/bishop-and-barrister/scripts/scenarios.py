#!/usr/bin/env python3
"""Official rulings as structured test scenarios: the cards, the situation, what happens, and the rules behind it.

Every official ruling (Wizards', level 1) whose text names a second card, or a mechanic the card doesn't have
itself, is a ready-made interaction test whose answer Wizards wrote. This module turns each official ruling into a
scenario that rules-engine authors, testers and students of interactions can load, filter and diff between releases.

Nothing here invents an answer. The situation and the expected outcome are cut from the ruling's own words by a
deterministic parse, and every scenario carries the verbatim ruling beside them. A field the parse can't fill stays
empty; it can be filled from an annotations file (model-written, marked as such, checked against the ruling), but
never overwrites an excerpt. The Comprehensive Rules each scenario points to are found by lookup and marked
inferred: they are not part of the ruling.

Run through judge.py, which keeps the record:

    python scripts/judge.py scenarios --kind interaction --format jsonl > scenarios.jsonl
    python scripts/judge.py scenarios --card "Blood Moon" --format text
    python scripts/judge.py scenarios --stats
"""

import gzip
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import card as scryfall  # noqa: E402  (the skill's Scryfall client, card.py)
import judge  # noqa: E402  (the record: manifest, objects, the index and the CR)
import lookup  # noqa: E402  (the skill's own CR reader)
import paths  # noqa: E402  (where the user's data lives)

KINDS = ("interaction", "mechanic", "clarification", "vague")
CONFIDENCE = ("high", "medium", "low")
FORMATS = ("jsonl", "json", "text")
FIELDS = ("situation", "expected_outcome")

# Layouts that are not cards a ruling can name: tokens, emblems and the art cards sold beside boosters.
# Planes, schemes and vanguards are named after places and characters that rulings mention as such.
NOT_CARDS = {"token", "double_faced_token", "emblem", "art_series", "planar", "scheme", "vanguard"}
# Basic land names are also land types; a ruling that says "Island" almost always means the type.
BASIC_NAMES = {"Plains", "Island", "Swamp", "Mountain", "Forest", "Wastes"}

# Keyword actions (CR 701) whose names are ordinary verbs that rulings use in their plain sense all the time.
GENERIC_ACTIONS = {
    "Activate", "Attach", "Cast", "Counter", "Create", "Destroy", "Discard", "Double", "Triple", "Exchange", "Exile",
    "Play", "Reveal", "Sacrifice", "Search", "Shuffle", "Tap and Untap", "Vote", "Support", "Convert", "Heal",
    "Endure", "Abandon", "Behold", "Harness", "Blight", "Suspect", "Learn", "Clash", "Set in Motion",
}
# Keyword abilities (CR 702) that are also ordinary English words: they count only in a keyword context
# ("has reach", "its echo cost", "Crew 3", a capital letter mid-sentence).
ORDINARY_WORDS = {
    "Reach", "Flash", "Fear", "Protection", "Enchant", "Equip", "Shadow", "Echo", "Storm", "Escape", "Training",
    "Plot", "Gift", "Craft", "Station", "Visit", "Solved", "Partner", "Companion", "Assist", "Offering", "Champion",
    "Recover", "Absorb", "Frenzy", "Reinforce", "Fortify", "Haunt", "Ripple", "Forecast", "Persist", "Devour",
    "Rebound", "Evolve", "Fuse", "Overload", "Miracle", "Tribute", "Dash", "Exploit", "Renown", "Awaken", "Surge",
    "Emerge", "Escalate", "Crew", "Improvise", "Aftermath", "Afflict", "Ascend", "Mentor", "Riot", "Spectacle",
    "Encore", "Boast", "Demonstrate", "Disturb", "Decayed", "Cleave", "Blitz", "Casualty", "Enlist", "Squad",
    "Prototype", "Backup", "Bargain", "Disguise", "Saddle", "Spree", "Exhaust", "Harmonize", "Mobilize", "Tiered",
    "Warp", "Mayhem", "Sneak", "Increment", "Paradigm", "Teamwork", "Storied", "Splice", "Entwine", "Modular",
    "Amplify", "Provoke", "Madness", "Epic", "Affinity", "Prowl", "Conspire", "Wither", "Retrace", "Unearth",
    "Graft", "Recruit", "Transform", "Regenerate", "Explore", "Discover", "Adapt", "Forage", "Manifest", "Meld",
    "Assemble", "Detain", "Populate", "Exert", "Cloak", "Support", "Phasing", "Banding", "Morph", "Level Up",
}
KEYWORD_BEFORE = {"with", "has", "have", "had", "having", "gain", "gains", "gained", "lose", "loses", "lost",
                  "without", "its", "their"}
KEYWORD_AFTER = {"ability", "abilities", "cost", "costs", "trigger", "triggers", "triggered", "card", "cards",
                 "creature", "creatures", "spell", "spells", "permanent", "permanents", "count", "counter",
                 "counters"}
# One-word glossary terms specific enough to point at a rule; other one-word terms (Card, Spell, Damage) are in
# nearly every ruling. Multi-word terms (State-Based Actions, Replacement Effect) are always used.
GLOSSARY_WORDS = {"Dependency", "Layer", "Priority", "Monarch", "Initiative", "Devotion", "Mulligan", "Emblem",
                  "Subgame", "Concede", "Timestamp"}

# How a sentence opens when its first clause is the condition: "If X, Y."
LEADING = (("If", "if"), ("Even if", "even-if"), ("As long as", "as-long-as"), ("While", "while"),
           ("Once", "once"), ("Whenever", "whenever"), ("When", "when"), ("After", "after"), ("Before", "before"),
           ("Until", "until"))
# Words after a comma that continue the condition rather than start the outcome.
CONTINUES = {"and", "or", "but", "nor", "including", "such", "other", "plus", "except", "as", "if",
             "even", "rather", "for", "in", "who", "which", "whose", "where", "from", "with", "without", "on",
             "at", "to", "by", "of", "not"}
# A sentence may open with a connective before its condition: "For example, if X, Y."
DISCOURSE = re.compile(r"(?:For example|For instance|However|Also|Similarly|Likewise|In other words|That is|Instead|"
                       r"In addition|As a result|In that case|In this case|Note that|Additionally|Furthermore|"
                       r"Conversely|Finally|In particular|Notably|Thus|So|Now|Then|Still|On the other hand|"
                       r"In the latter case|In the former case|In either case|In both cases|In each case|"
                       r"In (?:most|some|many|all|these|those|such) cases),?\s+(?=\w)")
# A mid-sentence "if" that asks a question rather than sets a condition: "to determine if", "if any".
NOT_CONDITION_BEFORE = r"\b(?:as|even|only|whether|determine|determining|check|checking|see|know|matter|ask|asks|regardless of)$"
NOT_CONDITION_AFTER = r"(?:any|and when|so|possible|able|applicable|necessary)\b"
# After ", and" or ", or", these words start a new clause rather than the last item of a list.
CLAUSE_WORDS = {"if", "when", "then", "you", "it", "they", "that", "this", "its", "their", "each", "the", "no"}
ABBREVIATIONS = ("e.g.", "i.e.", "etc.", "vs.", "Mr.", "Ms.", "Mrs.", "Dr.", "St.", "No.")
NUMBER_WORDS = {"one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
                "twenty", "hundred", "half", "twice", "first", "second", "third", "fourth", "fifth"}
WORD = re.compile(r"[^\W\d_][\w'\-]*")


def norm(text: str) -> str:
    """Return text with typographic quotes made straight, keeping its length, so offsets carry over."""
    return text.translate(str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"'}))


def sha256_text(text: str) -> str:
    """Hex SHA-256 of the text's UTF-8 bytes."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# --- card names --------------------------------------------------------------------------------


def read_bulk(data: bytes) -> list[dict]:
    """Read a Scryfall bulk file: a JSON array or JSON lines, gzipped or not.

    Args:
        data: The file's bytes.

    Returns:
        The card objects.
    """
    text = gzip.decompress(data).decode("utf-8") if data[:2] == b"\x1f\x8b" else data.decode("utf-8")
    if text.lstrip().startswith("["):
        return json.loads(text)
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def compact_cards(rows: list[dict]) -> list[dict]:
    """Reduce Scryfall card objects to what scenarios need: name, faces, keywords, layout, set type, paper.

    Args:
        rows: Card objects from Scryfall's oracle_cards bulk file.

    Returns:
        One entry per Oracle ID, sorted by Oracle ID.
    """
    cards = {}
    for row in rows:
        oid = row.get("oracle_id") or next((f.get("oracle_id") for f in row.get("card_faces", []) if f.get("oracle_id")), None)
        if not oid or not row.get("name"):
            continue
        faces = [f["name"] for f in row.get("card_faces", []) if f.get("name") and f["name"] != row["name"]]
        cards[oid] = {"oracle_id": oid, "name": row["name"], "faces": faces, "keywords": sorted(row.get("keywords", [])),
                      "layout": row.get("layout"), "set_type": row.get("set_type"),
                      "paper": "paper" in row.get("games", ["paper"])}
    return [cards[k] for k in sorted(cards)]


def nameable(card: dict) -> bool:
    """Say whether a ruling can name this card.

    Tokens, emblems, art cards, planes, schemes, vanguards, digital-only cards and joke-set cards can't be: they
    share names with real cards, places or ordinary words.
    """
    return (card.get("layout") not in NOT_CARDS and card.get("set_type") not in ("funny", "token", "memorabilia")
            and card.get("paper", True) and not card["name"].startswith("A-"))


def pack(cards: list[dict]) -> bytes:
    """Serialize the compact card table, gzipped, with no timestamp, so the same table gives the same bytes."""
    return gzip.compress(json.dumps(cards, sort_keys=True, ensure_ascii=False).encode("utf-8"), mtime=0)


def card_table(refresh: bool = False, cards_file: str | None = None) -> list[dict]:
    """Return the card table, downloading Scryfall's oracle_cards bulk file when the record has none.

    The table is kept in objects/ and named in the manifest (`scryfall_cards`), like the rulings file. Bulk files
    are what Scryfall asks clients to use instead of many API calls; the download goes through card.py's client,
    with its headers and pacing. It is downloaded again with refresh, or when the official rulings in the record
    are more than a week newer than the names (new cards may appear in them).

    Args:
        refresh: Download the names again even if the record has them.
        cards_file: Load the names from a local bulk file instead of downloading.

    Returns:
        The compact card table (see compact_cards).

    Raises:
        SystemExit: Via judge.die() when offline with no names and no cards_file.
    """
    judge.ensure_home()
    manifest = judge.load_manifest()
    current = manifest.get("scryfall_cards")
    path = paths.objects() / current if current else None
    if not cards_file and not refresh and path and path.exists() and not names_outdated(manifest):
        return json.loads(gzip.decompress(path.read_bytes()).decode("utf-8"))
    if cards_file:
        source, updated, raw = str(cards_file), None, Path(cards_file).read_bytes()
    elif judge.OFFLINE:
        if path and path.exists():
            return json.loads(gzip.decompress(path.read_bytes()).decode("utf-8"))
        judge.die("Offline: pass --cards-file with a copy of Scryfall's oracle_cards bulk file.")
    else:
        meta = judge.http_json(f"{judge.API}/bulk-data/oracle-cards")
        source = meta.get("download_uri") or meta.get("jsonl_download_uri")
        updated = meta.get("updated_at")
        print(f"Downloading Scryfall's card names (oracle_cards, {updated})...", file=sys.stderr)
        raw = judge.http_bytes(source)
    cards = compact_cards(read_bulk(raw))
    data = pack(cards)
    digest = judge.store_object(data)
    manifest["objects"][digest] = {"kind": "scryfall-card-names", "source": source, "updated_at": updated,
                                   "downloaded_at": judge.now(), "bytes": len(data), "cards": len(cards)}
    manifest["scryfall_cards"] = digest
    judge.save_manifest(manifest)
    judge.commit(f"Card names: Scryfall oracle_cards {updated or 'from ' + source}\n\n"
                 f"Object {digest[:12]}: {len(cards)} cards, names and keywords only, for judge.py scenarios.",
                 drafted_by="judge")
    return cards


def names_outdated(manifest: dict) -> bool:
    """Say whether the official rulings in the record are more than a week newer than the card names."""
    objects = manifest.get("objects", {})
    rulings = (objects.get(manifest.get("scryfall_rulings") or "", {}).get("updated_at") or "")[:10]
    names = (objects.get(manifest.get("scryfall_cards") or "", {}).get("updated_at") or "")[:10]
    if not rulings or not names:
        return False
    from datetime import date  # noqa: PLC0415  (only needed here)

    return (date.fromisoformat(rulings) - date.fromisoformat(names)).days > 7


class Names:
    """Finds the cards a text names, by their full names, case-sensitively.

    Each name is indexed by its first word, so a text is scanned once, trying only the names that start with the
    word at hand, longest first.
    """

    def __init__(self, cards: list[dict], cr_words: set[str], cr_terms: set[str]):
        """Index every card a ruling can name, under its full name and each face's name.

        A name is ambiguous when the rules use it for something else: a one-word name that is a word of the
        Comprehensive Rules (Oracle, Blood, Desert), a one-word face of a card with several (Fire), or a name that
        begins a glossary term or section heading (Two-Headed Giant).

        Args:
            cards: The compact card table.
            cr_words: Every word of the Comprehensive Rules, in lower case.
            cr_terms: The glossary terms and section headings, in lower case.
        """
        self.cards = {c["oracle_id"]: c for c in cards}
        owner: dict[str, str] = {}
        faces = set()
        for c in cards:
            if not nameable(c):
                continue
            faces.update(norm(f) for f in c["faces"])
            for name in [c["name"], *c["faces"]]:
                name = norm(name)
                if name in BASIC_NAMES or len(name) < 3:
                    continue
                # Two cards with one name: keep one, the same on every run.
                owner[name] = min(owner.get(name, c["oracle_id"]), c["oracle_id"])
        self.by_first: dict[str, list[tuple[str, str, bool]]] = {}
        for name, oid in owner.items():
            first = WORD.match(name)
            if not first:
                continue
            low = name.lower()
            if " " in name:
                ambiguous = any(t == low or t.startswith(low + " ") for t in cr_terms)
            else:
                ambiguous = low in cr_words or name in faces
            self.by_first.setdefault(first.group(), []).append((name, oid, ambiguous))
        for options in self.by_first.values():
            options.sort(key=lambda o: (-len(o[0]), o[0]))
        self.lookup = {name.lower(): oid for name, oid in owner.items()}
        for c in cards:  # also find cards a ruling can't name, so --card works for any card
            self.lookup.setdefault(norm(c["name"]).lower(), c["oracle_id"])

    def find(self, text: str) -> list[dict]:
        """Find every card named in text.

        Args:
            text: Text with straight quotes (see norm).

        Returns:
            One entry per mention, in order: oracle_id, the name as written, start and end offsets, and whether
            the mention is ambiguous (see the class). A one-word name opening a sentence is no mention at all: its
            capital letter says nothing (There, Consider, Sacrifice).
        """
        found, pos = [], 0
        for m in WORD.finditer(text):
            if m.start() < pos or not m.group()[0].isupper():
                continue
            for name, oid, ambiguous in self.by_first.get(m.group(), ()):
                end = m.start() + len(name)
                if text.startswith(name, m.start()) and (end == len(text) or not (text[end].isalnum() or text[end] == "_")):
                    pos = end
                    if " " in name or not sentence_start(text, m.start()):
                        found.append({"oracle_id": oid, "name": name, "start": m.start(), "end": end, "ambiguous": ambiguous})
                    break
        return found


def sentence_start(text: str, at: int) -> bool:
    """Say whether offset at opens a sentence: nothing but space, quotes or brackets since the last full stop."""
    before = text[:at].rstrip(" \"'(")
    return not before or before[-1] in ".!?:"


def self_names(card: dict | None) -> set[str]:
    """Return the names a ruling uses for its own card: its name, its faces, and the part of each before a comma."""
    if not card:
        return set()
    names = set()
    for name in [card["name"], *card["faces"]]:
        names.add(norm(name))
        if "," in name:
            names.add(norm(name.split(",")[0]))
        if " // " in name:
            names.update(norm(part) for part in name.split(" // "))
    return names


# --- the Comprehensive Rules: mechanics and glossary ---------------------------------------------


class Vocabulary:
    """The mechanics (CR 701 and 702) and glossary terms a ruling can name, and the rules each points to."""

    def __init__(self):
        """Read the downloaded Comprehensive Rules.

        Raises:
            SystemExit: Via judge.die() when the CR isn't downloaded.
        """
        rules = judge.cr_rules()
        self.rules = rules
        self.mechanics = []
        for ref, text in rules.items():
            m = re.match(r"^70([12])\.(\d+)$", ref)
            if not m or int(m.group(2)) < 2 or len(text) > 60:
                continue
            kind = "keyword action" if m.group(1) == "1" else "keyword ability"
            if kind == "keyword action" and text in GENERIC_ACTIONS:
                continue
            names = text.split(" and ") if text == "Daybound and Nightbound" else [text]
            for name in names:
                if not re.match(r"^[A-Za-z][\w' \-!]*$", name):
                    continue  # ∞ (Infinity) and the like
                first = name.split()[0].lower()
                self.mechanics.append({"name": name, "rule": ref, "kind": kind, "pattern": mechanic_pattern(name, kind),
                                       "ordinary": name in ORDINARY_WORDS,
                                       "probe": first[:-1] if kind == "keyword action" and len(first) > 3 else first})
        lines = paths.cr_file().read_text(encoding="utf-8-sig").splitlines()
        # Words the rules use for something other than a card: any word they write in lower case, every subtype
        # (Blood, Desert, Nightmare), and every predefined token or Role (Cursed Role). Card names in the rules'
        # examples (Tarmogoyf) are capitalized and stay card names.
        self.cr_words = {w for line in lines for w in re.findall(r"\b[a-z][a-z'\-]+\b", line)}
        self.cr_words |= {w.lower() for line in lines for w in re.findall(r"\b([A-Z][a-z'\-]+) (?:Role|token)s?\b", line)}
        self.cr_terms = {m.group(1).strip().lower() for line in lines for m in [re.match(r"^\d{3}\.\s+(\S.*)$", line)] if m}
        for line in lines:
            if re.match(r"^205\.3[g-q] ", line):
                for listed in re.findall(r"(?:types? (?:are|is)|long:) ([^.]*)", line):
                    for item in re.split(r",\s*(?:and\s+)?|\s+and\s+", re.sub(r"\s*\(see[^)]*\)", "", listed)):
                        item = item.strip().lower()
                        if item:
                            (self.cr_terms if " " in item else self.cr_words).add(item)
        self.glossary = []
        start, end = lookup.glossary_bounds(lines)
        entry: list[str] = []
        for line in [*lines[start:end], ""] if start != -1 else []:
            if line.strip():
                entry.append(line.strip())
                continue
            if entry:
                (self.cr_terms if " " in entry[0] else self.cr_words).add(entry[0].lower())
            if len(entry) > 1 and (" " in entry[0] or entry[0] in GLOSSARY_WORDS):
                refs = [r for r in re.findall(r"\b(\d{3}(?:\.\d+[a-z]?)?)\b", " ".join(entry[1:])) if self.exists(r)]
                if refs:
                    self.glossary.append({"term": entry[0], "refs": refs, "pattern": term_pattern(entry[0]),
                                          "probe": entry[0].split()[0].lower()})
            entry = []

    def exists(self, ref: str) -> bool:
        """Say whether a rule or a section number exists in the current CR."""
        return ref in self.rules or (re.fullmatch(r"\d{3}", ref) is not None and f"{ref}.1" in self.rules)


def mechanic_pattern(name: str, kind: str) -> re.Pattern:
    """Build the pattern that finds a mechanic in text, case-insensitively; keyword actions in any inflection."""
    words = [re.escape(w) for w in name.split()]
    if kind == "keyword action":
        last = name.split()[-1].lower()
        forms = {last, last + "s", last + "es", last + "ed", last + "d", last + "ing"}
        if last.endswith("y"):
            forms |= {last[:-1] + "ies", last[:-1] + "ied"}
        if last.endswith("e"):
            forms.add(last[:-1] + "ing")
        words[-1] = "(?:" + "|".join(sorted(map(re.escape, forms), key=len, reverse=True)) + ")"
    return re.compile(r"(?<![\w-])" + r"\s+".join(words) + r"(?![\w-])", re.IGNORECASE)


def term_pattern(term: str) -> re.Pattern:
    """Build the pattern that finds a glossary term in text, case-insensitively, singular or plural."""
    words = [re.escape(w) for w in term.split()]
    last = term.split()[-1]
    plural = last[:-1] + "ies" if last.endswith("y") else last + "s"
    words[-1] = f"(?:{re.escape(last)}|{re.escape(plural)})"
    return re.compile(r"(?<![\w-])" + r"\s+".join(words) + r"(?![\w-])", re.IGNORECASE)


def keyword_context(text: str, start: int, end: int) -> bool:
    """Say whether a word that is also ordinary English is used as a keyword where it stands.

    It is, after "with", "has", "gains" and the like, before "ability", "cost", "spell" and the like, before a
    number, cost or dash ("Crew 3", "Escape—{2}"), or capitalized mid-sentence.

    Args:
        text: The text.
        start: Where the word starts.
        end: Where it ends.
    """
    before = re.findall(r"[\w']+", text[:start])
    after = re.match(r"\s*([\w']+|[{—\d])", text[end:])
    if before and before[-1].lower() in KEYWORD_BEFORE:
        return True
    if after and (after.group(1).lower() in KEYWORD_AFTER or after.group(1)[0] in "{—0123456789X"):
        return True
    return text[start].isupper() and not sentence_start(text, start)


def find_mechanics(text: str, vocab: Vocabulary) -> list[dict]:
    """Find the mechanics a text names, in the order they first appear.

    Args:
        text: Text with straight quotes.
        vocab: The CR's mechanics.

    Returns:
        name, rule, kind and offset of each mechanic named.
    """
    found, lower = [], text.lower()
    for mech in vocab.mechanics:
        if mech["probe"] not in lower:
            continue  # a cheap test first: most rulings name no mechanic
        for m in mech["pattern"].finditer(text):
            if not mech["ordinary"] or keyword_context(text, m.start(), m.end()):
                found.append({"name": mech["name"], "rule": mech["rule"], "kind": mech["kind"], "start": m.start()})
                break
    return sorted(found, key=lambda f: (f["start"], f["name"]))


def infer_rules(text: str, mechanics: list[dict], vocab: Vocabulary) -> list[dict]:
    """List the CR rules a ruling's words point to: never official, always marked how they were found.

    A rule number written in the ruling is `stated`; each mechanic's rule and each glossary term's "See rule"
    references are `inferred`.

    Args:
        text: The ruling, with straight quotes.
        mechanics: The mechanics found in it.
        vocab: The CR's mechanics and glossary.

    Returns:
        One entry per rule, without repeats: ref, basis, and the words that led to it.
    """
    hits = [(m.start(), m.group(1), "stated", m.group(0)) for m in re.finditer(r"\brules?\s+(\d{3}(?:\.\d+[a-z]?)?)", text)
            if vocab.exists(m.group(1))]
    hits += [(mech["start"], mech["rule"], "inferred", mech["name"].lower()) for mech in mechanics]
    lower = text.lower()
    for term in vocab.glossary:
        m = term["pattern"].search(text) if term["probe"] in lower else None
        if m:
            hits += [(m.start(), ref, "inferred", term["term"].lower()) for ref in term["refs"]]
    out, seen = [], set()
    for _, ref, basis, via in sorted(hits, key=lambda h: (h[2] != "stated", h[0], h[1])):
        if ref not in seen:
            seen.add(ref)
            out.append({"ref": ref, "basis": basis, "via": via})
    return out


# --- the parse: situation and outcome ------------------------------------------------------------


def protected(text: str, mentions: list[dict]) -> list[tuple[int, int]]:
    """Return the spans no split may fall in: card names, quoted text and brackets."""
    spans = [(m["start"], m["end"]) for m in mentions]
    spans += [(m.start(), m.end()) for m in re.finditer(r'"[^"]*"|\([^()]*\)', text)]
    return spans


def inside(at: int, spans: list[tuple[int, int]]) -> bool:
    """Say whether offset at falls strictly inside one of the spans."""
    return any(s < at < e for s, e in spans)


def sentences(text: str, spans: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Split text into sentences, as (start, end) offsets; never inside a name, a quote or an abbreviation."""
    out, start = [], 0
    for m in re.finditer(r'[.!?]["\')]?\s+(?=["(]?[A-Z0-9{])', text):
        cut, stop = m.end(), m.start() + len(m.group().rstrip())
        if inside(stop, spans):  # a full stop inside a quotation that goes on
            continue
        if any(text[:m.start() + 1].endswith(a) for a in ABBREVIATIONS):
            continue
        out.append((start, stop))
        start = cut
    if start < len(text) and text[start:].strip():
        out.append((start, len(text.rstrip())))
    return out


def trim(text: str, start: int, end: int) -> tuple[int, int]:
    """Narrow a span to drop surrounding space, a leading "then" and a final full stop."""
    while start < end and text[start].isspace():
        start += 1
    while end > start and (text[end - 1].isspace() or text[end - 1] in ".;,"):
        end -= 1
    if text[start:start + 5].lower() == "then " and end - start > 5:
        start += 5
    return start, end


def split_comma(text: str, start: int, end: int, spans: list[tuple[int, int]]) -> tuple[int, int] | None:
    """Find the comma that ends a leading condition ("If X, Y"), or None.

    A comma inside a name, quote or bracket doesn't count, except one closing a quotation ('If you cast a card
    "without paying its mana cost," you...'), nor one followed by a word that carries the condition on ("and",
    "such"...). In a list ("If you control a Swamp, an Island, and a Forest, you..."), the comma after the last
    item counts.

    Args:
        text: The ruling.
        start: Where the sentence starts.
        end: Where it ends.
        spans: Protected spans.

    Returns:
        Where the condition ends and where the outcome starts.
    """
    commas = []
    for m in re.finditer(r",\s*", text[start:end]):
        at = start + m.start()
        if not inside(at, spans):
            commas.append((at, at, at + 1))
    for s, e in spans:
        if start < s and e < end and text[s] == '"' and text[e - 2:e] == ',"':
            commas.append((e - 2, e, e))  # the condition keeps its quotation whole
    found = []
    for at, cond_end, out_start in sorted(commas):
        words = [w.lower() for w in re.findall(r"[\w']+", text[out_start:end])[:2]]
        found.append((cond_end, out_start, words[0] if words else "", words[1] if len(words) > 1 else ""))
    usable = [c for c in found if c[2] not in CONTINUES]
    for i, c in enumerate(found):
        listed = any(w in ("and", "or") and w2 not in CLAUSE_WORDS for _, _, w, w2 in found[i + 1:])
        if c in usable and not listed:
            return c[0], c[1]
    return (usable[0][0], usable[0][1]) if usable else None


def parse_sentence(text: str, start: int, end: int, spans: list[tuple[int, int]]) -> dict | None:
    """Parse one sentence into a condition and a result, or None when it states no condition.

    Args:
        text: The ruling.
        start: Where the sentence starts.
        end: Where it ends.
        spans: Protected spans.

    Returns:
        method, and the (start, end) spans of the situation and the outcome.
    """
    lead = DISCOURSE.match(text, start, end)
    if lead:  # "For example, if X, Y": the example's condition still opens the sentence
        start = lead.end()
    s = text[start:end]
    s = s[:1].upper() + s[1:]  # "For example, if X, Y" and "..., and if X, Y" open like "If X, Y"
    for opener, method in LEADING:
        aside = re.match(re.escape(opener) + r",\s*(?:for example|for instance|however|of course|though),\s+", s)
        if s.startswith(opener + " ") or aside:
            begin = start + (aside.end() if aside else len(opener) + 1)
            comma = split_comma(text, begin, end, spans)
            if comma is None:
                return None
            return {"method": method, "situation": trim(text, begin, comma[0]), "outcome": trim(text, comma[1], end)}
    for marker, method in ((" even if ", "even-if"), (" only if ", "only-if"), (" if ", "trailing-if")):
        for m in re.finditer(re.escape(marker), s):
            at = start + m.start()
            if inside(at, spans) or (marker == " if " and (re.search(NOT_CONDITION_BEFORE, s[:m.start()])
                                                           or re.match(NOT_CONDITION_AFTER, s[m.end():]))):
                continue
            outcome = trim(text, start, at)
            situation = trim(text, at + len(marker), end)
            if outcome[1] - outcome[0] > 3 and situation[1] - situation[0] > 3:
                return {"method": method, "situation": situation, "outcome": outcome}
    return None


def clauses(text: str, start: int, end: int, spans: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Split a sentence where a second condition starts: "X, so if Y, Z" and "If W, X, and if Y, Z"."""
    out = []
    for m in re.finditer(r",\s+(?:so|and|but)\s+(?=(?:if|when|whenever)\s)", text[start:end]):
        if inside(start + m.start(), spans):
            continue
        out.append((start, start + m.start()))
        start += m.end()
    return [*out, (start, end)] if out else [(start, end)]


def parse_cases(text: str, spans: list[tuple[int, int]]) -> list[dict]:
    """Cut a ruling into cases, each a situation and the outcome the ruling gives for it.

    A sentence with a condition opens a case. A sentence without one either opens a statement case (the ruling
    states a fact: the outcome is the sentence, the situation is left empty) or, after a case, joins its outcome.

    Args:
        text: The ruling, with straight quotes.
        spans: Protected spans.

    Returns:
        Each case's method and the (start, end) spans of its situation (or None) and outcome.
    """
    cases = []
    for start, end in [c for sent in sentences(text, spans) for c in clauses(text, *sent, spans)]:
        parsed = parse_sentence(text, start, end, spans)
        if parsed:
            parsed["open"] = parsed["outcome"][0] > parsed["situation"][0]  # the outcome ends its sentence
            cases.append(parsed)
        elif cases and cases[-1]["open"]:
            cases[-1]["outcome"] = (cases[-1]["outcome"][0], trim(text, start, end)[1])
        else:
            cases.append({"method": "statement", "situation": None, "outcome": trim(text, start, end), "open": True})
    return cases


def excerpt(original: str, span: tuple[int, int] | None) -> dict:
    """A field cut from the ruling: its exact words, marked as the parser's and verbatim."""
    if not span:
        return {"text": None, "written_by": None, "verbatim": False}
    return {"text": original[span[0]:span[1]], "written_by": "parser", "verbatim": True}


# --- scenarios -----------------------------------------------------------------------------------


def scenario_id(published: str, subject: str | None, others: list[str], text_hash: str) -> str:
    """Give a scenario a stable id from the ruling's date, its card, the cards it names, and its text's hash."""
    key = f"{published}|{subject or ''}|{','.join(sorted(others))}|{text_hash}"
    return "scn-" + hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


def build(ruling: dict, names: Names, vocab: Vocabulary) -> dict:
    """Turn one official ruling into a scenario.

    Args:
        ruling: id, oracle_id, published_at and comment, as the index holds it.
        names: The card names.
        vocab: The CR's mechanics and glossary.

    Returns:
        The scenario (see reference/scenarios.md for every field).
    """
    original = ruling["comment"]
    text = norm(original)
    subject = names.cards.get(ruling["oracle_id"])
    mine = self_names(subject)
    mentions = names.find(text)
    others: dict[str, dict] = {}
    for m in mentions:
        if m["name"] in mine or m["oracle_id"] == ruling["oracle_id"]:
            continue
        other = others.setdefault(m["oracle_id"], {**m})
        other["ambiguous"] = other["ambiguous"] and m["ambiguous"]
    # Mechanics and rule terms inside a card's name (Ahn-Crop Champion) aren't mentions of them.
    masked = list(text)
    for m in mentions:
        if not m["ambiguous"]:
            masked[m["start"]:m["end"]] = " " * (m["end"] - m["start"])
    masked = "".join(masked)
    own_keywords = {k.lower() for k in (subject or {}).get("keywords", [])}
    mechanics = [{**mech, "on_card": mech["name"].lower() in own_keywords} for mech in find_mechanics(masked, vocab)]
    clear = [o for o in others.values() if not o["ambiguous"]]
    outside = [m for m in mechanics if not m["on_card"]]
    kind = ("interaction" if clear else "mechanic" if outside else "vague" if others else "clarification")
    cases = parse_cases(text, protected(text, mentions))
    parsed = sum(1 for c in cases if c["situation"])
    confidence = ("low" if kind == "vague" or not cases else "high" if parsed == len(cases) else "medium")
    cards = [{"name": subject["name"] if subject else None, "oracle_id": ruling["oracle_id"], "role": "subject"}]
    for o in sorted(others.values(), key=lambda o: o["start"]):
        full = names.cards[o["oracle_id"]]["name"]
        cards.append({"name": full, "oracle_id": o["oracle_id"], "role": "named", "as_written": original[o["start"]:o["end"]],
                      "ambiguous": o["ambiguous"]})
    text_hash = sha256_text(original)
    return {
        "id": scenario_id(ruling["published_at"], ruling["oracle_id"], [o for o in others], text_hash),
        "kind": kind,
        "confidence": confidence,
        "cards": cards,
        "mechanics": [{"name": m["name"], "rule": m["rule"], "kind": m["kind"], "on_card": m["on_card"]} for m in mechanics],
        "cases": [{"method": c["method"], "situation": excerpt(original, c["situation"]),
                   "expected_outcome": excerpt(original, c["outcome"])} for c in cases],
        "rules": infer_rules(masked, mechanics, vocab),
        "ruling": {"id": ruling["id"], "source": "wotc", "level": 1, "published": ruling["published_at"],
                   "text": original, "text_sha256": text_hash},
    }


def official_rulings() -> list[dict]:
    """Read Wizards' rulings (level 1) from the search index.

    Raises:
        SystemExit: Via judge.die() when there is no index yet.
    """
    if not paths.index().exists():
        judge.die("No index yet. Run: python scripts/judge.py build")
    conn = judge.connect()
    rows = conn.execute("SELECT id, oracle_id, published_at, json FROM rulings WHERE source = 'wotc' AND kind = 'official'").fetchall()
    conn.close()
    return [{"id": rid, "oracle_id": oid, "published_at": published, "comment": json.loads(data)["comment"]}
            for rid, oid, published, data in rows]


def all_scenarios(names: Names, vocab: Vocabulary) -> list[dict]:
    """Build every official ruling's scenario, ordered by card name, date and id, the same way on every run."""
    out = [build(r, names, vocab) for r in official_rulings()]
    out.sort(key=lambda s: ((s["cards"][0]["name"] or "").casefold(), s["ruling"]["published"], s["id"]))
    return out


# --- annotations: fields a model wrote -----------------------------------------------------------


def numbers(text: str) -> set[str]:
    """Return the numbers in text, as digits and number words, lower case."""
    return set(re.findall(r"\d+", text)) | {w for w in re.findall(r"[a-z]+", text.lower()) if w in NUMBER_WORDS}


def check_annotation(note: dict, scenario: dict | None, names: Names) -> str | None:
    """Say why an annotation can't be used, or None when it can.

    An annotation may only fill an empty field of a case, for the ruling text it was written against, and may
    not name a card or a number the ruling doesn't: the outcome must be the ruling's, not the model's.

    Args:
        note: id, case (an index, default 0), text_sha256, and situation and/or expected_outcome.
        scenario: The scenario with that id, or None.
        names: The card names.
    """
    if scenario is None:
        return f"no scenario {note.get('id')!r}"
    if note.get("text_sha256") != scenario["ruling"]["text_sha256"]:
        return "written against other ruling text (text_sha256 differs)"
    index = note.get("case", 0)
    if not isinstance(index, int) or not 0 <= index < len(scenario["cases"]):
        return f"no case {index!r}"
    case = scenario["cases"][index]
    ruling = scenario["ruling"]["text"]
    allowed = {c["oracle_id"] for c in scenario["cards"]}
    given = [f for f in FIELDS if isinstance(note.get(f), str) and note[f].strip()]
    if not given:
        return "fills no field"
    for field in given:
        if case[field]["verbatim"]:
            return f"{field} is already the ruling's own words; an annotation never replaces them"
        if case[field]["text"] is not None:
            return f"{field} was already filled by an earlier annotation"
        stray = [m["name"] for m in names.find(norm(note[field])) if m["oracle_id"] not in allowed and not m["ambiguous"]]
        if stray:
            return f"{field} names {', '.join(stray)}, which the ruling doesn't"
        extra = numbers(note[field]) - numbers(ruling)
        if extra:
            return f"{field} has {', '.join(sorted(extra))}, which the ruling doesn't"
    return None


def apply_annotations(scenarios: list[dict], notes: list[dict], names: Names) -> list[str]:
    """Fill empty fields from model-written annotations, marking each as the model's; refuse the rest.

    Args:
        scenarios: The scenarios, changed in place.
        notes: The annotations.
        names: The card names.

    Returns:
        One line per annotation refused, saying why.
    """
    by_id = {s["id"]: s for s in scenarios}
    refused = []
    for n, note in enumerate(notes, 1):
        why = check_annotation(note, by_id.get(note.get("id")), names)
        if why:
            refused.append(f"annotation {n} ({note.get('id')}): {why}")
            continue
        case = by_id[note["id"]]["cases"][note.get("case", 0)]
        for field in FIELDS:
            if isinstance(note.get(field), str) and note[field].strip():
                case[field] = {"text": note[field].strip(), "written_by": "model", "verbatim": False}
    return refused


# --- output --------------------------------------------------------------------------------------


def render_text(s: dict) -> str:
    """Render a scenario as plain text for people, the ruling first and the parse after it."""
    cards = ", ".join(c["name"] or c["oracle_id"] for c in s["cards"])
    out = [f"[{s['id']}] {s['kind']}, {s['confidence']} confidence: {cards}",
           f"  Ruling ({s['ruling']['published']}, level 1): {s['ruling']['text']}"]
    for n, case in enumerate(s["cases"], 1):
        for field, label in (("situation", "Situation"), ("expected_outcome", "Outcome")):
            f = case[field]
            if f["text"] is not None:
                mark = "" if f["verbatim"] else " [model-written, not official]"
                out.append(f"  {n}. {label}: {f['text']}{mark}")
    if s["rules"]:
        out.append("  Rules (inferred, not official): " + ", ".join(
            r["ref"] + ("" if r["basis"] == "inferred" else " (stated)") for r in s["rules"]))
    return "\n".join(out)


def stats(scenarios: list[dict]) -> dict:
    """Count scenarios by kind and confidence, and the distinct ruling texts among them."""
    by_kind = {k: sum(1 for s in scenarios if s["kind"] == k) for k in KINDS}
    by_conf = {c: sum(1 for s in scenarios if s["confidence"] == c) for c in CONFIDENCE}
    texts = {k: len({s["ruling"]["text_sha256"] for s in scenarios if s["kind"] == k}) for k in KINDS}
    return {"scenarios": len(scenarios), "by_kind": by_kind, "distinct_texts_by_kind": texts, "by_confidence": by_conf,
            "cases_with_situation": sum(1 for s in scenarios for c in s["cases"] if c["situation"]["text"]),
            "cases": sum(len(s["cases"]) for s in scenarios)}


def resolve_filters(names: Names, cards: list[str]) -> set[str]:
    """Turn --card names into Oracle IDs, by exact name or face name, ignoring case.

    Raises:
        SystemExit: Via judge.die() for a name that matches no card.
    """
    wanted = set()
    for given in cards:
        for name, _ in scryfall.card_refs(given):
            oid = names.lookup.get(norm(name).lower())
            if not oid:
                judge.die(f"No card named {name!r} in the card names (exact name or face name).")
            wanted.add(oid)
    return wanted


def run(args) -> int:
    """Run `judge.py scenarios`: build, filter and print the scenarios.

    Args:
        args: The parsed command line: card, kind, format, annotations, needs, stats, cards_file, refresh_cards.

    Returns:
        0 when some scenario is printed, 1 when none matches.
    """
    cards = card_table(refresh=args.refresh_cards, cards_file=args.cards_file)
    vocab = Vocabulary()
    names = Names(cards, vocab.cr_words, vocab.cr_terms)
    scenarios = all_scenarios(names, vocab)
    if args.annotations:
        notes = [json.loads(line) for line in Path(args.annotations).read_text(encoding="utf-8").splitlines() if line.strip()]
        for line in apply_annotations(scenarios, notes, names):
            print(f"[refused {line}]", file=sys.stderr)
    if args.card:
        wanted = resolve_filters(names, args.card)
        scenarios = [s for s in scenarios if wanted & {c["oracle_id"] for c in s["cards"]}]
    if args.kind:
        scenarios = [s for s in scenarios if s["kind"] in args.kind]
    if args.needs:
        scenarios = [s for s in scenarios if any(c[args.needs]["text"] is None for c in s["cases"])]
    if args.stats:
        print(json.dumps(stats(scenarios), indent=2, sort_keys=True))
        return 0
    if args.limit:
        scenarios = scenarios[: args.limit]
    if not scenarios:
        print("No scenarios match.", file=sys.stderr)
        return 1
    if args.format == "json":
        print(json.dumps(scenarios, indent=2, sort_keys=True, ensure_ascii=False))
    elif args.format == "text":
        print("\n\n".join(render_text(s) for s in scenarios))
    else:
        for s in scenarios:
            print(json.dumps(s, sort_keys=True, ensure_ascii=False))
    return 0

