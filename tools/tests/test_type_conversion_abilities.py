#!/usr/bin/env python3
"""Compile real conversion, power, type-chart and trainer type helpers."""
import json
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
source = (ROOT / 'src/battle/battle_lib.c').read_text()
ai = (ROOT / 'src/battle/trainer_ai/trainer_ai.c').read_text()
def function(text, signature):
    return re.search(re.escape(signature) + r'\n\{.*?\n}', text, re.S)[0]

code = r'''
#include <assert.h>
#include <stdint.h>
typedef uint8_t u8;
typedef uint16_t u16;
typedef uint32_t u32;
typedef int BOOL;
#define TRUE 1
#define FALSE 0
#include "constants/battle.h"
#include "generated/abilities.h"
#include "generated/moves.h"
#include "generated/pokemon_types.h"
#include "generated/item_hold_effects.h"
typedef struct { int type, power; } Move;
typedef struct { int ability, suppressed; int hpIV, attackIV, defenseIV, speedIV, spAttackIV, spDefenseIV; } Mon;
typedef struct { Move moveTable[512]; Mon battleMons[4]; u32 fieldConditionsMask; } BattleContext;
typedef int BattleSystem;
#define MOVE_DATA(move) battleCtx->moveTable[move]
#define NO_CLOUD_NINE TRUE
#define WEATHER_IS_RAIN (battleCtx->fieldConditionsMask & FIELD_CONDITION_RAINING)
#define WEATHER_IS_SAND (battleCtx->fieldConditionsMask & FIELD_CONDITION_SANDSTORM)
#define WEATHER_IS_SUN (battleCtx->fieldConditionsMask & FIELD_CONDITION_SUNNY)
#define WEATHER_IS_HAIL (battleCtx->fieldConditionsMask & FIELD_CONDITION_HAILING)
static int Battler_Ability(BattleContext *c, int b) { return c->battleMons[b].suppressed ? ABILITY_NONE : c->battleMons[b].ability; }
static int Battler_NaturalGiftType(BattleContext *c, int b) { return TYPE_GRASS; }
static int Battler_HeldItemEffect(BattleContext *c, int b) { return 0; }
static BOOL MoveIsOnDamagingTurn(BattleContext *c, int move) { return TRUE; }
'''
code += function(source, 'u8 BattleSystem_ApplyMoveTypeAbility(u16 move, u8 ability, u8 type)')
code += function(source, 'u8 BattleSystem_GetMoveType(BattleContext *battleCtx, int attacker, u16 move, u8 inType)')
code += function(source, 'static u16 BoostConvertedMovePower(u16 power, u16 move, u8 ability, u8 originalType, u8 effectiveType)')
code += re.search(r'static const u8 sTypeMatchupMultipliers\[\]\[3\] = \{.*?\n};', source, re.S)[0]
code += function(source, 'static BOOL NoImmunityOverrides(BattleContext *battleCtx, int itemEffect, int chartEntry)')
code += function(source, 'static void UpateMoveStatusForTypeMul(int mul, u32 *moveStatusMask)')
code += function(source, 'void BattleSystem_CalcEffectiveness(BattleContext *battleCtx, int move, int inType, int attackerAbility, int defenderAbility, int defenderItemEffect, int defenderType1, int defenderType2, u32 *moveStatusMask)')
code += function(ai, 'static int TrainerAI_MoveType(BattleSystem *battleSys, BattleContext *battleCtx, int battler, int move)')
# Verify these helpers are wired into battle damage, status immunity,
# redirection, accuracy/after-hit checks and move-button icons.
assert 'movePower = BoostConvertedMovePower(movePower, move, attackerParams.ability,' in source
assert 'moveType = BattleSystem_GetMoveType(battleCtx, attacker, move, inType);' in source
assert 'moveType = BattleSystem_ApplyMoveTypeAbility(move, Battler_Ability(battleCtx, attacker), moveType);' in source
for file in ('battle_script.c', 'battle_controller_player.c', 'battle_subscreen.c'):
    assert 'BattleSystem_GetMoveType(' in (ROOT / 'src/battle' / file).read_text()
code += r'''
int main(void) {
    BattleContext ctx = {0};
    BattleContext *battleCtx = &ctx;
'''
for name in ('tackle', 'body_slam', 'hyper_voice', 'growl', 'flamethrower', 'hidden_power', 'weather_ball', 'judgment', 'natural_gift', 'struggle'):
    move = json.loads((ROOT / 'res/moves' / name / 'data.json').read_text())
    code += f'ctx.moveTable[MOVE_{name.upper()}] = (Move){{ {move["type"]}, {move["power"]} }};\n'
