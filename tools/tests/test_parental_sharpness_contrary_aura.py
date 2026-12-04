#!/usr/bin/env python3
"""Exercise live stat changes, hit loops, type damage and exact slicing membership."""
import json
from pathlib import Path
import re
import subprocess
import tempfile
ROOT=Path(__file__).resolve().parents[2]
lib=(ROOT/'src/battle/battle_lib.c').read_text()
controller=(ROOT/'src/battle/battle_controller_player.c').read_text()
script=(ROOT/'src/battle/battle_script.c').read_text()
def function(s,sig):
    match=re.search(re.escape(sig)+r'\n\{.*?\n}',s,re.S)
    assert match,sig
    return match[0]+'\n'
# Reuse the established engine fixture, extending only data used by real handlers.
fixture=(ROOT/'tools/tests/test_four_mega_abilities.py').read_text()
code=re.search(r"code = r'''(.*?)'''",fixture,re.S)[1]
code=code.replace('int type, power, effect, effectChance, class, flags;','int type, power, effect, effectChance, class, flags, range;')
code=code.replace('int itemEffect, itemPower; u32 statusVolatile, moveEffectsMask;', 'int itemEffect, itemPower, status, statBoosts[8]; u32 statusVolatile, moveEffectsMask;')
code=code.replace('} Mon;', '} Mon;\ntypedef Mon BattleMon;')
code=code.replace('int command, commandNext, loadedScript, parentalBondActive, multiHitCounter, parentalBondRecoilPending;',r'''
    int command, commandNext, loadedScript, parentalBondActive, multiHitCounter, parentalBondRecoilPending;
    int hitDamage;
    int multiHitNumHits,multiHitLoop,multiHitAccuracyCheck,multiHitCheckFlags;
    int faintedMon,criticalMul,msgTemp,scriptTemp,scriptCursor,scriptReadCursor;
    int sideEffectParam,msgItemTemp,magicCoatMon,scriptArgs[8],monSpeedOrder[4];
    u32 battlersSwitchingMask,sideEffectFlags,sideEffectDirectFlags;
    struct { int id,tags,params[8]; } msgBuffer;
    struct { int mistTurns,followMe,followMeUser; } sideConditions[2];
''')
code=code.replace('int shellBellDamageDealt;', 'int shellBellDamageDealt,lightningRodActivated,stormDrainActivated;')
code=code.replace('static int BattleSystem_GetMaxBattlers(BattleSystem *sys) { return 2; }','static int BattleSystem_GetMaxBattlers(BattleSystem *sys) { return 4; }')
code=code.replace('int magnetRiseTurns;', 'int magnetRiseTurns; u32 stockpileDefBoosts:3; u32 stockpileSpDefBoosts:3;')
code=code.replace('int scriptCursor,scriptReadCursor;', 'int scriptCursor,scriptReadCursor;')
code=code.replace('int sideEffectParam,msgItemTemp,magicCoatMon,scriptArgs[8],monSpeedOrder[4];', 'int sideEffectParam,msgItemTemp,magicCoatMon,scriptArgs[8],monSpeedOrder[4],varTemp;')
get_start=code.index('static int BattleMon_Get(')
get_end=code.index('\n',get_start)
stock_cases=re.search(r'    case BATTLEMON_STOCKPILE_DEF_BOOSTS:.*?(?=    case BATTLEMON_TRUANT:)',lib,re.S)[0]
code=code[:get_start]+r'''static int BattleMon_Get(BattleContext *c,int b,int param,void *v) {
 Mon *battleMon=&c->battleMons[b];
 if(param>=BATTLEMON_ATTACK_STAGE && param<=BATTLEMON_EVASION_STAGE)return battleMon->statBoosts[param-BATTLEMON_HP_STAGE];
 switch(param) {
'''+stock_cases+r'''
 case BATTLEMON_TYPE_1:return battleMon->type1;
 case BATTLEMON_TYPE_2:return battleMon->type2;
 default:return 0;
 }
}
'''+code[get_end:]
code += r'''
#include "constants/battle/battle_script.h"
#include "generated/battle_sub_animations.h"
#include "generated/battle_script_opcodes.h"
#include "generated/battle_script_vars.h"
#include "generated/battle_subscripts.h"
#include "generated/battle_message_tags.h"
#include "res/text/bank/battle_strings.h"
#define FOLLOW_ME_USER(s) battleCtx->sideConditions[s].followMeUser
#define FOLLOW_ME_MON(s) battleCtx->battleMons[FOLLOW_ME_USER(s)]
#define BATTLE_CONTROL_LOOP_MULTI_HIT 102
#define BATTLE_CONTROL_TRY_MOVE 100
#define BATTLE_CONTROL_LOOP_FAINTED 101
#define NARC_INDEX_BATTLE__SKILL__WAZA_SEQ 1
#define subscript_hit_x_times 12
#define FLAG_NEGATE(v) (~(v))
static int FlagIndex(int v) { return 1<<v; }
static int BattleScript_Battler(BattleSystem *s,BattleContext *c,int b) { return b; }
static int *BattleScript_VarAddress(BattleSystem *s,BattleContext *c,int v) {
 if(v==BTLVAR_PARENTAL_BOND_ACTIVE)return &c->parentalBondActive;
 if(v==BTLVAR_PARENTAL_BOND_RECOIL_PENDING)return &c->parentalBondRecoilPending;
 return &c->varTemp;
}
static void BattleAI_SetAbility(BattleContext *c,int b,int v) { c->battleMons[b].ability=v; }
static void BattleMon_CopyToParty(BattleSystem *s,BattleContext *c,int b) { }
static void BattleMon_Set(BattleContext *c,int b,int p,int *v) {
 if(p>=BATTLEMON_ATTACK_STAGE && p<=BATTLEMON_EVASION_STAGE)c->battleMons[b].statBoosts[p-BATTLEMON_HP_STAGE]=*v;
 if(p==BATTLEMON_STOCKPILE_DEF_BOOSTS)c->battleMons[b].moveEffectsData.stockpileDefBoosts=*v;
 if(p==BATTLEMON_STOCKPILE_SPDEF_BOOSTS)c->battleMons[b].moveEffectsData.stockpileSpDefBoosts=*v;
}
static int BattleSystem_GetBattlerSide(BattleSystem *s,int b) { return b&1; }
static void BattleScript_Iter(BattleContext *c,int n) { c->scriptCursor+=n; }
static int BattleScript_Read(BattleContext *c) { return c->scriptArgs[c->scriptReadCursor++]; }
static int BattleSystem_NicknameTag(BattleContext *c,int b) { return b; }
static int BattleSystem_Defender(BattleSystem *s,BattleContext *c,int a,int m,int f,int r) { return a^1; }
static void BattleSystem_LoadScript(BattleContext *c,int n,int m) { c->loadedScript=m; }
static void BattleController_EmitClearMessageBox(BattleSystem *s) { }
'''
for sig in (
 'int BattleSystem_StatChangeDelta(BattleContext *battleCtx, int source, int target, int delta)',
 'BOOL BattleSystem_StatChangeAtLimit(BattleContext *battleCtx, int source, int target, int stat, int delta)',
 'void BattleSystem_TryParentalBond(BattleSystem *battleSys, BattleContext *battleCtx)',
 'static u16 BoostSharpnessMovePower(u16 power, u16 move, u8 ability)',
 'static int ApplyAuraGuardDamage(int damage, BOOL contact, BOOL abilityApplies)',
 'static int ApplyParentalBondDamage(int damage, BOOL secondHit)',
 'static int ApplyMultiscaleDamage(int damage, int hp, int maxHP, BOOL abilityApplies)',
 'u8 BattleSystem_ApplyMoveTypeAbility(u16 move, u8 ability, u8 type)',
 'u8 BattleSystem_GetMoveType(BattleContext *battleCtx, int attacker, u16 move, u8 inType)',
 'void BattleSystem_SetupLoop(BattleSystem *battleSys, BattleContext *battleCtx)',
 'static BOOL MoveHasSheerForceEffect(u16 effect, u8 chance, u8 moveClass)',
 'BOOL BattleSystem_SheerForceApplies(BattleContext *battleCtx, int attacker, u16 move)',
 'static u32 SheerForceSecondaryFlags(u32 flags, u16 effect)',
 'static inline void SetupSideEffect(BattleContext *battleCtx, int *effect, int source)',
 'BOOL BattleSystem_TriggerSecondaryEffect(BattleSystem *battleSys, BattleContext *battleCtx, int *effect)'):
    code+=function(lib,sig)
