# Fairy ROM patch

`make rom` applies the Fairy patch after assembling the ROM. Fairy aliases the
original Mystery slot (type ID 9). Chimchar has its original pure Fire typing.
All 20 Gen VI Fairy retypes available in Platinum are set in Pokemon source
data, following [Bulbapedia's changed types table](https://bulbapedia.bulbagarden.net/wiki/Fairy_(type)#Changed_types):

| Type | Pokemon |
| --- | --- |
| Fairy | Cleffa, Clefairy, Clefable, Togepi, Snubbull, Granbull |
| Normal/Fairy | Igglybuff, Jigglypuff, Wigglytuff, Azurill |
| Fairy/Flying | Togetic, Togekiss |
| Water/Fairy | Marill, Azumarill |
| Psychic/Fairy | Ralts, Kirlia, Gardevoir, Mr. Mime, Mime Jr. |
| Steel/Fairy | Mawile |

The optional upstream binary retype function is not used; its list omits
Cleffa. Cottonee and Whimsicott are Gen V species and are absent from Platinum.

The unmodified patch modules in `src/` come from
https://github.com/hzla/PlatPatches at commit
`779f5a1b73db7f6ec3af6016037e647088adf117`. Only the shared core, required
DSPRE ARM9 expansion, and Fairy patch are included. Upstream credits Mikelan98
and BagBoy for the Fairy type research. The patch updates battle type
effectiveness, battle icons, and Pokedex icons, and checks ROM bytes before
changing code. Reapplying it is safe; incompatible builds fail the sanity
checks instead of forcing writes.

Node.js is required. The Makefile uses `node` from PATH or the local
`tools/node-runtime/bin/node`; override with `make rom NODE=/path/to/node`.
The patcher validates the installed chart, reader pointers, all 20 Fairy
retypes, and Chimchar's personal-data bytes before atomically replacing the
built ROM.

The original ROM is backed up locally as
`build/pokeplatinum.us.before-fairy.nds`.
