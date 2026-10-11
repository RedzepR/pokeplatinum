# Mega Victreebel and Regenerator

Mega Victreebel is supported using Regenerator instead of the source data's
Innards Out, as requested. It remains Grass/Poison, with base stats
80 HP / 125 Attack / 85 Defense / 135 Special Attack / 95 Special Defense /
70 Speed. Victreebelite is item 506 and its sprites use index 553.
Regenerator is ability 141, with a name and description in the summary.

Regenerator restores one third of maximum HP on withdrawal, rounded down
with a minimum of one HP and capped at maximum HP. This follows
[Pokémon Showdown's Regenerator implementation](https://github.com/smogon/pokemon-showdown/blob/master/data/abilities.ts).
The effective battle ability controls healing, so suppression prevents it
and an ordinary Victreebel does not heal merely because it carries the stone.

The shared `SwitchAndUpdateMon` opcode invokes withdrawal healing before it
changes the party slot or replaces the BattleMon. Manual switches resolve
Pursuit first; healing includes that damage, and a Pursuit KO cannot heal.
Baton Pass, U-turn and trainer-battle forced switches use this same hook.
Fainted replacements do not heal; winning, fleeing and catching do not call
this withdrawal hook. Subsequent switches can heal again, and Mega Victreebel
keeps its battle form and ability on re-entry through the existing Mega logic.

Both the server party and outgoing controller copy receive the healed HP.
The saved Pokémon's ordinary form and ability remain unchanged.

The existing test fixture still starts with Intimidate Staraptor, Superpower,
Growl, Wing Attack and Roost, holding Staraptite. The rival still uses Magic
Bounce Mega Absol. Victreebelite is added to the bag alongside the other
stones; the player's party bytes are preserved. The preceding saves are
backed up in `build/mega-gen1-4/backup-before-victreebel/`.
SELECT while starting a new game also includes the new stone automatically.

`test_regenerator.py` compiles and executes the actual withdrawal helper,
effective ability lookup, division and switch opcode with mocked DS I/O.
It covers all switch selectors, both sides/doubles, rounding, healing caps,
suppression, Pursuit damage/KO, repeat healing, party-slot synchronization,
and preservation of ordinary ability/form. Existing Mega dispatch/species
checks cover Victreebel's stone, battle form, stats, types and ability among
all 60 supported forms. Mega Rayquaza remains excluded; Heatran and Darkrai
remain excluded pending confirmed abilities.

`make rom`, Regenerator and existing ability checks, shared Mega/form checks,
ARM9 residency checks, save CRC/inventory checks, and packaged ROM archive
checks passed. This addition has not yet been tested in an emulator.