code+=function(lib,'static int ApplyTypeMultiplier(BattleContext *battleCtx, int attacker, int mul, int damage, BOOL update, u32 *moveStatus)')
code+=re.search(r'static const u8 sTypeMatchupMultipliers\[\]\[3\] = \{.*?\n};',lib,re.S)[0]+'\n'
code+=function(lib,'int BattleSystem_ApplyTypeChart(BattleSystem *battleSys, BattleContext *battleCtx, int move, int inType, int attacker, int defender, int damage, u32 *moveStatusMask)')
for sig in (
 'static inline BOOL AbilityBlocksSpecificStatReduction(BattleContext *battleCtx, int statOffset, int ability, int stat)',
 'static inline void SetupNicknameStatMsg(BattleContext *battleCtx, int msgID, int statOffset)',
 'static inline void SetupNicknameAbilityStatMsg(BattleContext *battleCtx, int msgID, int statOffset)',
 'static inline void SetupNicknameAbilityNicknameAbilityMsg(BattleContext *battleCtx, int msgID)',
 'static BOOL BtlCmd_ChangeStatStage(BattleSystem *battleSys, BattleContext *battleCtx)',
 'static BOOL BtlCmd_MagicCoat(BattleSystem *battleSys, BattleContext *battleCtx)',
 'static BOOL BtlCmd_BoostRandomStatBy2(BattleSystem *battleSys, BattleContext *battleCtx)',
 'static BOOL BtlCmd_UpdateMonData(BattleSystem *battleSys, BattleContext *battleCtx)',
 'static BOOL BtlCmd_UpdateMonDataFromVar(BattleSystem *battleSys, BattleContext *battleCtx)',
 'static BOOL BtlCmd_CompareVarToValue(BattleSystem *battleSys, BattleContext *battleCtx)',
 'static BOOL BtlCmd_UpdateVar(BattleSystem *battleSys, BattleContext *battleCtx)'):
    code+=function(script,sig)