code += r'''
    int abilities[] = {ABILITY_AERILATE, ABILITY_PIXILATE, ABILITY_REFRIGERATE, ABILITY_GALVANIZE, ABILITY_DRAGONIZE};
    int types[] = {TYPE_FLYING, TYPE_FAIRY, TYPE_ICE, TYPE_ELECTRIC, TYPE_DRAGON};
    int exceptions[] = {MOVE_STRUGGLE, MOVE_HIDDEN_POWER, MOVE_WEATHER_BALL, MOVE_JUDGMENT, MOVE_NATURAL_GIFT};
    for (int i = 0; i < 5; i++) {
        ctx.battleMons[0].ability = abilities[i];
        assert(BattleSystem_GetMoveType(&ctx, 0, MOVE_TACKLE, 0) == types[i]);
        assert(BattleSystem_GetMoveType(&ctx, 0, MOVE_GROWL, 0) == types[i]);
        assert(BattleSystem_GetMoveType(&ctx, 0, MOVE_HYPER_VOICE, 0) == types[i]);
        assert(BattleSystem_GetMoveType(&ctx, 0, MOVE_FLAMETHROWER, 0) == TYPE_FIRE);
        assert(BattleSystem_GetMoveType(&ctx, 0, MOVE_TACKLE, TYPE_FIRE) == TYPE_FIRE);
        assert(TrainerAI_MoveType(0, &ctx, 0, MOVE_TACKLE) == types[i]);
        assert(TrainerAI_MoveType(0, &ctx, 0, MOVE_FLAMETHROWER) == TYPE_FIRE);
        assert(BoostConvertedMovePower(40, MOVE_TACKLE, abilities[i], TYPE_NORMAL, types[i]) == 48);
        assert(BoostConvertedMovePower(85, MOVE_BODY_SLAM, abilities[i], TYPE_NORMAL, types[i]) == 102);
        assert(BoostConvertedMovePower(90, MOVE_HYPER_VOICE, abilities[i], TYPE_NORMAL, types[i]) == 108);
        assert(BoostConvertedMovePower(103, MOVE_TACKLE, abilities[i], TYPE_NORMAL, types[i]) == 124);
        assert(BoostConvertedMovePower(0, MOVE_GROWL, abilities[i], TYPE_NORMAL, types[i]) == 0);
        assert(BoostConvertedMovePower(80, MOVE_TACKLE, abilities[i], types[i], types[i]) == 80);
        assert(BoostConvertedMovePower(80, MOVE_TACKLE, abilities[i], TYPE_NORMAL, TYPE_FIRE) == 80);
        for (int j = 0; j < 5; j++) {
            assert(BattleSystem_ApplyMoveTypeAbility(exceptions[j], abilities[i], TYPE_NORMAL) == TYPE_NORMAL);
            assert(BattleSystem_ApplyMoveTypeAbility(exceptions[j], abilities[i], TYPE_WATER) == TYPE_WATER);
            assert(BoostConvertedMovePower(50, exceptions[j], abilities[i], TYPE_NORMAL, types[i]) == 50);
        }
        assert(TrainerAI_MoveType(0, &ctx, 0, MOVE_WEATHER_BALL) == TYPE_NORMAL);
        ctx.fieldConditionsMask = FIELD_CONDITION_RAINING_TEMP;
        assert(TrainerAI_MoveType(0, &ctx, 0, MOVE_WEATHER_BALL) == TYPE_WATER);
        ctx.fieldConditionsMask = 0;
        ctx.battleMons[0].suppressed = 1;
        assert(BattleSystem_GetMoveType(&ctx, 0, MOVE_TACKLE, 0) == TYPE_NORMAL);
        ctx.battleMons[0].suppressed = 0;
    }
    u32 status = 0;
    BattleSystem_CalcEffectiveness(&ctx, MOVE_TACKLE, 0, ABILITY_AERILATE, 0, 0, TYPE_GHOST, TYPE_GHOST, &status);
    assert(!(status & MOVE_STATUS_INEFFECTIVE));
    status = 0;
    BattleSystem_CalcEffectiveness(&ctx, MOVE_TACKLE, 0, ABILITY_DRAGONIZE, 0, 0, TYPE_FAIRY, TYPE_FAIRY, &status);
    assert(status & MOVE_STATUS_INEFFECTIVE);
    status = 0;
    BattleSystem_CalcEffectiveness(&ctx, MOVE_TACKLE, 0, ABILITY_PIXILATE, 0, 0, TYPE_DRAGON, TYPE_DRAGON, &status);
    assert(status & MOVE_STATUS_SUPER_EFFECTIVE);
    status = 0;
    BattleSystem_CalcEffectiveness(&ctx, MOVE_TACKLE, 0, ABILITY_GALVANIZE, 0, 0, TYPE_GROUND, TYPE_GROUND, &status);
    assert(status & MOVE_STATUS_INEFFECTIVE);
    status = 0;
    BattleSystem_CalcEffectiveness(&ctx, MOVE_TACKLE, 0, 0, 0, 0, TYPE_GHOST, TYPE_GHOST, &status);
    assert(status & MOVE_STATUS_INEFFECTIVE);
    assert(BattleSystem_ApplyMoveTypeAbility(MOVE_FLAMETHROWER, ABILITY_NORMALIZE, TYPE_FIRE) == TYPE_NORMAL);
    return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='type-abilities-') as work:
    path = Path(work)
    (path / 'test.c').write_text(code)
    subprocess.run(['gcc', '-std=c99', '-O2', '-I', str(ROOT / 'build'), '-I', str(ROOT / 'include'), str(path / 'test.c'), '-o', str(path / 'test')], check=True)
    subprocess.run([str(path / 'test')], check=True)
print('Passed: all five conversions, physical/special/status moves, 1.2x power, variable power, native type-chart immunities, suppression, trainer AI, exceptions and weather types.')
