#!/usr/bin/env python3
"""Check approved evolution alternatives against source, compiled tables and ROM."""
import json
from pathlib import Path
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/scripts'))
from export_evolution_data import reference, validate


def enum(name):
    return {key: index for index, key in enumerate((ROOT / 'generated' / (name + '.txt')).read_text().splitlines())}


def narc(raw):
    assert raw[:4] == b'NARC'
    blocks = {}
    cursor = 16
    while cursor < len(raw):
        blocks[raw[cursor:cursor + 4]] = cursor
        cursor += struct.unpack_from('<I', raw, cursor + 4)[0]
    fat = blocks[b'BTAF']
    image = blocks[b'GMIF'] + 8
    count = struct.unpack_from('<H', raw, fat + 8)[0]
    return [raw[image + start:image + end] for start, end in
            (struct.unpack_from('<II', raw, fat + 12 + i * 8) for i in range(count))]


document = json.loads((ROOT / 'exports/evolution-data-reviewed.json').read_text())
ref = reference()
validate(document, ref)
raw = (ROOT / 'build/res/pokemon/evo.narc').read_bytes()
tables = narc(raw)
methods, species, items, moves = [enum(name) for name in ('evolution_methods', 'species', 'items', 'moves')]
rule_count = 0
for pokemon in document['pokemon']:
    key = pokemon['species_key']
    assert species[key] == pokemon['species_id']
    source = json.loads((ROOT / 'res/pokemon' / key[8:].lower() / 'data.json').read_text())
    expected_source, expected_packed = [], []
    for rule in pokemon['evolutions']:
        method, param, target = rule['method'], rule['parameter'], rule['target']
        expected_source.append([method] + ([] if param is None else [param]) + [target])
        kind = ref['methods'][method]['parameter_kind']
        value = 0 if param is None else {'item': items, 'move': moves, 'species': species}.get(kind, {}).get(param, param)
        expected_packed.append((methods[method], value, species[target]))
        rule_count += 1
    assert source['evolutions'] == expected_source, key
    expected_packed += [(0, 0, 0)] * (ref['max_rules_per_species'] - len(expected_packed))
    member = tables[species[key]]
    payload_size = ref['max_rules_per_species'] * 6
    assert list(struct.iter_unpack('<HHH', member[:payload_size])) == expected_packed, key
    assert not any(member[payload_size:]), (key, 'Nonzero archive alignment padding')

node = r'''
const fs=require('fs'),assert=require('assert'),core=require('./tools/platpatches/src/core.js');
const rom=fs.readFileSync(process.argv[1]);
const entry=core.findFileByPath(rom,'poketool/personal/evo.narc');assert(entry);
process.stdout.write(rom.subarray(entry.start,entry.end));
'''
packed = subprocess.check_output([str(ROOT / 'tools/node-runtime/bin/node'), '-e', node,
                                  str(ROOT / 'build/pokeplatinum.us.nds')], cwd=ROOT)
assert packed == raw, 'ROM evolution archive differs from the verified compiled data'
print(f'Passed: all 493 species, {rule_count} evolution rules and unused slots match source, compiled tables and rebuilt ROM.')
