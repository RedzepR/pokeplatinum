# Magic Bounce, Sand Force and Prankster

Ability IDs 134–136 extend the existing table without moving older IDs. Names
and descriptions are available in the summary. The shared battle mechanics apply
to any Pokémon with these abilities, including NPCs.

Magic Bounce reflects eligible status moves automatically using Platinum's native
Magic Coat retargeting command and a new ability message. It does not consume PP
or add Pressure costs for the reflecting Pokémon. Reflected moves cannot be
reflected again. It respects ability suppression, Mold Breaker, fainting and
semi-invulnerability. Side-targeting hazards can be reflected by either living
opponent in doubles. Reflectable flags now also cover Taunt, Disable, Encore,
Torment, Spite, Heal Block, Embargo, Foresight, Odor Sleuth, Miracle Eye, Defog,
Roar, Whirlwind, Spikes, Toxic Spikes and Stealth Rock; Magic Coat gains the same
expanded move coverage.

Sand Force boosts Rock, Ground and Steel move power by 30% while sandstorm is
active and protects its holder against sandstorm damage. The shared damage
calculation uses the move's resolved type; Cloud Nine and Air Lock disable the
weather boost. Fixed-damage moves retain their existing damage behavior.

Prankster adds one priority stage to status moves. Mega Evolution happens before
priority calculation, so Mega Banette benefits on its first Mega turn. Native
priority brackets, speed, Trick Room and Quick Claw still determine order.
Modern Dark-type immunity applies to opposing recipients of boosted moves,
including damaging moves called by status moves and Ghost-type Curse. Dark allies,
self-targeting moves and side-targeting hazards are exempt. Perish Song checks each
recipient. Magic Bounce removes Prankster provenance; Magic Coat used by a
Prankster Pokémon can still be blocked by Dark opponents.

| Added form | Ability | Stone | Item ID |
| --- | --- | --- | --- |
| Mega Clefable | Magic Bounce | Clefablite | 496 |
| Mega Steelix | Sand Force | Steelixite | 497 |
| Mega Sableye | Magic Bounce | Sablenite | 498 |
| Mega Banette | Prankster | Banettite | 499 |
| Mega Absol | Magic Bounce | Absolite | 500 |
| Mega Garchomp | Sand Force | Garchompite | 501 |

Mega Garchomp Z remains form 2 with Levitate and its existing stone. The catalog
now contains 60 supported forms and 3 exclusions. These six entries use the same
pinned stats and hg-engine asset revision credited in [mega-catalog.md](mega-catalog.md).
Ability behavior was reviewed against [Pokémon Showdown's implementation](https://github.com/smogon/pokemon-showdown/blob/master/data/abilities.ts).

The current packaged save has Intimidate Staraptor holding Staraptite and Barry
with Magic Bounce Mega Absol. All 60 supported stones are included: one held and
59 in the Items pocket. The earlier Altaria save added these six stones.
The prior save files are preserved in `backup-before-bounce-sand-prankster/`.

`test_bounce_sand_prankster.py` compiles real native handlers and checks reflection,
doubles hazards, suppression, Mold Breaker, recursion prevention, priority sorting,
called-move/Dark immunity, Perish Song, sand power and weather protection. Existing
Mega, ability and ARM9 residency checks also pass, as does `make rom`. Save checks
verify native CRCs, ordinary starter data and the complete stone inventory.
No emulator battle session has been run for this addition.
