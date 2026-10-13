#!/usr/bin/env python3
"""Compile real priority, reflection and weather handlers against a battle fixture."""
import json
from pathlib import Path
import re
import subprocess
import tempfile
ROOT = Path(__file__).resolve().parents[2]
lib = (ROOT / 'src/battle/battle_lib.c').read_text()
controller = (ROOT / 'src/battle/battle_controller_player.c').read_text()
script = (ROOT / 'src/battle/battle_script.c').read_text()
def function(source, signature):
    return re.search(re.escape(signature) + r'\n\{.*?\n}', source, re.S)[0]
code = r'''
#include <assert.h>
#include <stdint.h>
#include <stddef.h>
#include <string.h>
typedef uint8_t u8; typedef int8_t s8; typedef uint16_t u16;
typedef uint32_t u32; typedef int BOOL; typedef int BattleSystem;
typedef struct { int numerator, denominator; } Fraction;
#define TRUE 1
#define FALSE 0
#define NELEMS(a) (sizeof(a)/sizeof((a)[0]))
#include "constants/battle.h"
#include "constants/battle/battle_script.h"
#define PLAYER_INPUT_FIGHT 1
#include "constants/pokemon.h"
#include "generated/abilities.h"
#include "generated/moves.h"
#include "generated/move_classes.h"
#include "generated/move_ranges.h"
#include "generated/move_flags.h"
#include "generated/pokemon_types.h"
#include "generated/item_hold_effects.h"
#include "generated/items.h"
#include "generated/species.h"
typedef struct { int class, priority, range, flags; } Move;
typedef struct { int ability, suppressed, type1, type2, curHP, maxHP, speed;
 int heldItem, itemEffect, itemPower, species, statBoosts[8], moves[4];
 u32 moveEffectsMask, status;
 struct { int slowStartTurnNumber,canUnburden,quickClaw,custapBerry,perishSongTurns; } moveEffectsData;
} Mon;
typedef struct { Move moveTable[512]; Mon battleMons[4];
 int attacker,defender,moveCur,moveTemp,movePrev,msgBattlerTemp,magicCoatMon;
 int command,commandNext,loadedScript,pressureCosts,calcTemp;
 int scriptCursor,scriptArg,scriptTemp,hpCalcTemp,msgMoveTemp,msgTemp;
 int totalTurns,speedRand[4],monSpeedValues[4],monSpeedOrder[4];
 int moveSlot[4],battlerActions[4][8],moveProtect[4],movePrevByBattler[4];
 u32 fieldConditionsMask,sideConditionsMask[2],battleStatusMask,battleStatusMask2,moveStatusFlags;
 u8 pranksterBoostedMask;
 struct { int struggling,magicCoat,snatching; } turnFlags[4];
 struct { int lightningRodActivated,stormDrainActivated; } selfTurnFlags[4];
 struct { int followMe,followMeUser; } sideConditions[2];
} BattleContext;
static int weatherEnabled=1;
#define MOVE_DATA(m) battleCtx->moveTable[m]
#define CURRENT_MOVE_DATA MOVE_DATA(battleCtx->moveCur)
#define MON_HAS_TYPE(b,t) (battleCtx->battleMons[b].type1==(t)||battleCtx->battleMons[b].type2==(t))
#define DEFENDER_TURN_FLAGS battleCtx->turnFlags[battleCtx->defender]
#define FOLLOW_ME_USER(s) battleCtx->sideConditions[s].followMeUser
#define FOLLOW_ME_MON(s) battleCtx->battleMons[FOLLOW_ME_USER(s)]
#define NO_CLOUD_NINE (weatherEnabled && !BattleSystem_CountAbility(battleSys, battleCtx, COUNT_ALIVE_BATTLERS, 0, ABILITY_CLOUD_NINE) && !BattleSystem_CountAbility(battleSys, battleCtx, COUNT_ALIVE_BATTLERS, 0, ABILITY_AIR_LOCK))
#define FlagIndex(b) (1u << (b))
#define WEATHER_IS_SAND (battleCtx->fieldConditionsMask & FIELD_CONDITION_SANDSTORM)
#define WEATHER_IS_SUN (battleCtx->fieldConditionsMask & FIELD_CONDITION_SUNNY)
#define WEATHER_IS_RAIN (battleCtx->fieldConditionsMask & FIELD_CONDITION_RAINING)
#define WEATHER_IS_HAIL (battleCtx->fieldConditionsMask & FIELD_CONDITION_HAILING)
#define ITEM_POWER_CHECK_ALL 0
#define ITEM_PARAM_HOLD_EFFECT 0
#define BATTLE_CONTROL_EXEC_SCRIPT 99
#define subscript_magic_bounce 10
#define subscript_magic_coat 11
#define subscript_snatch 12
#define WEATHER_EFFECT_SOLAR_POWER 1
#define WEATHER_EFFECT_HYDRATION 2
#define MSGCOND_SLEEP 1
#define MSGCOND_POISON 2
#define MSGCOND_BURN 3
#define MSGCOND_PARALYSIS 4
#define MSGCOND_FREEZE 5
#define LOAD_SUBSEQ(s) (battleCtx->loadedScript=(s))
static int Battler_Ability(BattleContext *c,int b) { return c->battleMons[b].suppressed ? ABILITY_NONE : c->battleMons[b].ability; }
static int Battler_IgnorableAbility(BattleContext *c,int a,int d,int ability) { return Battler_Ability(c,a)!=ABILITY_MOLD_BREAKER && Battler_Ability(c,d)==ability; }
static int BattleSystem_GetMaxBattlers(BattleSystem *s) { return 4; }
static int BattleSystem_GetBattlerSide(BattleSystem *s,int b) { return b&1; }
static int BattleMon_Get(BattleContext *c,int b,int p,void *v) {
 if(p==BATTLEMON_TYPE_1)return c->battleMons[b].type1;
 if(p==BATTLEMON_TYPE_2)return c->battleMons[b].type2;
 return c->battleMons[b].moves[p-BATTLEMON_MOVE_1];
}
static int Battler_HeldItemEffect(BattleContext *c,int b) { return c->battleMons[b].itemEffect; }
static int Battler_HeldItemPower(BattleContext *c,int b,int m) { return c->battleMons[b].itemPower; }
static int BattleSystem_GetItemData(BattleContext *c,int i,int p) { return 0; }
static int BattleSystem_RandNext(BattleSystem *s) { return 0; }
static void BattleSystem_DecPPForPressure(BattleContext *c,int d,int a) { c->pressureCosts++; }
static void BattleScript_Iter(BattleContext *c,int n) { c->scriptCursor+=n; }
static int BattleScript_Read(BattleContext *c) { return c->scriptArg; }
static int BattleScript_Battler(BattleSystem *s,BattleContext *c,int b) { return b; }
static int BattleSystem_Defender(BattleSystem *s,BattleContext *c,int a,int m,int f,int r) { return a^1; }
static int BattleSystem_Divide(int n,int d) { return n/d ? n/d : (n<0 ? -1 : 1); }
'''
header=(ROOT/'include/battle/battle_lib.h').read_text()
code+=re.search(r'enum CountAbilityMode \{.*?\};',header,re.S)[0]+'\n'
code+=function(lib,'int BattleSystem_CountAbility(BattleSystem *battleSys, BattleContext *battleCtx, enum CountAbilityMode mode, int battler, int ability)')+'\n'
for table in ('static const Fraction sStatStageBoosts[]', 'static const u8 sSpeedHalvingItemEffects[]'):
    code += re.search(re.escape(table) + r' = \{.*?\n};',lib,re.S)[0]+'\n'