code+=function(controller,'static void BattleControllerPlayer_LoopMultiHit(BattleSystem *battleSys, BattleContext *battleCtx)')
code+=r'''
static void change(BattleContext *c,int source,int target,int param,int type) {
 c->attacker=source;c->sideEffectMon=target;c->sideEffectParam=param;c->sideEffectType=type;
 c->scriptReadCursor=0;c->scriptArgs[0]=10;c->scriptArgs[1]=20;c->scriptArgs[2]=30;
 BtlCmd_ChangeStatStage(0,c);
}
int main(void) {
 BattleContext ctx={0};u32 status=0;
 ctx.attacker=0;ctx.defender=1;ctx.faintedMon=BATTLER_NONE;
 for(int b=0;b<4;b++) {
  ctx.monSpeedOrder[b]=b;ctx.battleMons[b].curHP=ctx.battleMons[b].maxHP=100;
  ctx.battleMons[b].type1=ctx.battleMons[b].type2=TYPE_NORMAL;
  for(int st=0;st<8;st++)ctx.battleMons[b].statBoosts[st]=6;
 }
'''
# Decode each real recoil script's wrapper and run its actual comparison/update opcodes.
for name in ('recoil_1_4','recoil_1_3','recoil_1_2','struggle'):
    wrapper=(ROOT/'res/battle/scripts/subscripts'/f'subscript_{name}.s').read_text()
    assert 'CompareVarToValue OPCODE_EQU, BTLVAR_PARENTAL_BOND_ACTIVE, 0, _NativeRecoil' in wrapper
    recoil=re.search(r'UpdateVar OPCODE_SET, BTLVAR_PARENTAL_BOND_RECOIL_PENDING, (BATTLE_SUBSCRIPT_[A-Z0-9_]+)',wrapper)[1]
    code+=f'''ctx.parentalBondActive=1;ctx.parentalBondRecoilPending=0;ctx.scriptCursor=0;ctx.scriptReadCursor=0;
ctx.scriptArgs[0]=OPCODE_EQU;ctx.scriptArgs[1]=BTLVAR_PARENTAL_BOND_ACTIVE;ctx.scriptArgs[2]=0;ctx.scriptArgs[3]=100;
BtlCmd_CompareVarToValue(0,&ctx);assert(ctx.scriptCursor==1);
ctx.scriptReadCursor=0;ctx.scriptArgs[0]=OPCODE_SET;ctx.scriptArgs[1]=BTLVAR_PARENTAL_BOND_RECOIL_PENDING;ctx.scriptArgs[2]={recoil};
BtlCmd_UpdateVar(0,&ctx);assert(ctx.parentalBondRecoilPending=={recoil});
ctx.parentalBondActive=0;ctx.scriptCursor=0;ctx.scriptReadCursor=0;
ctx.scriptArgs[0]=OPCODE_EQU;ctx.scriptArgs[1]=BTLVAR_PARENTAL_BOND_ACTIVE;ctx.scriptArgs[2]=0;ctx.scriptArgs[3]=100;
BtlCmd_CompareVarToValue(0,&ctx);assert(ctx.scriptCursor==101);ctx.parentalBondRecoilPending=0;
'''
# Fixed, independently reviewed Champions membership. Test EVERY native move,
# including non-contact Air Cutter/Air Slash/Razor Leaf/Psycho Cut and claw changes.
sharp={'dual_chop','secret_sword','bitter_blade','aerial_ace','air_cutter','air_slash','cross_poison','cut','fury_cutter','leaf_blade','night_slash','psycho_cut','razor_leaf','slash','x_scissor'}
for p in sorted((ROOT/'res/moves').glob('*/data.json')):
    d=json.loads(p.read_text());name=p.parent.name;move='MOVE_'+name.upper()
    power=d['power'];expected=(power*3)//2 if name in sharp else power
    code+=f'assert(BoostSharpnessMovePower({power},{move},ABILITY_SHARPNESS)=={expected});\n'
    code+=f'assert(BoostSharpnessMovePower({power},{move},ABILITY_NONE)=={power});\n'
    code+=f'ctx.moveTable[{move}]=(Move){{{d["type"]},{power},{d["effect"]["type"]},{d["effect"]["chance"]},{d["class"]},{"|".join(d["flags"]) or "0"},{d["range"]}}};\n'
