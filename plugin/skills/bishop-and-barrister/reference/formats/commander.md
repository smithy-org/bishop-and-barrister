---
checked: 2026-10-26
sources:
  cr: September 25, 2026
---

# Commander

| Rule             | Value                                                                               | Source (level)        |
| ---------------- | ----------------------------------------------------------------------------------- | --------------------- |
| Deck             | Exactly 100 cards, including the commander                                          | CR 903.5a (1)         |
| Copies           | One of each card, basic lands excepted                                              | CR 903.5b (1)         |
| Colors           | Every card within the commander's color identity                                    | CR 903.4, 903.5c (1)  |
| Sideboard        | None                                                                                | CR 903.5e (1)         |
| Starting life    | 40                                                                                  | CR 103.4c (1)         |
| Commander damage | A player dealt 21 or more combat damage by the same commander over the game loses   | CR 903.10a (1)        |

- **The command zone:** the commander starts there (CR 103.2c, 903.6). Casting it from there costs {2} more for
  each earlier time that player cast it from the command zone *that game* (903.8). If it goes to the graveyard
  or exile, its owner may move it to the command zone the next time state-based actions are checked (903.9a).
  If it would go to its owner's hand or library, they may put it into the command zone instead, a replacement
  effect (903.9b).
- **Mulligans:** under the CR the first mulligan is free only in a multiplayer game (CR 103.5c). A two-player
  Commander game gets no free mulligan. Commander is usually multiplayer: see `matches.md`.
- **Each game starts fresh:** life totals, commander tax and commander damage all reset between games of a
  match (CR 903.6, 903.8, 903.10a count "that game").
- **Banned list:** Commander's is kept by Wizards (magic.wizards.com/en/formats/commander, level 1); `card.py`
  reports a card's Commander legality.
- Starting a game and matches: `matches.md`.

## Brackets

Checked 2026-12-23 against the "Commander Brackets Beta Update" of December 14, 2026
(magic.wizards.com/en/news/announcements/commander-brackets-beta-update-december-14-2026, level 1). Still a beta.
Wizards' next check-ins are March 8, June 21, October 4 and December 13, 2027: after one, check the page again.

**Brackets are not deck legality.** Wizards calls them descriptions of what to expect, not rules, for the talk
before a game; the table can agree otherwise. A deck that breaks its bracket's line is still a legal deck. Match
the deck to the bracket's intent as well as to its card limits.

| Bracket         | Turns before losing | Game Changers                               | More than one extra turn | Two-card combos | Mass land denial |
| --------------- | ------------------- | ------------------------------------------- | ------------------------ | --------------- | ---------------- |
| 1 Exhibition    | About nine          | None                                        | Not intended             | No              | No               |
| 2 Battlecruiser | About eight         | None                                        | Not intended             | No              | No               |
| 3 Clash         | About seven         | Up to three, none of them permanent fast mana | Not intended           | No              | No               |
| 4 High-Power    | About five          | Up to six, at most three permanent fast mana | Yes                     | Yes             | No               |
| 5 Unlimited     | No expectation      | No limit                                    | Yes                      | Yes             | Yes              |

- **Extra turns:** the question is whether the player intends to take more than one extra turn. One extra-turn
  card is usually fine; two, or one in a deck built to reuse it, is not.
- **Two-card combos:** what counts is a combo the player meant to have. One that needs an opponent's card, or that
  comes up by accident, doesn't break the line. Bracket 3's old "before turn six" wording is gone.
- **Bracket 5** joins the former Brackets 4 (Optimized) and 5 (cEDH). It includes cEDH but isn't only cEDH.
  Brackets 2 and 3 were called Core and Upgraded.
- **Sol Ring** is not a Game Changer.

The Game Changers, 59 cards, by Wizards' category:

- **Disruption (17):** Aura Shards; Braids, Cabal Minion; Cyclonic Rift; Drannith Magistrate; Farewell; Fierce
  Guardianship; Force of Will; Glacial Chasm; Grand Arbiter Augustin IV; Humility; Narset, Parter of Veils; Notion
  Thief; Opposition Agent; Orcish Bowmasters; Teferi's Protection; Tergrid, God of Fright; The Tabernacle at
  Pendrell Vale
- **Tutors (15):** Crop Rotation; Demonic Consultation; Demonic Tutor; Enlightened Tutor; Entomb; Gamble; Gifts
  Ungiven; Imperial Seal; Intuition; Mystical Tutor; Natural Order; Survival of the Fittest; Tainted Pact; Vampiric
  Tutor; Worldly Tutor
- **Resource advantage (11):** Bolas's Citadel; Field of the Dead; Griselbrand; Jeska's Will; Mana Drain;
  Necropotence; Rhystic Study; Seedborn Muse; Smothering Tithe; Sylvan Primordial; The One Ring
- **Permanent fast mana (12):** Ancient Tomb; Chrome Mox; Gaea's Cradle; Gemstone Caverns; Grim Monolith; Lion's Eye
  Diamond; Mana Vault; Mishra's Workshop; Mox Amber; Mox Diamond; Mox Opal; Serra's Sanctum
- **Combo pieces (4):** Ad Nauseam; Displacer Kitten; Thassa's Oracle; Underworld Breach

Added on December 14, 2026: Demonic Consultation, Displacer Kitten, Entomb, Gemstone Caverns, Griselbrand, Mana
Drain, Mox Amber, Mox Opal, Sylvan Primordial and Tainted Pact. Removed: Biorhythm, Coalition Victory, Consecrated
Sphinx and Panoptic Mirror.