for signature in (
 'static inline int CompareSpeed_ApplySimple(BattleContext *battleCtx, int battler, int stage)',
 's8 BattleSystem_GetMovePriority(BattleContext *battleCtx, int battler, u16 move)',
 'void BattleSystem_RecordPranksterMoves(BattleSystem *battleSys, BattleContext *battleCtx)',
 'BOOL BattleSystem_PranksterBlocksDarkRecipient(BattleSystem *battleSys, BattleContext *battleCtx, int attacker, int defender)',
 'BOOL BattleSystem_PranksterBlocksTarget(BattleSystem *battleSys, BattleContext *battleCtx, int attacker, int defender, u16 move)',
 'int BattleSystem_MagicBounceTarget(BattleSystem *battleSys, BattleContext *battleCtx)',
 'u8 BattleSystem_CompareBattlerSpeed(BattleSystem *battleSys, BattleContext *battleCtx, int battler1, int battler2, BOOL ignoreQuickClaw)',
 'static u16 BoostSandForceMovePower(u16 power, u8 ability, u8 type, BOOL sandActive)'):
    code += function(lib,signature)+'\n'
code += function(controller,'static BOOL BattleControllerPlayer_MoveStolen(BattleSystem *battleSys, BattleContext *battleCtx)')+'\n'
for name in ('MagicCoat','TryPerishSong','EndOfTurnWeatherEffect'):
    code += function(script,f'static BOOL BtlCmd_{name}(BattleSystem *battleSys, BattleContext *battleCtx)')+'\n'