code+=r'''
// Contrary reverses Superpower, reflected Growl, boosts, all seven stats and limits.
ctx.battleMons[0].ability=ABILITY_CONTRARY;
change(&ctx,0,0,MOVE_SUBSCRIPT_PTR_ATTACK_DOWN_1_STAGE,SIDE_EFFECT_TYPE_DIRECT);
change(&ctx,0,0,MOVE_SUBSCRIPT_PTR_DEFENSE_DOWN_1_STAGE,SIDE_EFFECT_TYPE_DIRECT);
assert(ctx.battleMons[0].statBoosts[BATTLE_STAT_ATTACK]==7);
assert(ctx.battleMons[0].statBoosts[BATTLE_STAT_DEFENSE]==7);
assert(ctx.scriptTemp==BATTLE_ANIMATION_STAT_BOOST);
ctx.attacker=0;ctx.defender=1;ctx.moveSelfEffectApplied=FALSE;ctx.moveCur=MOVE_GROWL;
ctx.battleMons[1].ability=ABILITY_MAGIC_BOUNCE;
BtlCmd_MagicCoat(0,&ctx);assert(ctx.attacker==1 && ctx.defender==0);
change(&ctx,1,0,MOVE_SUBSCRIPT_PTR_ATTACK_DOWN_1_STAGE,SIDE_EFFECT_TYPE_DIRECT);
assert(ctx.battleMons[0].statBoosts[BATTLE_STAT_ATTACK]==8);
assert(ctx.msgBuffer.id==BattleStrings_Text_PokemonsStatRose_Ally);
ctx.battleStatusMask2=0;
for(int i=0;i<7;i++) {
 ctx.battleMons[0].statBoosts[BATTLE_STAT_ATTACK+i]=6;
 change(&ctx,0,0,MOVE_SUBSCRIPT_PTR_ATTACK_UP_2_STAGES+i,SIDE_EFFECT_TYPE_DIRECT);
 assert(ctx.battleMons[0].statBoosts[BATTLE_STAT_ATTACK+i]==4);
 change(&ctx,0,0,MOVE_SUBSCRIPT_PTR_ATTACK_DOWN_2_STAGES+i,SIDE_EFFECT_TYPE_DIRECT);
 assert(ctx.battleMons[0].statBoosts[BATTLE_STAT_ATTACK+i]==6);
}
ctx.battleMons[0].statBoosts[BATTLE_STAT_ATTACK]=12;
change(&ctx,0,0,MOVE_SUBSCRIPT_PTR_ATTACK_DOWN_2_STAGES,SIDE_EFFECT_TYPE_DIRECT);
assert(ctx.battleMons[0].statBoosts[BATTLE_STAT_ATTACK]==12);
assert(ctx.battleStatusMask & SYSCTL_FAIL_STAT_STAGE_CHANGE);
change(&ctx,0,0,MOVE_SUBSCRIPT_PTR_ATTACK_UP_2_STAGES,SIDE_EFFECT_TYPE_DIRECT);
assert(ctx.battleMons[0].statBoosts[BATTLE_STAT_ATTACK]==10);
ctx.battleMons[0].statBoosts[BATTLE_STAT_ATTACK]=0;
assert(BattleSystem_StatChangeAtLimit(&ctx,0,0,BATTLE_STAT_ATTACK,1));
change(&ctx,0,0,MOVE_SUBSCRIPT_PTR_ATTACK_DOWN_1_STAGE,SIDE_EFFECT_TYPE_DIRECT);
assert(ctx.battleMons[0].statBoosts[BATTLE_STAT_ATTACK]==1);
ctx.battleMons[0].suppressed=1;
change(&ctx,0,0,MOVE_SUBSCRIPT_PTR_ATTACK_DOWN_1_STAGE,SIDE_EFFECT_TYPE_DIRECT);
assert(ctx.battleMons[0].statBoosts[BATTLE_STAT_ATTACK]==0);
ctx.battleMons[0].suppressed=0;ctx.battleMons[0].statBoosts[BATTLE_STAT_ATTACK]=6;
ctx.battleMons[1].ability=ABILITY_MOLD_BREAKER;
change(&ctx,1,0,MOVE_SUBSCRIPT_PTR_ATTACK_DOWN_1_STAGE,SIDE_EFFECT_TYPE_DIRECT);
assert(ctx.battleMons[0].statBoosts[BATTLE_STAT_ATTACK]==5);
change(&ctx,1,0,MOVE_SUBSCRIPT_PTR_ATTACK_UP_2_STAGES,SIDE_EFFECT_TYPE_HELD_ITEM);
assert(ctx.battleMons[0].statBoosts[BATTLE_STAT_ATTACK]==3); // held berry uses its own source
ctx.battleMons[1].ability=ABILITY_NONE;ctx.battleMons[0].statusVolatile=VOLATILE_CONDITION_SUBSTITUTE;
change(&ctx,1,0,MOVE_SUBSCRIPT_PTR_ATTACK_DOWN_1_STAGE,SIDE_EFFECT_TYPE_DIRECT);
assert(ctx.battleMons[0].statBoosts[BATTLE_STAT_ATTACK]==3);
ctx.battleMons[0].statusVolatile=0;ctx.sideConditions[0].mistTurns=5;
change(&ctx,1,0,MOVE_SUBSCRIPT_PTR_ATTACK_DOWN_1_STAGE,SIDE_EFFECT_TYPE_DIRECT);
assert(ctx.battleMons[0].statBoosts[BATTLE_STAT_ATTACK]==4); // inverted boost bypasses Mist
change(&ctx,1,0,MOVE_SUBSCRIPT_PTR_ATTACK_UP_1_STAGE,SIDE_EFFECT_TYPE_DIRECT);
assert(ctx.battleMons[0].statBoosts[BATTLE_STAT_ATTACK]==4); // resulting drop is protected
ctx.sideConditions[0].mistTurns=0;
// Acupressure is eligible at +6 and ineligible at -6 with Contrary.
ctx.attacker=ctx.defender=0;ctx.scriptReadCursor=0;
for(int i=1;i<8;i++)ctx.battleMons[0].statBoosts[i]=12;
BtlCmd_BoostRandomStatBy2(0,&ctx);assert(ctx.sideEffectDirectFlags!=0);
ctx.sideEffectDirectFlags=0;ctx.scriptReadCursor=0;
for(int i=1;i<8;i++)ctx.battleMons[0].statBoosts[i]=0;
BtlCmd_BoostRandomStatBy2(0,&ctx);assert(ctx.sideEffectDirectFlags==0);
// Stockpile records signed reversed changes and cancels them even after ability loss.
ctx.battleMons[0].statBoosts[BATTLE_STAT_DEFENSE]=6;
for(int i=0;i<2;i++) {
 change(&ctx,0,0,MOVE_SUBSCRIPT_PTR_DEFENSE_UP_1_STAGE,SIDE_EFFECT_TYPE_DIRECT);
 ctx.scriptReadCursor=0;ctx.scriptArgs[0]=OPCODE_ADD;ctx.scriptArgs[1]=0;
 ctx.scriptArgs[2]=BATTLEMON_STOCKPILE_DEF_BOOSTS;ctx.scriptArgs[3]=1;
 BtlCmd_UpdateMonData(0,&ctx);
}
assert(ctx.battleMons[0].statBoosts[BATTLE_STAT_DEFENSE]==4);
assert(BattleMon_Get(&ctx,0,BATTLEMON_STOCKPILE_DEF_BOOSTS,0)==-2);
ctx.battleMons[0].ability=ABILITY_NONE;
ctx.scriptReadCursor=0;ctx.scriptArgs[0]=OPCODE_SUB_TO_ZERO;ctx.scriptArgs[1]=0;
ctx.scriptArgs[2]=BATTLEMON_DEFENSE_STAGE;ctx.scriptArgs[3]=0;ctx.varTemp=-2;
BtlCmd_UpdateMonDataFromVar(0,&ctx);assert(ctx.battleMons[0].statBoosts[BATTLE_STAT_DEFENSE]==6);
ctx.battleMons[0].statBoosts[BATTLE_STAT_DEFENSE]=11;ctx.scriptReadCursor=0;
BtlCmd_UpdateMonDataFromVar(0,&ctx);assert(ctx.battleMons[0].statBoosts[BATTLE_STAT_DEFENSE]==12);
// Real native two-hit loop: first is full, child is quarter, no duplicate PP/accuracy.
ctx.attacker=0;ctx.defender=1;ctx.battleMons[0].ability=ABILITY_PARENTAL_BOND;
ctx.moveSelfEffectApplied=FALSE;ctx.moveCur=MOVE_TACKLE;ctx.multiHitCounter=ctx.multiHitNumHits=0;ctx.parentalBondActive=0;
ctx.battleMons[1].ability=ABILITY_NONE;
BattleSystem_TryParentalBond(0,&ctx);assert(ctx.parentalBondActive && ctx.multiHitCounter==2);
assert(ctx.multiHitAccuracyCheck & SYSCTL_SKIP_PP_DECREMENT);
assert(ctx.multiHitAccuracyCheck & SYSCTL_SKIP_ACCURACY_CHECK);
ctx.battleMons[0].type1=ctx.battleMons[0].type2=TYPE_NORMAL;
assert(BattleSystem_ApplyTypeChart(0,&ctx,MOVE_TACKLE,0,0,1,100,&status)==150);
BattleControllerPlayer_LoopMultiHit(0,&ctx);
assert(ctx.multiHitCounter==1 && ctx.commandNext==BATTLE_CONTROL_TRY_MOVE && ctx.loadedScript==MOVE_TACKLE);
assert(BattleSystem_ApplyTypeChart(0,&ctx,MOVE_TACKLE,0,0,1,100,&status)==37);
assert(BattleSystem_ApplyTypeChart(0,&ctx,MOVE_TACKLE,0,0,1,-100,&status)==-37);
assert(ApplyParentalBondDamage(1,TRUE)==1 && ApplyParentalBondDamage(-1,TRUE)==-1);
assert(ApplyParentalBondDamage(0,TRUE)==0);
BattleControllerPlayer_LoopMultiHit(0,&ctx);assert(ctx.multiHitCounter==0 && ctx.msgTemp==2);
ctx.multiHitCounter=ctx.multiHitNumHits=2;ctx.faintedMon=1;ctx.loadedScript=0;
BattleControllerPlayer_LoopMultiHit(0,&ctx);assert(ctx.loadedScript==subscript_hit_x_times && ctx.msgTemp==1);
ctx.faintedMon=BATTLER_NONE;ctx.battleMons[0].status=MON_CONDITION_SLEEP;ctx.loadedScript=0;
BattleControllerPlayer_LoopMultiHit(0,&ctx);assert(ctx.loadedScript==subscript_hit_x_times);
ctx.battleMons[0].status=0;ctx.moveStatusFlags=MOVE_STATUS_MULTI_HIT_DISRUPTED;
BattleControllerPlayer_LoopMultiHit(0,&ctx);assert(ctx.commandNext==BATTLE_CONTROL_LOOP_FAINTED);
ctx.moveStatusFlags=0;ctx.parentalBondActive=0;ctx.multiHitNumHits=ctx.multiHitCounter=0;
ctx.moveSelfEffectApplied=FALSE;ctx.moveCur=MOVE_GROWL;BattleSystem_TryParentalBond(0,&ctx);assert(!ctx.parentalBondActive);
ctx.moveSelfEffectApplied=FALSE;ctx.moveCur=MOVE_TACKLE;ctx.multiHitNumHits=3;BattleSystem_TryParentalBond(0,&ctx);assert(!ctx.parentalBondActive);
ctx.multiHitNumHits=0;ctx.battleMons[0].suppressed=1;
BattleSystem_TryParentalBond(0,&ctx);assert(!ctx.parentalBondActive);ctx.battleMons[0].suppressed=0;
'''
for name in ('bounce','dig','dive','doom_desire','endeavor','explosion','fling','fly','future_sight','ice_ball','razor_wind','rollout','selfdestruct','shadow_force','skull_bash','sky_attack','solar_beam'):
    code+=f'ctx.moveSelfEffectApplied=FALSE;ctx.moveCur=MOVE_{name.upper()};BattleSystem_TryParentalBond(0,&ctx);assert(!ctx.parentalBondActive);\n'
