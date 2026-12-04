#!/usr/bin/env python3
"""Validate compiled move/animation/learnset archives and native target hit state."""
from pathlib import Path
import csv
import json
import re
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def narc(path):
    raw = (ROOT / path).read_bytes()
    assert raw[:4] == b'NARC'
    blocks = {}
    offset = 16
    while offset < len(raw):
        blocks[raw[offset:offset + 4]] = offset
        offset += struct.unpack_from('<I', raw, offset + 4)[0]
    fat = blocks[b'BTAF']
    image = blocks[b'GMIF'] + 8
    count = struct.unpack_from('<H', raw, fat + 8)[0]
    result = []
    for index in range(count):
        start, end = struct.unpack_from('<II', raw, fat + 12 + index * 8)
        result.append(raw[image + start:image + end])
    return result


def enum(name):
    values, counter = {}, -1
    for line in (ROOT / 'generated' / (name + '.txt')).read_text().splitlines():
        key, *assignment = line.split(' = ')
        counter = values[assignment[0]] if assignment else counter + 1
        values[key] = counter
    return values


rows = list(csv.DictReader((ROOT / 'exports/moves-imported.tsv').open(newline=''), delimiter='\t'))
entered = {row['move_key']: row for row in csv.DictReader((ROOT / 'exports/Red Platinum - Tabellenblatt2.tsv').open(newline=''), delimiter='\t')}
assert len(rows) == len(entered) == 519
move_ids = enum('moves')
effects = enum('move_battle_effects')
types = enum('pokemon_types')
classes = enum('move_classes')
ranges = {key: 0 if index == 0 else (1 << (index - 1)) for key,index in enum('move_ranges').items()}
ranges['RANGE_ALL'] = 32767
contest_effects = enum('move_contest_effects')
contest_types = enum('pokemon_contest_types')
packed = narc('build/res/moves/move_data.narc')
animations = narc('build/res/moves/anim_scripts.narc')
scripts = narc('build/res/battle/scripts/waza_seq.narc')
effect_scripts = narc('build/res/battle/scripts/be_seq.narc')
assert len(packed) >= 519 and len(animations) >= 519 and len(scripts) >= 519
names = json.loads((ROOT / 'build/res/moves/move_names.json').read_text())['messages']
flag_fields = ['FLAG_CONTACT', 'FLAG_CAN_PROTECT', 'FLAG_CAN_MAGIC_COAT', 'FLAG_CAN_SNATCH',
               'FLAG_CAN_MIRROR_MOVE', 'FLAG_TRIGGERS_KINGS_ROCK', 'FLAG_HIDES_HP_GAUGES', 'FLAG_HIDES_SHADOWS']
for index, row in enumerate(rows):
    key = row['move_key']
    assert move_ids[key] == int(row['move_id']) == index
    source = entered[key]
    for field in ['type','category','power','accuracy','pp','priority','effect','effect_chance','target',*flag_fields,'is_sound','is_punch','is_bite','is_pulse','is_slicing','contest_type','contest_effect']:
        assert row[field] == source[field], (key,field,'input changed')
    value = struct.unpack('<H6BHbB4B', packed[index])
    expected = (effects[row['effect']],classes[row['category']],int(row['power']),types[row['type']],
                int(row['accuracy']),int(row['pp']),int(row['effect_chance']),ranges[row['target']],
                int(row['priority']),sum((row[field]=='1')<<bit for bit,field in enumerate(flag_fields)),
                contest_effects[row['contest_effect']],contest_types[row['contest_type']],0,0)
    assert value == expected, (key,value,expected)
    assert names[index]['en_US'] == row['name']
    assert effects[row['effect']] < len(effect_scripts) and effect_scripts[effects[row['effect']]]
    if index >= 468:
        assert animations[index] == animations[move_ids[row['animation_template']]], key
        assert scripts[index]