# Execute the actual damage-calculation weather block for all four stats.
start=lib.index('    if (NO_CLOUD_NINE) {\n        if ((fieldConditions & FIELD_CONDITION_SUNNY) && attackerParams.ability == ABILITY_SOLAR_POWER)')
end=lib.index('    if (MOVE_DATA(move).effect == BATTLE_EFFECT_HALVE_DEFENSE)',start)
code+=r"""
static void ApplyDamageWeather(BattleSystem *battleSys,BattleContext *battleCtx,int attacker,int defender,int *stats) {
 int attackStat=stats[0],defenseStat=stats[1],spAttackStat=stats[2],spDefenseStat=stats[3];
 u32 fieldConditions=battleCtx->fieldConditionsMask;
 Mon attackerParams=battleCtx->battleMons[attacker],defenderParams=battleCtx->battleMons[defender];
"""+lib[start:end]+r"""
 stats[0]=attackStat;stats[1]=defenseStat;stats[2]=spAttackStat;stats[3]=spDefenseStat;
}
"""
code += 'int main(void) { BattleContext ctx={0};\n'
for name in ('taunt','tackle','quick_attack','protect','roar','stealth_rock','perish_song','curse','nature_power','thunder_wave','growl'):
    d=json.loads((ROOT/'res/moves'/name/'data.json').read_text())
    code += f'ctx.moveTable[MOVE_{name.upper()}]=(Move){{{d["class"]},{d["priority"]},{d["range"]},{"|".join(d["flags"]) or "0"}}};\n'
