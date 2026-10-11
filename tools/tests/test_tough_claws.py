#!/usr/bin/env python3
"""Test the real power modifier with actual move flags and native rounding."""
import json
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
source = (ROOT / 'src/battle/battle_lib.c').read_text()
helper = re.search(r'static u16 BoostContactMovePower\(.*?\n}\n', source, re.S)[0]
# Check that the modifier is wired to the shared calculation used by battle
# damage and trainer AI, and receives the effective ability and move's flags.
assert 'movePower = BoostContactMovePower(movePower, attackerParams.ability, MOVE_DATA(move).flags);' in source
cases = []
for name in ('dragon_claw', 'fire_fang', 'scratch', 'grass_knot', 'flamethrower', 'air_slash', 'earthquake', 'roost'):
    move = json.loads((ROOT / 'res/moves' / name / 'data.json').read_text())
    contact = 'MOVE_FLAG_MAKES_CONTACT' in move['flags']
    power = move['power'] or (80 if name == 'grass_knot' else 0)
    expected = (power * 5325 + 2047) // 4096 if contact else power
    flags = 'MOVE_FLAG_MAKES_CONTACT' if contact else '0'
    cases.append(f'assert(BoostContactMovePower({power}, ABILITY_TOUGH_CLAWS, {flags}) == {expected});')
    cases.append(f'assert(BoostContactMovePower({power}, ABILITY_BLAZE, {flags}) == {power});')
code = '''#include <assert.h>
#include <stdint.h>
typedef uint8_t u8;
typedef uint16_t u16;
#include "generated/abilities.h"
#include "generated/move_flags.h"
''' + helper + '\nint main(void) {\n' + '\n'.join(cases) + '''
assert(BoostContactMovePower(80, ABILITY_TOUGH_CLAWS, MOVE_FLAG_MAKES_CONTACT) == 104);
assert(BoostContactMovePower(65, ABILITY_TOUGH_CLAWS, MOVE_FLAG_MAKES_CONTACT) == 85);
assert(BoostContactMovePower(0, ABILITY_TOUGH_CLAWS, MOVE_FLAG_MAKES_CONTACT) == 0);
return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='tough-claws-') as work:
    path = Path(work)
    (path / 'test.c').write_text(code)
    subprocess.run(['gcc', '-std=c99', '-O2', '-I', str(ROOT / 'build'), str(path / 'test.c'), '-o', str(path / 'test')], check=True)
    subprocess.run([str(path / 'test')], check=True)
print('Passed: Tough Claws boosts contact moves, including special/variable-power contact moves; other moves and abilities retain their power.')
