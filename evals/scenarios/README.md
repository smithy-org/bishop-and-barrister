# Scenario parse quality

Checks how often `judge.py scenarios` cuts an official ruling into the situation and expected outcome the ruling
actually states (`plugin/skills/bishop-and-barrister/reference/scenarios.md`).

```bash
python evals/scenarios/check.py            # needs your record: judge.py build, and sources.py update
python evals/scenarios/check.py --misses   # and every labelled case that doesn't match
```

`labels.json` holds, for each sampled ruling, its text's SHA-256 and the character offsets of each case's
situation and expected outcome. The rulings are read from your own record, so no Wizards text is stored here.

- **Labels.** Written by Claude, as a separate agent given only the format's definition and the ruling texts,
  never the parser's output; then converted to offsets. One labeller, not several: treat small differences as
  noise.
- **Sets.** `dev`: 120 distinct ruling texts (50 interaction, 50 mechanic, 20 clarification); the parse was
  tuned on these. `holdout`: 60 more (25, 25, 10), labelled after the tuning and never used for it. The
  holdout figure is the one to quote.
- **A match.** Each labelled case is compared with the parsed case closest to it. Its outcome matches at a token
  F1 of 0.8 or more; its situation matches when the situations do too, or both are empty.

## Latest result, 2026-12-06

Scryfall rulings file of 2026-10-25, CR effective September 25, 2026.

| Set     | Rulings | Cases | Outcome matches | Situation and outcome match | Rulings fully matching |
| ------- | ------- | ----- | --------------- | --------------------------- | ---------------------- |
| holdout | 60      | 89    | 88 (99%)        | 87 (98%)                    | 58 (97%)               |
| dev     | 120     | 181   | 179 (99%)       | 178 (98%)                   | 117 (98%)              |

Every parsed field was an exact excerpt of its ruling (432 of 432). Before tuning, the dev set matched 88% of
cases fully. The misses left: a condition that runs on past a comma ("If X is cast on a spell, then Y is cast on
that spell, ..."), a condition in the middle of a sentence ("This means that if..."), and a sentence that opens
with a word the parse doesn't read as a condition ("As a spell resolves, if...").

The check measures the cut into cases, not the kinds: whether a ruling names a second card is a separate
question, decided by exact names (see the reference page).
