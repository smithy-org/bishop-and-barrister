#!/usr/bin/env python3
"""Measure judge.py scenarios' parse against hand labels: how often its situation and outcome match the ruling.

labels.json holds, for a sample of official rulings, where each case's situation and expected outcome sit in the
ruling's text, as character offsets. The rulings themselves are read from your own record (judge.py build), found
by their text's SHA-256, so no Wizards text is kept in the repository.

    python evals/scenarios/check.py            # the summary
    python evals/scenarios/check.py --misses   # and every case that doesn't match

A labelled case is compared with the parsed case closest to it (token F1 over both fields). Its outcome matches when
their outcomes have a token F1 of at least 0.8; its situation matches when their situations do too (or both are
empty). Every parsed field is also checked to be
an exact excerpt of the ruling.
"""

import argparse
import json
import re
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "plugin" / "skills" / "bishop-and-barrister" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import scenarios  # noqa: E402

THRESHOLD = 0.8


def tokens(text: str | None) -> list[str]:
    """Split text into lower-case word tokens."""
    return re.findall(r"\w+", (text or "").lower())


def f1(a: str | None, b: str | None) -> float:
    """Token F1 of two texts; two empty texts score 1."""
    ta, tb = tokens(a), tokens(b)
    if not ta and not tb:
        return 1.0
    common = sum(min(ta.count(t), tb.count(t)) for t in set(ta))
    if not common:
        return 0.0
    p, r = common / len(ta), common / len(tb)
    return 2 * p * r / (p + r)


def cut(text: str, span: list[int] | None) -> str | None:
    """Return the labelled excerpt, or None for an empty field."""
    return text[span[0]:span[1]] if span else None


def main() -> int:
    """Compare the parse with the labels and print the match rates.

    Returns:
        0, or 1 when the record lacks some labelled ruling.
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--misses", action="store_true", help="print every labelled case that doesn't match")
    args = parser.parse_args()

    labels = json.loads((Path(__file__).parent / "labels.json").read_text(encoding="utf-8"))["labels"]
    vocab = scenarios.Vocabulary()
    names = scenarios.Names(scenarios.card_table(), vocab.cr_words, vocab.cr_terms)
    rulings = {}
    for r in scenarios.official_rulings():
        rulings.setdefault(scenarios.sha256_text(r["comment"]), r)
    missing = [lab["text_sha256"] for lab in labels if lab["text_sha256"] not in rulings]
    if missing:
        print(f"{len(missing)} labelled ruling(s) aren't in your record (judge.py build updates it).", file=sys.stderr)

    sets = sorted({lab.get("set", "dev") for lab in labels}, key=lambda n: (n != "holdout", n))
    for name in sets:
        report(name, [lab for lab in labels if lab.get("set", "dev") == name], rulings, names, vocab, args.misses)
    return 1 if missing else 0


def report(name: str, labels: list[dict], rulings: dict, names, vocab, misses: bool) -> None:
    """Compare one set of labels with the parse and print its match rates.

    Args:
        name: The set: "holdout" (never used to tune the parse) or "dev" (the parse was tuned on it).
        labels: The set's labels.
        rulings: The record's official rulings, by their text's SHA-256.
        names: The card names.
        vocab: The CR's mechanics and glossary.
        misses: Print every labelled case that doesn't match.
    """
    totals = {"cases": 0, "outcome": 0, "situation": 0, "both": 0, "rulings": 0, "rulings_all": 0, "excerpts": 0, "verbatim": 0}
    by_kind: dict[str, list[int]] = {}
    for lab in labels:
        ruling = rulings.get(lab["text_sha256"])
        if not ruling:
            continue
        s = scenarios.build(ruling, names, vocab)
        text = ruling["comment"]
        for case in s["cases"]:
            for field in scenarios.FIELDS:
                if case[field]["text"] is not None:
                    totals["excerpts"] += 1
                    totals["verbatim"] += case[field]["text"] in text
        all_ok = True
        for want in lab["cases"]:
            out, sit = cut(text, want["expected_outcome"]), cut(text, want["situation"])
            # The parsed case closest on both fields: two cases of one ruling can share an outcome.
            best = max(s["cases"], key=lambda c: (f1(c["expected_outcome"]["text"], out) + f1(c["situation"]["text"], sit)))
            o_ok = f1(best["expected_outcome"]["text"], out) >= THRESHOLD
            s_ok = o_ok and f1(best["situation"]["text"], sit) >= THRESHOLD and (best["situation"]["text"] is None) == (sit is None)
            totals["cases"] += 1
            totals["outcome"] += o_ok
            totals["situation"] += s_ok
            totals["both"] += o_ok and s_ok
            all_ok &= o_ok and s_ok
            by_kind.setdefault(lab["kind"], [0, 0])[0] += 1
            by_kind[lab["kind"]][1] += o_ok and s_ok
            if misses and not (o_ok and s_ok):
                print(f"- {s['id']} ({lab['kind']})\n  ruling:  {text}\n  label:   S={sit!r}\n           O={out!r}\n"
                      f"  parsed:  S={best['situation']['text']!r}\n           O={best['expected_outcome']['text']!r}\n")
        totals["rulings"] += 1
        totals["rulings_all"] += all_ok

    def pct(a: int, b: int) -> str:
        return f"{a}/{b} ({100 * a / b:.0f}%)" if b else "0/0"

    print(f"== {name}" + (" (never used to tune the parse)" if name == "holdout" else " (the parse was tuned on these)"))
    print(f"Rulings checked: {totals['rulings']} of {len(labels)} labelled")
    print(f"Parsed excerpts that are verbatim in the ruling: {pct(totals['verbatim'], totals['excerpts'])}")
    print(f"Labelled cases whose outcome matches: {pct(totals['outcome'], totals['cases'])}")
    print(f"... and whose situation matches too: {pct(totals['both'], totals['cases'])}")
    print(f"Rulings with every case matching: {pct(totals['rulings_all'], totals['rulings'])}")
    for kind, (n, ok) in sorted(by_kind.items()):
        print(f"  {kind}: {pct(ok, n)} of cases match fully")
    print()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
