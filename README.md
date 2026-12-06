<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/bb-lockup-dark-bg.svg">
    <img src="assets/bb-lockup-light-bg.svg" alt="Bishop &amp; Barrister" width="440">
  </picture>
</h1>

<p align="center">
  Magic: The Gathering rules answers from the official documents, with citations, for Claude.
</p>

<p align="center">
  <a href="https://github.com/smithy-org/bishop-and-barrister/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/smithy-org/bishop-and-barrister"></a>
  <a href="https://github.com/smithy-org/bishop-and-barrister/actions/workflows/tests.yml"><img alt="Tests" src="https://github.com/smithy-org/bishop-and-barrister/actions/workflows/tests.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="Licence: Apache 2.0" src="https://img.shields.io/badge/licence-Apache%202.0-blue"></a>
  <a href="https://ko-fi.com/pjderouen"><img alt="Tip on Ko-fi" src="https://img.shields.io/badge/Ko--fi-tip-FF5E5B?logo=kofi&amp;logoColor=white"></a>
</p>

<p align="center">
  English · <a href="README-de.md">Deutsch</a> · <a href="README-es.md">Español</a> · <a href="README-fr.md">Français</a> · <a href="README-it.md">Italiano</a> · <a href="README-ja.md">日本語</a>
</p>

A Claude skill that answers Magic: The Gathering rules questions from the official Comprehensive Rules and
current Oracle card text instead of from memory, and cites the rules it relies on.

> **You:** I have `[[Blood Moon]]` out. Does my opponent's `[[Urborg, Tomb of Yawgmoth]]` still make their
> lands Swamps?
>
> **Claude:** No. `[[Blood Moon]]` turns it into a Mountain, and a land set to a basic land type loses its other
> abilities (305.7). Both effects apply in layer 4 (613.1d); because one removes the other, `[[Blood Moon]]`
> applies first (613.8a), so no land becomes a Swamp.

## Contents