code += r'''
for(int i=0;i<4;i++) {
 ctx.battleMons[i].curHP=ctx.battleMons[i].maxHP=160;
 ctx.battleMons[i].speed=100;
 ctx.battleMons[i].statBoosts[BATTLE_STAT_SPEED]=6;
 ctx.battleMons[i].type1=ctx.battleMons[i].type2=TYPE_NORMAL;
 ctx.monSpeedOrder[i]=i;
 ctx.battlerActions[i][BATTLE_ACTION_SELECTED_COMMAND]=PLAYER_INPUT_FIGHT;
 ctx.battleMons[i].moves[0]=MOVE_TACKLE;
}
// Real speed comparator: priority takes precedence over speed, Trick Room and Quick Claw.
ctx.battleMons[0].ability=ABILITY_PRANKSTER; ctx.battleMons[0].speed=10;
ctx.battleMons[0].moves[0]=MOVE_TAUNT;
assert(BattleSystem_CompareBattlerSpeed(0,&ctx,0,1,FALSE)==COMPARE_SPEED_FASTER);
assert(BattleSystem_CompareBattlerSpeed(0,&ctx,0,1,TRUE)==COMPARE_SPEED_SLOWER);
ctx.battleMons[1].itemEffect=HOLD_EFFECT_SOMETIMES_PRIORITY;ctx.battleMons[1].itemPower=20;
assert(BattleSystem_CompareBattlerSpeed(0,&ctx,0,1,FALSE)==COMPARE_SPEED_FASTER);
ctx.fieldConditionsMask=FIELD_CONDITION_TRICK_ROOM;
assert(BattleSystem_CompareBattlerSpeed(0,&ctx,0,1,FALSE)==COMPARE_SPEED_FASTER);
ctx.fieldConditionsMask=0;ctx.battleMons[1].itemEffect=0;
ctx.battleMons[1].moves[0]=MOVE_QUICK_ATTACK;
assert(BattleSystem_CompareBattlerSpeed(0,&ctx,0,1,FALSE)==COMPARE_SPEED_SLOWER);
assert(BattleSystem_GetMovePriority(&ctx,0,MOVE_PROTECT)==ctx.moveTable[MOVE_PROTECT].priority+1);
assert(BattleSystem_GetMovePriority(&ctx,0,MOVE_ROAR)==-5);
assert(BattleSystem_GetMovePriority(&ctx,0,MOVE_TACKLE)==0);
ctx.battleMons[0].suppressed=1;
assert(BattleSystem_CompareBattlerSpeed(0,&ctx,0,1,FALSE)==COMPARE_SPEED_SLOWER);
ctx.battleMons[0].suppressed=0;
// Provenance survives called damaging moves and ability loss, but never boosts attacks.
BattleSystem_RecordPranksterMoves(0,&ctx);assert(ctx.pranksterBoostedMask==1);
ctx.battleMons[1].type2=ctx.battleMons[2].type2=TYPE_DARK;
assert(BattleSystem_PranksterBlocksTarget(0,&ctx,0,1,MOVE_TAUNT));
assert(!BattleSystem_PranksterBlocksTarget(0,&ctx,0,2,MOVE_TAUNT));
assert(!BattleSystem_PranksterBlocksTarget(0,&ctx,0,BATTLER_NONE,MOVE_TAUNT));
assert(!BattleSystem_PranksterBlocksTarget(0,&ctx,0,1,MOVE_STEALTH_ROCK));
assert(!BattleSystem_PranksterBlocksTarget(0,&ctx,0,1,MOVE_PROTECT));
ctx.battleMons[0].type1=TYPE_GHOST;
assert(BattleSystem_PranksterBlocksTarget(0,&ctx,0,1,MOVE_CURSE));
ctx.battleMons[0].type1=TYPE_NORMAL;
ctx.battleMons[0].ability=ABILITY_NONE;
assert(BattleSystem_PranksterBlocksTarget(0,&ctx,0,1,MOVE_TACKLE));
BattleSystem_RecordPranksterMoves(0,&ctx);assert(ctx.pranksterBoostedMask==0);
assert(!BattleSystem_PranksterBlocksTarget(0,&ctx,0,1,MOVE_TAUNT));
// Real controller schedules reflection; the native opcode swaps ownership exactly once.
ctx.attacker=0;ctx.defender=1;ctx.moveCur=ctx.moveTemp=MOVE_TAUNT;
ctx.battleMons[1].ability=ABILITY_MAGIC_BOUNCE;
assert(BattleControllerPlayer_MoveStolen(0,&ctx));
assert(ctx.loadedScript==subscript_magic_bounce && ctx.pressureCosts==0);
BtlCmd_MagicCoat(0,&ctx);
assert(ctx.attacker==1 && ctx.defender==0 && ctx.magicCoatMon==0);
assert(ctx.battleStatusMask2 & SYSCTL_MAGIC_COAT_REFLECTED);
ctx.battleMons[0].ability=ABILITY_MAGIC_BOUNCE;ctx.turnFlags[0].magicCoat=1;
assert(!BattleControllerPlayer_MoveStolen(0,&ctx));
ctx.pranksterBoostedMask=2;ctx.battleMons[0].type2=TYPE_DARK;
assert(!BattleSystem_PranksterBlocksDarkRecipient(0,&ctx,1,0));
ctx.battleMons[1].ability=ABILITY_PRANKSTER; // Magic Coat used by Prankster can still be blocked.
assert(BattleSystem_PranksterBlocksDarkRecipient(0,&ctx,1,0));
ctx.battleStatusMask2=0;ctx.attacker=0;ctx.defender=1;ctx.turnFlags[0].magicCoat=0;
ctx.pranksterBoostedMask=0;ctx.battleMons[0].ability=ABILITY_NONE;
ctx.battleMons[1].ability=ABILITY_MAGIC_BOUNCE;
ctx.battleMons[1].suppressed=1;assert(BattleSystem_MagicBounceTarget(0,&ctx)==BATTLER_NONE);
ctx.battleMons[1].suppressed=0;ctx.battleMons[0].ability=ABILITY_MOLD_BREAKER;
assert(BattleSystem_MagicBounceTarget(0,&ctx)==BATTLER_NONE);
ctx.battleMons[0].ability=ABILITY_NONE;ctx.moveCur=MOVE_TACKLE;
assert(BattleSystem_MagicBounceTarget(0,&ctx)==BATTLER_NONE);
ctx.moveCur=MOVE_TAUNT;ctx.battleMons[1].moveEffectsMask=MOVE_EFFECT_SEMI_INVULNERABLE;
assert(BattleSystem_MagicBounceTarget(0,&ctx)==BATTLER_NONE);
ctx.battleMons[1].moveEffectsMask=0;
// Side hazards are reflected by a living partner even when the nominal target lacks Bounce.
ctx.battleMons[1].ability=ABILITY_NONE;ctx.battleMons[3].ability=ABILITY_MAGIC_BOUNCE;
ctx.moveCur=MOVE_STEALTH_ROCK;
assert(BattleControllerPlayer_MoveStolen(0,&ctx));assert(ctx.defender==3);
BtlCmd_MagicCoat(0,&ctx);assert(ctx.attacker==3 && ctx.defender==0);
ctx.battleStatusMask2=0;ctx.attacker=0;ctx.defender=1;
ctx.battleMons[3].curHP=0;assert(BattleSystem_MagicBounceTarget(0,&ctx)==BATTLER_NONE);
ctx.battleMons[3].curHP=160;
// Perish Song exempts Dark opponents from Prankster, but affects the user and allies.
ctx.pranksterBoostedMask=1;ctx.battleMons[0].ability=ABILITY_PRANKSTER;
ctx.moveCur=MOVE_PERISH_SONG;BtlCmd_TryPerishSong(0,&ctx);
assert(ctx.battleMons[0].moveEffectsData.perishSongTurns==3);
assert(ctx.battleMons[2].moveEffectsData.perishSongTurns==3);
assert(!(ctx.battleMons[1].moveEffectsMask & MOVE_EFFECT_PERISH_SONG));
assert(ctx.battleMons[3].moveEffectsData.perishSongTurns==3);
ctx.pranksterBoostedMask=0;BtlCmd_TryPerishSong(0,&ctx);
assert(ctx.battleMons[1].moveEffectsData.perishSongTurns==3);
// Sand Force boosts exactly three types in active sand and protects even non-sand types.
for(int t=0;t<=TYPE_FAIRY;t++) {
 int boosted=t==TYPE_ROCK||t==TYPE_GROUND||t==TYPE_STEEL;
 assert(BoostSandForceMovePower(100,ABILITY_SAND_FORCE,t,TRUE)==(boosted?130:100));
 assert(BoostSandForceMovePower(100,ABILITY_SAND_FORCE,t,FALSE)==100);
 assert(BoostSandForceMovePower(100,ABILITY_NONE,t,TRUE)==100);
}
ctx.fieldConditionsMask=FIELD_CONDITION_SANDSTORM;ctx.scriptArg=0;
ctx.battleMons[0].ability=ABILITY_SAND_FORCE;
BtlCmd_EndOfTurnWeatherEffect(0,&ctx);assert(ctx.hpCalcTemp==0);
ctx.battleMons[0].suppressed=1;
BtlCmd_EndOfTurnWeatherEffect(0,&ctx);assert(ctx.hpCalcTemp==-10);
weatherEnabled=0;BtlCmd_EndOfTurnWeatherEffect(0,&ctx);assert(ctx.hpCalcTemp==0);
// Custom Flower Gift boosts all five stats, for the bearer and living allies.
ctx=(BattleContext){0};weatherEnabled=1;
for(int i=0;i<4;i++) {
 ctx.battleMons[i].curHP=ctx.battleMons[i].maxHP=160;
 ctx.battleMons[i].speed=100;ctx.battleMons[i].statBoosts[BATTLE_STAT_SPEED]=6;
 ctx.battleMons[i].type1=ctx.battleMons[i].type2=TYPE_NORMAL;
}
ctx.battleMons[0].ability=ctx.battleMons[1].ability=ABILITY_FLOWER_GIFT;
for(int b=0;b<4;b++) {
 ctx.fieldConditionsMask=FIELD_CONDITION_SUNNY_TEMP;
 int stats[4]={100,100,100,100};ApplyDamageWeather(0,&ctx,b,b^1,stats);
 for(int k=0;k<4;k++)assert(stats[k]==150);
 BattleSystem_CompareBattlerSpeed(0,&ctx,b,b^1,TRUE);assert(ctx.monSpeedValues[b]==150);
 assert(ctx.battleMons[b].curHP==160 && ctx.battleMons[b].maxHP==160);
 // Clearing sunlight immediately removes the modifiers.
 ctx.fieldConditionsMask=0;int plain[4]={100,100,100,100};ApplyDamageWeather(0,&ctx,b,b^1,plain);
 for(int k=0;k<4;k++)assert(plain[k]==100);
}
ctx.fieldConditionsMask=FIELD_CONDITION_SUNNY_PERM;
int permanent[4]={100,100,100,100};ApplyDamageWeather(0,&ctx,0,1,permanent);
for(int k=0;k<4;k++)assert(permanent[k]==150);
ctx.battleMons[2].ability=ABILITY_FLOWER_GIFT;
BattleSystem_CompareBattlerSpeed(0,&ctx,0,1,TRUE);assert(ctx.monSpeedValues[0]==150); // no double stacking
ctx.battleMons[0].suppressed=ctx.battleMons[2].suppressed=1;
int suppressed[4]={100,100,100,100};ApplyDamageWeather(0,&ctx,0,1,suppressed);
assert(suppressed[0]==100 && suppressed[2]==100 && suppressed[1]==150 && suppressed[3]==150);
BattleSystem_CompareBattlerSpeed(0,&ctx,0,1,TRUE);assert(ctx.monSpeedValues[0]==100);
ctx.battleMons[0].suppressed=ctx.battleMons[2].suppressed=0;
ctx.battleMons[0].curHP=ctx.battleMons[2].curHP=0;
assert(!BattleSystem_CountAbility(0,&ctx,COUNT_ALIVE_BATTLERS_OUR_SIDE,0,ABILITY_FLOWER_GIFT));
ctx.battleMons[0].curHP=ctx.battleMons[2].curHP=160;
for(int ability=0;ability<2;ability++) {
 ctx.battleMons[3].ability=ability?ABILITY_AIR_LOCK:ABILITY_CLOUD_NINE;
 int blocked[4]={100,100,100,100};ApplyDamageWeather(0,&ctx,0,1,blocked);
 for(int k=0;k<4;k++)assert(blocked[k]==100);
 BattleSystem_CompareBattlerSpeed(0,&ctx,0,1,TRUE);assert(ctx.monSpeedValues[0]==100);
}
ctx.battleMons[3].ability=ABILITY_NONE;
ctx.battleMons[0].ability=ABILITY_MOLD_BREAKER;
int mold[4]={100,100,100,100};ApplyDamageWeather(0,&ctx,0,1,mold);
assert(mold[0]==150 && mold[2]==150 && mold[1]==100 && mold[3]==100); // ally buffs remain, defensive buffs bypassed
// Hail still boosts Ice Defense alone and damages eligible non-Ice Pokemon.
ctx.fieldConditionsMask=FIELD_CONDITION_HAILING_TEMP;
ctx.battleMons[1].type2=TYPE_ICE;
int hail[4]={100,100,100,100};ApplyDamageWeather(0,&ctx,0,1,hail);
assert(hail[0]==100 && hail[1]==150 && hail[2]==100 && hail[3]==100);
ctx.scriptArg=0;BtlCmd_EndOfTurnWeatherEffect(0,&ctx);assert(ctx.hpCalcTemp==-10);
ctx.scriptArg=1;BtlCmd_EndOfTurnWeatherEffect(0,&ctx);assert(ctx.hpCalcTemp==0);
return 0;
}
'''
# Live wiring and data ensure helper results reach actual battle commands.
assert 'movePower = BoostSandForceMovePower(movePower, attackerParams.ability, moveType,' in lib
assert 'FIELD_CONDITION_SANDSTORM) && NO_CLOUD_NINE' in lib
ordering=function(controller,'static void BattleControllerPlayer_CalcTurnOrder(BattleSystem *battleSys, BattleContext *battleCtx)')
assert ordering.index('BattleSystem_RecordPranksterMoves') > ordering.index('Mega')
assert 'BattleSystem_PranksterBlocksTarget' in function(controller,'static void BattleControllerPlayer_TryMove(BattleSystem *battleSys, BattleContext *battleCtx)')
for move in ('taunt','roar','whirlwind','stealth_rock','toxic_spikes','spikes','defog','disable','encore'):
    assert 'MOVE_FLAG_CAN_MAGIC_COAT' in json.loads((ROOT/'res/moves'/move/'data.json').read_text())['flags'],move
with tempfile.TemporaryDirectory(prefix='bounce-sand-prankster-') as work:
    p=Path(work);(p/'test.c').write_text(code)
    subprocess.run(['gcc','-std=c99','-O2','-I',str(ROOT/'build'),'-I',str(ROOT/'include'),str(p/'test.c'),'-o',str(p/'test')],check=True)
    subprocess.run([str(p/'test')],check=True)
print('Passed: real priority sorting, suppression, Dark/called-move immunity, reflection dispatch and retargeting, doubles hazards, Mold Breaker, reflection loops, Perish Song, Sand Force power/weather immunity, all-five-stat Flower Gift/self/allies/suppression/Mold Breaker, and hail Defense/chip damage.')