code+=r'''
// A first-hit KO still applies a deferred self drop once, and recoil uses total actual damage.
ctx.moveSelfEffectApplied=FALSE;ctx.moveCur=MOVE_SUPERPOWER;ctx.parentalBondActive=1;ctx.multiHitNumHits=ctx.multiHitCounter=2;
ctx.sideEffectIndirectFlags=MOVE_SIDE_EFFECT_ON_HIT|MOVE_SIDE_EFFECT_TO_ATTACKER|MOVE_SUBSCRIPT_PTR_USER_ATK_AND_DEF_DOWN_1_STAGE;
int selfEffect;
assert(!BattleSystem_TriggerSecondaryEffect(0,&ctx,&selfEffect));
assert(ctx.parentalBondDeferredSelfFlags);
ctx.faintedMon=1;
BattleControllerPlayer_LoopMultiHit(0,&ctx);
assert(ctx.parentalBondDeferredSelfFlags==0 && ctx.commandNext==BATTLE_CONTROL_LOOP_MULTI_HIT);
assert(ctx.loadedScript==MOVE_SUBSCRIPT_PTR_USER_ATK_AND_DEF_DOWN_1_STAGE);
ctx.faintedMon=BATTLER_NONE;ctx.multiHitCounter=1;ctx.parentalBondRecoilPending=99;
ctx.selfTurnFlags[0].shellBellDamageDealt=-125;
BattleControllerPlayer_LoopMultiHit(0,&ctx);
assert(ctx.hitDamage==-125 && ctx.loadedScript==99 && ctx.parentalBondRecoilPending==0);
assert(!ctx.parentalBondActive && ctx.commandNext==BATTLE_CONTROL_LOOP_MULTI_HIT);
ctx.multiHitNumHits=0;ctx.parentalBondDeferredSelfFlags=0;
// Earthquake doubles only when it really has one living recipient.
ctx.moveSelfEffectApplied=FALSE;ctx.moveCur=MOVE_EARTHQUAKE;BattleSystem_TryParentalBond(0,&ctx);assert(!ctx.parentalBondActive);
ctx.battleMons[2].curHP=ctx.battleMons[3].curHP=0;
BattleSystem_TryParentalBond(0,&ctx);assert(ctx.parentalBondActive);
// Fixed damage retains full native damage; Aura Guard respects contact, suppression and Mold Breaker.
ctx.battleStatusMask=SYSCTL_IGNORE_TYPE_CHECKS|SYSCTL_IGNORE_IMMUNITIES;
assert(BattleSystem_ApplyTypeChart(0,&ctx,MOVE_SEISMIC_TOSS,0,0,1,50,&status)==50);
ctx.battleStatusMask=0;ctx.parentalBondActive=0;
ctx.battleMons[0].ability=ABILITY_NONE;
ctx.battleMons[1].ability=ABILITY_AURA_GUARD;
assert(BattleSystem_ApplyTypeChart(0,&ctx,MOVE_TACKLE,0,0,1,100,&status)==75);
assert(BattleSystem_ApplyTypeChart(0,&ctx,MOVE_FLAMETHROWER,0,0,1,100,&status)==100);
ctx.battleMons[0].type1=ctx.battleMons[0].type2=TYPE_PSYCHIC;
assert(BattleSystem_ApplyTypeChart(0,&ctx,MOVE_PSYCHO_CUT,0,0,1,100,&status)==150); // non-contact slicing
ctx.battleMons[0].type1=ctx.battleMons[0].type2=TYPE_GRASS;
assert(BattleSystem_ApplyTypeChart(0,&ctx,MOVE_GRASS_KNOT,0,0,1,100,&status)==75); // special contact
ctx.battleMons[1].suppressed=1;
assert(BattleSystem_ApplyTypeChart(0,&ctx,MOVE_GRASS_KNOT,0,0,1,100,&status)==150);
ctx.battleMons[1].suppressed=0;ctx.battleMons[0].ability=ABILITY_MOLD_BREAKER;
assert(BattleSystem_ApplyTypeChart(0,&ctx,MOVE_GRASS_KNOT,0,0,1,100,&status)==150);
assert(ApplyAuraGuardDamage(1,TRUE,TRUE)==1 && ApplyAuraGuardDamage(-1,TRUE,TRUE)==-1);
assert(ApplyAuraGuardDamage(0,TRUE,TRUE)==0);
assert(BattleSystem_ApplyTypeChart(0,&ctx,MOVE_STRUGGLE,0,0,1,100,&status)==100);
ctx.battleMons[0].ability=ABILITY_NONE;
assert(BattleSystem_ApplyTypeChart(0,&ctx,MOVE_STRUGGLE,0,0,1,100,&status)==50);
ctx.parentalBondActive=1;ctx.multiHitCounter=1;
assert(BattleSystem_ApplyTypeChart(0,&ctx,MOVE_STRUGGLE,0,0,1,100,&status)==12);
return 0;
}
'''
assert 'return &battleCtx->parentalBondActive;' in script
assert 'return &battleCtx->parentalBondRecoilPending;' in script
assert 'movePower = BoostSharpnessMovePower(movePower, move, attackerParams.ability);' in lib
assert 'BattleSystem_TryParentalBond' in function(controller,'static void BattleControllerPlayer_TryMove(BattleSystem *battleSys, BattleContext *battleCtx)')
assert 'battleCtx->parentalBondActive = FALSE;' in function(lib,'void BattleContext_Init(BattleContext *battleCtx)')
assert set(json.loads((ROOT/'res/battle/ability_move_lists.json').read_text())['sharpness'])=={'MOVE_'+n.upper()for n in sharp}
cat=json.loads((ROOT/'res/pokemon/mega_forms.json').read_text())
assert len(cat['forms'])==60 and len(cat['excluded'])==3
assert not any(x['species']==384 for x in cat['forms'])
for p in (ROOT/'res/trainers/data').glob('rival_route_201_*.json'):
    mon=json.loads(p.read_text())['party'][0]
    assert mon['species']=='SPECIES_ABSOL' and mon['item']=='ITEM_ABSOLITE' and mon['form']==0
with tempfile.TemporaryDirectory(prefix='parental-sharpness-contrary-aura-') as work:
    p=Path(work);(p/'test.c').write_text(code)
    subprocess.run(['gcc','-std=c99','-O2','-I',str(ROOT/'build'),'-I',str(ROOT/'include'),str(p/'test.c'),'-o',str(p/'test')],check=True)
    subprocess.run([str(p/'test')],check=True)
print('Passed: all 519 imported moves checked for Sharpness; live Contrary/Superpower/reflected Growl/limits/suppression/Mold Breaker; Parental Bond hit loop/quarter damage/exclusions/spread/fainting; Aura Guard contact/special/non-contact/fixed damage; rival Absol and Rayquaza exclusion.')