- [Features](#features)
- [Requirements](#requirements)
- [How it works](#how-it-works)
- [Installation](#installation)
- [Usage](#usage)
- [Future plans](#future-plans)
- [Support](#support)
- [Licence](#licence)
- [Fan Content](#fan-content)

## Features

- **Cited answers.** Every answer names its rules (`704.5g`, not "the state-based action rule").
- **Always current.** Oracle text, rulings and legality come live from [Scryfall](https://scryfall.com); the
  rules documents update on request.
- **Tournament-ready.** The MTR, IPG and JAR, cited by section and date, with Regular and Competitive REL kept
  apart.
- **Eleven formats.** Commander, Brawl, Oathbreaker, Standard, Pioneer, Modern, Legacy, Vintage, Pauper, Draft
  and Sealed.
- **Honest when unsettled.** If nothing official decides a question, it says so and points you to a judge.
- **Challenges.** Dispute an answer before five adversarial judges; only a unanimous case enters your record.
  See [CHALLENGE.md](plugin/skills/bishop-and-barrister/CHALLENGE.md).
- **Test scenarios.** Official rulings that name two cards, or a card and a mechanic, exported as
  structured interaction tests for rules engines, the ruling verbatim beside them. See
  [scenarios.md](plugin/skills/bishop-and-barrister/reference/scenarios.md).
- **Local.** Your rulings record and documents stay on your machine.

## Requirements

- Claude Code, or claude.ai with code execution turned on.
- Python 3.10 or later, and git.
- [`pypdf`](https://pypi.org/project/pypdf/) for the tournament documents (`pip install pypdf`).

## How it works

Sources are ranked by authority, and the skill reads them in order:

| Level | Source |
| ----- | ------ |
| 1 | The Comprehensive Rules, Oracle text and Wizards' official rulings |
| 2 | The tournament documents (MTR, IPG, JAR), and rules binding for one format |
| 3 | Informal posts by Wizards staff: on X, Bluesky or Discord, and articles that aren't rules documents |
| 4 | Judges' and community consensus, and Scryfall's own notes |
| 5 | Rules you introduced by challenge, which never override level 1 |

Forums and AI-written summaries are never sources ([`trusted-sources.json`](plugin/skills/bishop-and-barrister/reference/trusted-sources.json)).
Nothing Claude answers is recorded: your rulings record in `~/.claude/bishop-and-barrister/` starts with the
official rulings and grows only through challenges, and flags any rule whose sources change.

**Bishop.** Rules questions with known answers, asked with and without the skill and graded against the
official rules (share of checks passed, latest run of each group; details in
[`evals/BASELINE.md`](evals/BASELINE.md)):

|                                     | Claude on its own | With Bishop & Barrister |
| ----------------------------------- | ----------------- | ----------------------- |
| All questions (30)                  | 68%               | **100%**                 |
| Cards newer than Claude's training  | 39%               | **100%**                |
| Tournament penalties and fixes      | 52%               | **100%**                |
| Answers citing real rules that fit  | 57%               | **100%**                |

**Barrister.** A rule enters your record only through a challenge, and that process is written in
[Lean 4](https://lean-lang.org), a functional language whose compiler checks mathematical proofs. 23 theorems
are checked on every build; if one breaks, nothing ships.

```mermaid
flowchart TD
  A[You state your case] --> B[A clerk writes the brief]
  B --> C[You confirm it]
  C --> D[Five judges attack it, blind to each other]
  D --> E[A script checks every quote against the rules]
  E -->|an attack stands| F[You answer it]
  E -->|nothing stands| G[The judges settle, each with evidence]
  F -->|you revise the case| D
  F -->|you stand by it| G
  G -->|one or two unconvinced| D
  G -->|three or more unconvinced| R[Refused: the official answer stands]
  G -->|all five convinced| O[One judge writes the Opinion of the Court]
  O --> J{All five join it?}
  J -->|yes| I[The rule enters your record]
  J -->|not yet| O
  J -->|not after two revisions| R
```

A **clerk** puts your argument into numbered facts and steps that each quote one source, and a **verifier**
script checks every quote against the rules it cites. Each of the five judges has a different lens, so they don't
all make the same mistake; they work in parallel and can't see each other's work until all five have filed:

1. **The rulebook.** Reads every cited rule in full for conditions the case skips, exceptions and later rules.
   In one eval case it found that "the first player to lose chooses" breaks in team games, where an early loser
   can still win (104.2c).
2. **Cards and rulings.** Reads card wording word by word, since card text overrides the rules, and looks for
   official rulings on similar cards that point the other way.
3. **Game-state simulation.** Plays the situation out step by step: the stack, priority, triggers,
   state-based actions, layers.
4. **Counterexamples and logic.** Finds other situations the rule gets wrong, and gaps in the argument.
5. **Tournament documents and formats.** Checks whether a format or event level changes the answer, or a
   tournament rule already settles it.

The theorems guarantee:

- **No unearned rule:** all five judges convinced with evidence, every quote verified, no conflict with the
  official rules, and one opinion all five join.
- **No peeking:** a judge can't see the others' work from the round in progress.
- **Deterministic:** the same record gives the same result on every device.
- **Final:** a rule, once introduced, can't be undone by the process.
- **Nothing stuck or lost:** every open challenge names who acts next, and conflicting edits are caught.

The proofs cover the process, not Magic's rules; everyday answers rest on the cited documents.

## Installation

### Claude Code

```
/plugin install bishop-and-barrister --marketplace https://github.com/smithy-org/bishop-and-barrister.git
```

Then start a new session. On Claude Code before 2.1.275, run
`/plugin marketplace add https://github.com/smithy-org/bishop-and-barrister.git` first, then
`/plugin install bishop-and-barrister@smithy-org`. Use the full HTTPS address: the short `owner/repo` form
clones over SSH and fails without a GitHub SSH key.

### claude.ai

1. Download `bishop-and-barrister.zip` from the
   [latest release](https://github.com/smithy-org/bishop-and-barrister/releases/latest). (GitHub's "Download
   ZIP" won't work: claude.ai needs the folder named `bishop-and-barrister`.)
2. Turn on Settings, Capabilities, "Code execution and file creation".
3. Upload the zip under Skills on the same page.

Not yet tested on claude.ai; the skill needs to reach scryfall.com, media.wizards.com and github.com.

### The rules documents

Claude downloads the Comprehensive Rules and the tournament documents the first time it needs them, into
`~/.claude/bishop-and-barrister/documents/`.

## Usage

Ask the way you'd ask a judge; the skill loads by itself:

- "Does deathtouch plus trample let me assign 1 damage to the blocker?"
- "With `[[Humility]]` and `[[Opalescence]]` both out, what are the creatures' power and toughness?"
- "At Competitive REL, what's the penalty for drawing an extra card?"

If an answer has no citations, call it by name: `/bishop-and-barrister:bishop-and-barrister <question>`.

- **New rules release?** Ask Claude to "check the Bishop & Barrister rules documents for updates".
- **Disagree with an answer?** Say "I want to challenge that ruling". Claude states the cost first: a challenge
  uses up to a few million tokens. Details in [CHALLENGE.md](plugin/skills/bishop-and-barrister/CHALLENGE.md).

## Future plans

Depending on interest: **cloud upload**, to keep your rulings record in step across devices, and a **social
rules platform**, to share and settle rulings with other players. Interested? Say so in an
[issue](https://github.com/smithy-org/bishop-and-barrister/issues).

## Support

Free, always. If it settles an argument at your table, you can leave an optional tip of any amount on
[Ko-fi](https://ko-fi.com/pjderouen); it unlocks nothing. Report bugs and wrong answers as
[issues](https://github.com/smithy-org/bishop-and-barrister/issues).

## Licence

[Apache License 2.0](LICENSE). Redistributions must keep the [NOTICE](NOTICE), which carries the Fan Content
statement below. The licence covers this project's own code and text, not Wizards of the Coast's materials or
Scryfall's data.

## Fan Content

Bishop & Barrister is unofficial Fan Content permitted under the Fan Content Policy. Not approved/endorsed by
Wizards. Portions of the materials used are property of Wizards of the Coast. ©Wizards of the Coast LLC.

Card data and rulings come from [Scryfall](https://scryfall.com), which is not affiliated with this project.
