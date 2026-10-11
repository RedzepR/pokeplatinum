# Mega Evolution prototype

Branch: `feature/mega-lucario`.

The player and NPC trainers can use 42 Mega forms of Generation 1–4 species.
See [the complete catalog](mega-catalog.md) for supported forms and exclusions.
The original four forms below remain supported; each form needs its own stone.

| Form | Stone | Types | Ability | Base stats (HP/Atk/Def/SpA/SpD/Spe) |
| --- | --- | --- | --- | --- |
| Mega Lucario | Lucarionite | Fighting/Steel | Adaptability | 70/145/88/140/70/112 |
| Mega Manectric | Manectite | Electric | Intimidate | 70/75/80/135/80/135 |
| Mega Charizard X | Charizardite X | Fire/Dragon | Tough Claws | 78/130/111/130/85/100 |
| Mega Charizard Y | Charizardite Y | Fire/Flying | Drought | 78/104/78/159/115/100 |

Charizardite X selects form 1; Charizardite Y selects form 2. The selected
form is stored per party slot for the duration of the battle, including
switching out and back in and viewing the party summary. It cannot be changed
to the other Mega form during that battle.

Tough Claws uses the contact flag of the selected move to multiply its power
by 5325/4096 (approximately 1.3), with nearest-integer rounding, ties down.
It applies to special contact moves and variable-power contact moves as well
as physical contact moves. Non-contact moves are unchanged. Both actual
battle damage and trainer AI use this shared calculation. The new ability is
appended at local ability ID 124, with normal/uppercase names and description;
existing ability IDs remain unchanged.
Mega Charizard Y's Drought starts five turns of sunlight immediately after its
Mega animation. Other species retain Platinum's existing weather abilities.

## Try the prepared ROM and save

Current artifacts are in `build/mega-gen1-4/`:

- `pokeplatinum-mega-gen1-4.nds`: rebuilt ROM.
- `pokeplatinum-mega-gen1-4.sav`: raw 512 KiB cartridge save.
- `pokeplatinum-mega-gen1-4.dsv`: the same save with a DeSmuME footer.

Import the `.sav` using DeSmuME's File → Import Backup Memory, or put the `.dsv`
in its battery save directory. Restart the emulator and load through Continue;
older emulator savestates can contain code from an older ROM. Other emulators
generally use a `.sav` beside a ROM with the same filename.

You start on Route 201 facing Barry with a level-5 Charizard holding
**Charizardite X**, and **Charizardite Y** in the Items pocket. Its moves are
Dragon Claw, Flamethrower, Air Slash, and Roost. The bag also holds the other
supported Mega stones. There is no Mega Ring.
To test Y instead, give Charizardite Y to Charizard using the bag/party menu
before starting a battle. Charizardite X returns to the bag when exchanged.
Barry has a level-5 Charizard holding Charizardite Y and the same four moves.
He automatically evolves on his first eligible Fight action.
The encounter can be repeated, and the party is healed before and after it.
The test encounter has the full battle menu so you can open Pokémon → Summary.

Choose Fight, then use the D-pad to highlight **Mega: OFF (X)** and press A.
Up returns to moves; Left/Right selects Mega or Cancel. Touch and X also toggle.
Toggling does not submit a move. Cancel/reopen preserves the choice for that
turn; the choice resets each turn. The button disappears after evolving.

For a fresh test save, hold SELECT while confirming New Game, or hold SELECT
while pressing START at the title with no existing save. Keep SELECT held
through the transition. The game skips the introduction, places you at Barry,
and writes a native save; wait for saving to finish. Ordinary New Game keeps
the story introduction. Charizard replaces the first starter option and
receives Charizardite X, with Charizardite Y added to the bag when chosen.

## Battle rules

- A Mega Ring is unnecessary. Only a matching held stone is needed.
- Each trainer gets one Mega Evolution per battle, including shared parties
  in doubles. Both Charizard forms share this same limit.
- Trainers evolve at their first eligible Fight action; switching delays
  evolution until a later Fight action.
- Newly gained entry abilities activate after the animation and before
  another transformation or any battle action. Native announcement flags
  prevent repeat activation after moves. Switching back in permits the
  normal entry activation.
- Move order uses the Mega's new Speed on its transformation turn.
- Mega stats, ability, types, weight, and form exist only in battle. HP,
  status, PP, and stat stages are retained. The persistent party remains
  ordinary, including during level-ups. Battle summaries display the selected
  Mega form's stats, types, and ability; field summaries return to ordinary.
- Matching stones cannot be stolen, swapped, knocked off, or flung by their
  eligible Pokémon. Incompatible species do not get this protection.
- Link/recorded, Safari/Pal Park, and no-ability tutorials are excluded.

## Build and verification

```
make rom
python3 tools/tests/test_mega_rules.py
python3 tools/tests/test_tough_claws.py
python3 tools/tests/test_mega_species_data.py
python3 tools/tests/verify_mega_save.py build/mega-gen1-4/pokeplatinum-mega-gen1-4.sav
```

The rule test compiles the real Mega module and controller dispatch with mock
engine services. It checks each species' stone and ability, both Charizard
forms, shared trainer limits, consent, ring-free eligibility, immediate
ability-script draining, and restoration of the recorded form after switching
without changing the saved party. Tough Claws tests compile the actual power
modifier and use the repository's move flags to cover contact, non-contact,
special contact, variable-power contact, unaffected abilities, and rounding.
The native save checker verifies block CRCs, Pokémon checksum, base form,
Blaze, base stats, four moves, equipped X stone, bagged Y stone, and no ring.
The species-data regression test compiles the real form loader and public
accessor used by summaries, checking both Charizard forms' types, stats and
abilities as well as ordinary Charizard, Lucario and Manectric.

The user confirmed the completed Charizard X/Y implementation worked as
expected. The catalog expansion uses the same battle rules and was checked
with the build and automated data/dispatch checks; no further emulator
sessions were required. See [the catalog](mega-catalog.md) for the current ROM
and save, which contain all supported stones.

Every build also verifies Fairy's native chart, the 20 species retypes, and
pure Fire Chimchar. PlatPatches supplies Fairy icon assets during ROM
postprocessing; battle logic and the type chart compile from source.

## Assets and remaining work

Mega sprites and Mega Stone icons come from
[hg-engine](https://github.com/BluRosie/hg-engine), commit
`5f1c91fb93ee6d78cf54105ecf1ce1933e043dad`. Its Mega implementation was used as a
reference; this branch uses a new implementation against Platinum's battle
controller. Its author allows hobby use with no money, including donations,
and requires retaining credits. The complete upstream credits are copied to
[credits/hg-engine-CREDITS.md](credits/hg-engine-CREDITS.md), including the
Smogon Sprite Project contributors, MaMe/maple's Mega sprite work, and
Mikelan98's graphics compilation.

The animation currently reuses Platinum's mosaic form-change sequence. The
Mega Ring temporarily uses Everstone's icon; the shiny Mega palette currently
uses the normal palette. Unsupported Mega abilities/forms, shiny Mega palettes, a custom Mega animation,
and broader doubles/switching/item-interaction emulator coverage remain work
for subsequent milestones. No link battle command format or persistent save
structure has been expanded. Item IDs 113 through 117 reuse unused slots; sprite
members are appended so existing species graphics retain their indexes.
