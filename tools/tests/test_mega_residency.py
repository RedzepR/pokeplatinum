#!/usr/bin/env python3
"""Check the actual link map: shared Mega lookups must stay loaded outside battle.

Run after make rom. Host tests cannot catch an unloaded DS overlay dependency.
"""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
link_map = (ROOT / 'build/main.nef.xMAP').read_text()

def boundary(symbol):
    return int(re.search(r'#>([0-9A-Fa-f]{8})\s+' + symbol + r'\b', link_map)[1], 16)

start, end = boundary('SDK_STATIC_START'), boundary('SDK_STATIC_END')
for symbol in ('MegaEvolution_Find', 'MegaEvolution_SpeciesHasMega',
               'MegaEvolution_GetSpriteIndex', 'MegaEvolution_GetStone',
               'MegaEvolution_ApplySpeciesData', 'MegaEvolution_GetAbility',
               'sMegaForms'):
    match = re.search(r'^\s+([0-9A-Fa-f]{8}) ([0-9A-Fa-f]{8}) \.(?:text|rodata)\s+'
                      + symbol + r'\s+\(src_battle_mega_evolution.c.o\)', link_map, re.M)
    assert match, f'Missing linked symbol: {symbol}'
    address, size = (int(value, 16) for value in match.groups())
    assert start <= address and address + size <= end, \
        f'{symbol} is outside permanent ARM9 memory; party/battle setup can call an unloaded overlay'
print('Passed: Mega catalog and shared lookups reside in permanent ARM9 memory.')
