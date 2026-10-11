# Mega Launcher, Multiscale, Strong Jaw and Sheer Force

| Ability | Local ID | Behavior | Newly supported Mega |
| --- | --- | --- | --- |
| Mega Launcher | 130 | 50% power boost to aura/pulse attacks | Blastoise |
| Multiscale | 131 | Halves move damage at full HP | Dragonite |
| Strong Jaw | 132 | 50% power boost to biting attacks | Sharpedo |
| Sheer Force | 133 | 30% power boost, removes eligible added effects | Camerupt |

Mega Launcher affects Aura Sphere, Dark Pulse, Dragon Pulse and Water Pulse.
Heal Pulse and later-generation moves are absent from this Platinum move set;
this expansion does not add them. Strong Jaw affects Bite, Crunch, Hyper Fang,
Poison Fang and the three elemental fangs. Super Fang retains fixed damage.
Both modifiers use nearest rounding, ties down, for base power.

Multiscale applies after STAB and type effectiveness in the shared battle/AI
calculation. It handles positive AI damage and negative battle damage, never
turning a damaging hit into zero. Mold Breaker bypasses it; ability suppression
also disables it. Each hit checks current HP, so later hits of a multi-hit move
normally get no protection after the first hit. Healing to full restores the
protection. Struggle damage is reduced; its recoil is unchanged. Native fixed
and reactive damage scripts skip this modifier, as do weather, hazards and status.

Sheer Force uses a reviewed list of Platinum move effects, including guaranteed
status/stat changes, flinches, user stat boosts, elemental fangs, Secret Power,
Flare Blitz and Volt Tackle. The power modifier is 5325/4096, nearest rounding,
ties down. Status moves, Fling's item effects, recoil alone, self stat penalties,
Skull Bash's charging boost and screen removal are unaffected. Combined native
recoil/status scripts dispatch ordinary recoil while suppressing only status.
Charging turns, high critical ratios, draining, thawing and move recoil remain.

Only qualifying moves suppress Life Orb recoil, Shell Bell healing and Color
Change. Life Orb's damage boost remains. These checks cover ordinary and pivot
item dispatch, and extra King's Rock/Razor Fang flinches are suppressed for
qualifying moves. Contact abilities and other damage-triggered items continue.
The effective native ability accessor respects suppression and ability changes.
Trainer damage scoring uses the same power and Multiscale helpers.

The four forms have matching stones (489–492), sprites (536–539), catalog stats,
types and abilities, with temporary battle transformation and shared trainer
rules. There are 60 supported forms and 3 excluded forms. Heatran and Darkrai
remain excluded pending confirmed abilities. The prepared player remains Intimidate Staraptor
holding Staraptite; the bag includes all other 59 supported stones.

## Verification

`make rom` and Fairy checks passed. `test_four_mega_abilities.py` executes the
native helpers, secondary dispatch, type-chart damage and after-move item state
machine with mocked engine services. It covers eligibility, rounding, ability
suppression, recoil preservation, item interactions, full/damaged HP, signed
damage, fixed damage and Mold Breaker. Shared Mega dispatch/species tests cover
all 60 forms. `test_mega_residency.py` checks permanent ARM9 residency against
the actual link map. Raw and DeSmuME saves pass native CRC/party/inventory checks.
No emulator battle session was run for this expansion.

## References

The ability multipliers and trigger rules follow
[Pokémon Showdown's ability implementations](https://github.com/smogon/pokemon-showdown/blob/master/data/abilities.ts).
[Sheer Force's interaction reference](https://bulbapedia.bulbagarden.net/wiki/Sheer_Force)
was used to check retained recoil and skipped after-move effects. Form data,
sprites and icons use the same pinned sources and retained credits as
[the complete Mega catalog](mega-catalog.md).