# Every ordinary species retains exactly the same level/move assignments,
# encoded with a 16-bit move field instead of truncating at move ID 511.
learnsets = narc('build/res/pokemon/wotbl.narc')
species = enum('species')
checked = 0
for key, index in species.items():
    if not key.startswith('SPECIES_') or not 1 <= index <= 493:
        continue
    path = ROOT / 'res/pokemon' / key.removeprefix('SPECIES_').lower() / 'data.json'
    data = json.loads(path.read_text())
    actual = struct.unpack('<' + 'I' * (len(learnsets[index]) // 4), learnsets[index])
    expected = [(level << 16) | move_ids[move] for level,move in data['learnset']['by_level']]
    assert list(actual[:len(expected)]) == expected, key
    assert actual[len(expected)] == 65535, key
    checked += 1
assert checked == 493


def function(path, signature):
    return re.search(re.escape(signature) + r'\n\{.*?\n}', (ROOT/path).read_text(), re.S)[0]


code = r'''
#include <assert.h>
#include <stdint.h>
typedef int BOOL;
#define TRUE 1
#define FALSE 0
#define SIDE_EFFECT_TYPE_DIRECT 1
#define ABILITY_SKILL_LINK 92
typedef struct { int curHP; } Mon;
typedef struct {
    int attacker, sideEffectMon, sideEffectType;
    int multiHitCounter, multiHitNumHits, multiHitLoop, multiHitAccuracyCheck;
    int parentalBondActive, parentalBondDeferredSelfFlags;
    int movePower, powerMul, criticalBoosts, moveSelfEffectApplied;
    int script[3], cursor; Mon battleMons[4];
} BattleContext;
typedef struct { int count, partner; } BattleSystem;
static void BattleScript_Iter(BattleContext *ctx, int distance) { ctx->cursor += distance; }
static int BattleScript_Read(BattleContext *ctx) { return ctx->script[ctx->cursor++]; }
static int BattleSystem_GetPartner(BattleSystem *s, int b) { return s->partner; }
static int BattleSystem_GetMaxBattlers(BattleSystem *s) { return s->count; }
static int Battler_Ability(BattleContext *c, int b) { return 0; }
static int BattleSystem_RandNext(BattleSystem *s) { return 0; }
'''
code += function('src/battle/battle_script.c','static BOOL BtlCmd_SelectSideBoostTarget(BattleSystem *battleSys, BattleContext *battleCtx)') + '\n'
code += function('src/battle/battle_script.c','static BOOL BtlCmd_SetMultiHit(BattleSystem *battleSys, BattleContext *battleCtx)') + '\n'
code += function('src/battle/battle_lib.c','void BattleSystem_ResetTargetHits(BattleContext *battleCtx)') + '\n'
code += r'''
int main(void) {
    BattleContext ctx = { .battleMons = {{100},{100},{100},{100}} };
    BattleSystem sys = { .count = 4, .partner = 2 };
    ctx.script[1] = 0; ctx.script[2] = 7;
    BtlCmd_SelectSideBoostTarget(&sys,&ctx);
    assert(ctx.sideEffectMon == 0 && ctx.sideEffectType == SIDE_EFFECT_TYPE_DIRECT && ctx.cursor == 3);
    ctx.cursor = 0; ctx.script[1] = 1;
    BtlCmd_SelectSideBoostTarget(&sys,&ctx);
    assert(ctx.sideEffectMon == 2 && ctx.cursor == 3);
    ctx.cursor = 0; ctx.battleMons[2].curHP = 0;
    BtlCmd_SelectSideBoostTarget(&sys,&ctx); assert(ctx.cursor == 10);
    ctx.cursor = 0; sys.count = 2; sys.partner = 0;
    BtlCmd_SelectSideBoostTarget(&sys,&ctx); assert(ctx.cursor == 10);
    ctx.cursor = 0; ctx.script[1] = 3; ctx.script[2] = 123;
    BtlCmd_SetMultiHit(&sys,&ctx); assert(ctx.multiHitNumHits == 3 && ctx.multiHitCounter == 3 && ctx.multiHitAccuracyCheck == 123);
    ctx.multiHitCounter = 2; ctx.cursor = 0;
    BtlCmd_SetMultiHit(&sys,&ctx); assert(ctx.multiHitCounter == 2);
    ctx.moveSelfEffectApplied = TRUE; ctx.movePower = 60; ctx.criticalBoosts = 2;
    BattleSystem_ResetTargetHits(&ctx);
    assert(!ctx.multiHitNumHits && !ctx.multiHitCounter && !ctx.movePower && !ctx.criticalBoosts);
    assert(ctx.moveSelfEffectApplied); // A spread move must not repeat its self boost.
    ctx.cursor = 0; BtlCmd_SetMultiHit(&sys,&ctx);
    assert(ctx.multiHitNumHits == 3 && ctx.multiHitCounter == 3); // Fresh sequence for next target.
    return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='imported-moves-') as work:
    path=Path(work)/'test.c'; binary=Path(work)/'test'
    path.write_text(code)
    subprocess.run(['cc','-std=c99','-fsanitize=undefined,bounds',str(path),'-o',str(binary)],check=True)
    subprocess.run([str(binary)],check=True)
print('Passed: all 519 compiled moves match the approved sheet, 51 animations/scripts, 493 expanded learnsets, native ally targeting and spread multi-hit restart safety.')
