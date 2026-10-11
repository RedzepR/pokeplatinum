# Normal-move conversion abilities

The battle engine now supports the five abilities that convert Normal moves:

| Ability | Converted type | Local ability ID | Newly supported Megas |
| --- | --- | --- | --- |
| Aerilate | Flying | 125 | Pinsir, Salamence |
| Pixilate | Fairy | 126 | Gardevoir, Altaria |
| Refrigerate | Ice | 127 | Glalie |
| Galvanize | Electric | 128 | None of the current Gen 1–4 Megas |
| Dragonize | Dragon | 129 | Feraligatr |

Converted damaging moves receive the modern 20% power boost (4915/4096,
rounded to nearest, ties down). Physical, special, contact, non-contact and
variable-power moves share the same calculation. Already non-Normal moves
are neither converted nor boosted. Status moves get the converted type but
no damage multiplier. Fixed-damage moves retain their fixed damage while
using the converted type for immunity checks.

Struggle is unaffected. Hidden Power, Weather Ball, Judgment and Natural Gift
retain their own typing and receive no conversion boost. Normalize retains
its existing Platinum behavior and does not gain a new power boost.

The shared effective-type helper is used by damage, STAB/type effectiveness,
absorption abilities, Lightning Rod/Storm Drain redirection, accuracy and
post-hit checks, Color Change, trainer AI and move-button icons/colors.
It reads the effective ability through the native accessor, so ability
suppression, Trace, Skill Swap and Role Play use the same battle mechanics.
The active move buttons reflect the current ability; selecting Mega does not
preview the future ability before the transformation happens.

Trainer damage evaluation can already supply a converted type. The power
modifier also checks the original move type so these evaluations receive
exactly one conversion boost. Trainer type calculation now resolves the
original-type marker before applying an ability, preserving non-Normal moves
and giving Weather Ball a deterministic Normal type when no weather applies.

The catalog now has **60 supported Mega forms**, including four unlocked by
[the next ability expansion](four-mega-abilities.md). The six newly supported forms have
matching stones, full front/back sprites, stats, types, weights, and abilities.
The starter fixture automatically supplies all supported stones, and the
prepared save holds Staraptite with the other 59 stones in its bag.
See [the complete Mega catalog](mega-catalog.md) for supported and missing forms.

## Verification

`make rom` passed, including the existing Fairy chart and species checks.
`tools/tests/test_type_conversion_abilities.py` compiles the actual conversion,
power, native type chart, effectiveness and trainer type helpers. It checks
all five abilities, normal/status/special moves, variable power, rounding,
non-Normal moves, native immunities, suppression and dynamic-type exceptions.
The Mega dispatch/species-data checks cover all 60 supported forms, and the
prepared raw/DeSmuME save passes native CRC, party and all-stone checks.
No additional emulator battle sessions were run for this change.

## References

Modern conversion exceptions and fixed-point power rules were checked against
[Pokémon Showdown's ability implementations](https://github.com/smogon/pokemon-showdown/blob/master/data/abilities.ts).
The [Aerilate reference](https://bulbapedia.bulbagarden.net/wiki/Aerilate)
distinguishes its old Gen 6 30% bonus from its modern 20% bonus.
[Dragonize](https://bulbapedia.bulbagarden.net/wiki/Dragonize_(Ability)) likewise
converts Normal moves and gives a 20% boost.

Sprites and stone icons use the same pinned hg-engine revision and retained
credits as the catalog expansion. Shiny Mega palettes still use normal colors.
