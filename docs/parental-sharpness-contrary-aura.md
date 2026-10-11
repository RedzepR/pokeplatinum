# Parental Bond, Sharpness, Contrary and Aura Guard

Ability IDs 137–140 append to the existing table. The mechanics apply to both
players and trainers, with names and descriptions available in the summary.

| Added form | Ability | Stone | Item ID | Sprite index |
| --- | --- | --- | --- | --- |
| Mega Kangaskhan | Parental Bond | Kangaskhanite | 502 | 549 |
| Mega Absol Z | Sharpness | Absolite Z | 503 | 550 |
| Mega Staraptor | Contrary | Staraptite | 504 | 551 |
| Mega Lucario Z | Aura Guard | Lucarionite Z | 505 | 552 |

60 forms are supported. Mega Rayquaza remains excluded at the user's request.
Mega Victreebel, Heatran and Darkrai also remain excluded. Regular Mega Absol
still uses Magic Bounce and Absolite (500), and regular Mega Lucario retains
Adaptability and Lucarionite (113).

## Sharpness

The 1.5× base-power modifier uses reviewed move membership, independent of
contact flags. All sixteen supported slicing moves are boosted:

- Aerial Ace, Air Cutter, Air Slash, Cross Poison
- Crush Claw, Cut, Dragon Claw, Fury Cutter
- Leaf Blade, Metal Claw, Night Slash, Psycho Cut
- Razor Leaf, Shadow Claw, Slash, X-Scissor

Crush Claw, Dragon Claw, Metal Claw and Shadow Claw use the current Champions
classifications. Air Cutter, Air Slash, Psycho Cut and Razor Leaf qualify despite
not making contact. False Swipe, Dragon Rush, Crabhammer, Drill Peck, Scratch and
Swords Dance do not qualify. Native Platinum move power and other move properties
are retained. The shared calculation also benefits trainer AI damage evaluation.
The reviewed sets are recorded in `res/battle/ability_move_lists.json`, and the
host test independently checks every native move against the expected set.

## Parental Bond

Eligible damaging moves use the native multi-hit loop: a full-strength first hit
and a second hit with 25% calculated damage. Accuracy and PP are checked once;
each hit gets its own critical roll, damage, secondary effects and contact effects.
Native per-hit damage handles Substitute, drain and HP-based defenses.
Guaranteed self-stat changes apply once after both hits, so Superpower does not
reduce the child hit’s Attack. Recoil applies once to combined actual damage;
Struggle’s fixed HP recoil also applies once. Early knockouts retain these effects.
The loop stops on fainting, sleep or disruption. After-move items remain in their
native position after the whole attack. Secret Power's environmental secondary
is applied only on the child hit. Fixed-damage moves retain native fixed damage
on both hits; calculated damage, including Struggle, uses the quarter modifier.

Status moves, existing multi-hit moves, charging moves, Future Sight/Doom Desire,
Endeavor, Explosion/Selfdestruct, Fling, Rollout and Ice Ball are excluded. Spread
moves qualify only when there is exactly one living target. Ability suppression
prevents a new Parental Bond attack. A move that already began its two-hit sequence
retains that sequence if the ability changes between hits.

## Contrary and Aura Guard

Contrary reverses actual stat deltas before applying limits, animation and message
selection. Superpower raises Attack/Defense, reflected Growl raises Attack, and
ordinary boosts become drops. It covers all seven stages, immediate Intimidate,
multi-stat moves, Acupressure, berries, X items and Belly Drum. Stat copies, swaps,
resets and Anger Point's direct maximum assignment retain their native behavior.
Stockpile stores signed deltas in its existing three-bit fields, so cancellation
restores the correct amounts even after the user's ability changes. Suppression
and Mold Breaker are respected; reversing a drop does not bypass Substitute.

Aura Guard halves calculated damage from contact moves, including Grass Knot
and Struggle. Non-contact physical moves retain their
ordinary damage. It respects suppression and Mold Breaker; fixed-damage moves
retain their native damage behavior. Both damage modifiers preserve minimum one
and signed damage, while keeping zero damage at zero.

## Test save and rival

The save has a level 5 ordinary Staraptor with Intimidate, holding Staraptite:
Superpower, Growl, Wing Attack and Roost. It has Hardy nature, 31 IVs, no EVs,
135 experience, and HP/Atk/Def/Spe/SpA/SpD of 25/18/13/16/11/11. All other 59
supported stones are in the Items pocket. The previous Altaria battery/raw saves
are backed up in `backup-before-staraptor-test/`; the DeSmuME footer is preserved.
The optional SELECT-New-Game fixture now creates the same starter and moves.

All three Route 201 rival variants have ordinary level 5 Absol holding Absolite,
with Night Slash, Quick Attack, Taunt and Swords Dance. It automatically becomes
regular Mega Absol with Magic Bounce on its first attack turn. Talk to Barry for
the repeatable test battle. Mega Evolve Staraptor, then use Growl to see it bounce
back and raise your Attack; use Superpower to raise your Attack and Defense.

`make rom` and the native host tests pass. Tests cover all 468 native moves for
Sharpness, stat reversal/messages/bounds/suppression/Mold Breaker, reflected Growl,
Acupressure and Stockpile cancellation, Parental Bond's real hit loop and damage,
and Aura Guard's contact and fixed-damage rules. Existing Mega/data/ability checks
also pass. ARM9 linker residency, packaged archives and save CRC/party/inventory
checks pass. No emulator battle session was run for this addition.

## References and assets

Behavior follows [Showdown's abilities](https://github.com/smogon/pokemon-showdown/blob/master/data/abilities.ts),
[base move flags](https://github.com/smogon/pokemon-showdown/blob/master/data/moves.ts)
and [Champions overrides](https://github.com/smogon/pokemon-showdown/blob/master/data/mods/champions/moves.ts),
reviewed October 11, 2026. Form data and graphics use the pinned sources and
retained [hg-engine credits](credits/hg-engine-CREDITS-mega-expansion.md) in
[the complete catalog](mega-catalog.md). Kangaskhan's unused male slots copy its
female sprites. Shiny Mega palettes currently match normal palettes.
