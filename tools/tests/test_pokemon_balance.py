#!/usr/bin/env python3
"""Verify the approved 565 entries against source and actual compiled ROM bytes."""
import argparse
import json
from pathlib import Path
import struct
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/scripts'))
from import_pokemon_data import prepare

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--rom',type=Path,default=ROOT/'build/pokeplatinum.us.nds')
args=parser.parse_args()
document,changes,pending=prepare(ROOT/'exports/pokemon-data-proposed.json')
assert not changes and not pending,'Source does not match the approved proposal'
entries={p['id']:p for p in document['pokemon']}

def enum_values(filename):
    values={};next_value=0
    for line in (ROOT/filename).read_text().splitlines():
        parts=[s.strip() for s in line.split('=')]
        value=values[parts[1]] if len(parts)==2 else next_value
        values[parts[0]]=value;next_value=value+1
    return values

types=enum_values('generated/pokemon_types.txt')
abilities=enum_values('generated/abilities.txt')
ability_names=json.loads((ROOT/'res/text/ability_names.json').read_text())['messages']
ability_ids={m['en_US']:i for i,m in enumerate(ability_names)}
node=r'''
const fs=require('fs'),assert=require('assert'),core=require('./tools/platpatches/src/core.js');
const rom=fs.readFileSync(process.argv[1]);
const entry=core.findFileByPath(rom,'poketool/personal/pl_personal.narc');assert(entry);
process.stdout.write(rom.subarray(entry.start,entry.end));
'''
narc=subprocess.check_output([str(ROOT/'tools/node-runtime/bin/node'),'-e',node,str(args.rom.resolve())],cwd=ROOT)
assert narc==(ROOT/'build/res/pokemon/pl_personal.narc').read_bytes(),'Packaged personal data differs from build'
assert narc[:4]==b'NARC'
cursor=16;fat=None;payload=None
for i in range(3):
    tag=narc[cursor:cursor+4];size=struct.unpack_from('<I',narc,cursor+4)[0]
    assert size>=8 and cursor+size<=len(narc)
    if tag in (b'BTAF',b'FATB'):fat=cursor
    if tag in (b'GMIF',b'FIMG'):payload=cursor+8
    cursor+=size
assert fat is not None and payload is not None
count=struct.unpack_from('<I',narc,fat+8)[0]
forms={'deoxys/attack':496,'deoxys/defense':497,'deoxys/speed':498,
       'wormadam/sandy':499,'wormadam/trash':500,'giratina/origin':501,
       'shaymin/sky':502,'rotom/heat':503,'rotom/wash':504,'rotom/frost':505,
       'rotom/fan':506,'rotom/mow':507}
ordinary=0
for p in entries.values():
    if p['kind']=='mega':continue
    index=p['species_id']
    if p['kind']=='alternate':
        parts=Path(p['source']).parts
        index=forms[parts[2]+'/'+parts[4]]
    assert index<count
    start,end=struct.unpack_from('<II',narc,fat+12+index*8)
    member=narc[payload+start:payload+end]
    s=p['base_stats']
    assert tuple(member[:6])==tuple(s[k] for k in ('hp','attack','defense','speed','special_attack','special_defense')),p['name']
    t=[types['TYPE_'+x.upper()] for x in p['types']]
    a=[ability_ids[x] for x in p['abilities']]
    assert list(member[6:8])==(t if len(t)==2 else t*2),p['name']
    if len(a)==2:
        assert list(member[22:24])==a,p['name']
    else:
        assert member[22]==a[0] and member[23] in (a[0],0),p['name']
    ordinary+=1

# The permanent ARM9 Mega table uses 18-byte records. Check the entire ordered
# table in the built ROM, not just the editable C include or a mocked accessor.
catalog=json.loads((ROOT/'res/pokemon/mega_forms.json').read_text())
blob=bytearray()
for row in catalog['forms']:
    p=entries[f'{row["species_key"]}:{row["form"]}'];s=p['base_stats']
    t=[types['TYPE_'+x.upper()] for x in p['types']]
    if len(t)==1:t*=2
    blob+=struct.pack('<HHBBHBB6BH',p['species_id'],row['item_id'],p['form_id'],ability_ids[p['abilities'][0]],row['weight'],*t,
                      *(s[k] for k in ('hp','attack','defense','speed','special_attack','special_defense')),row['sprite_index'])
rom=args.rom.read_bytes()
assert rom.find(blob)>=0,'Compiled Mega table does not match the approved types, stats and abilities'
assert entries['SPECIES_LATIOS:1']['abilities']==['Levitate']
assert entries['SPECIES_ABSOL:1']['types']==['Dark','Fairy']
assert not any(p['species_id']==384 and p['kind']=='mega' for p in entries.values())
print(f'Passed: approved data matches all {ordinary} ordinary/form ROM records and all {len(catalog["forms"])} compiled Mega records, including Mega Latios, Dark/Fairy Mega Absol and Rayquaza exclusion.')
