#!/usr/bin/env python3
"""Run native modifiers, secondary dispatch, type damage and after-move items."""
import json
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
source = (ROOT / 'src/battle/battle_lib.c').read_text()
controller = (ROOT / 'src/battle/battle_controller_player.c').read_text()
def function(text, signature):
    return re.search(re.escape(signature) + r'\n\{.*?\n}', text, re.S)[0]

code = r'''
#include <assert.h>
#include <stdint.h>
#include <stddef.h>
#include <string.h>
typedef uint8_t u8;
typedef uint16_t u16;
typedef uint32_t u32;
typedef int BOOL;
#define TRUE 1
#define FALSE 0
#define GF_ASSERT assert
#include "constants/battle.h"
#include "constants/battle/side_effects.h"
#include "generated/abilities.h"
#include "generated/moves.h"
#include "generated/move_classes.h"
#include "generated/move_battle_effects.h"
#include "generated/battle_move_subscript_ptrs.h"
#include "generated/item_hold_effects.h"
#include "generated/pokemon_types.h"
typedef struct { int type, power, effect, effectChance, class, flags; } Move;
typedef struct { int ability, suppressed, curHP, maxHP, type1, type2;
    int itemEffect, itemPower; u32 statusVolatile, moveEffectsMask;
    struct { int magnetRiseTurns; } moveEffectsData; } Mon;
typedef struct { Move moveTable[MAX_MOVES]; Mon battleMons[4];
    u32 sideEffectIndirectFlags, sideEffectAbilityFlags, moveStatusFlags;
    u32 battleStatusMask, battleStatusMask2;
    int attacker, defender, moveCur, sideEffectMon, sideEffectType;
    int afterMoveHitCheckState, afterMoveHitCheckTemp, hpCalcTemp, msgBattlerTemp;
    int command, commandNext, loadedScript, parentalBondActive, multiHitCounter, parentalBondRecoilPending;
    u32 parentalBondDeferredSelfFlags;
    BOOL moveSelfEffectApplied;
    struct { int shellBellDamageDealt; } selfTurnFlags[4]; } BattleContext;
typedef int BattleSystem;
#define MOVE_DATA(move) battleCtx->moveTable[move]
#define CURRENT_MOVE_DATA MOVE_DATA(battleCtx->moveCur)
#define ATTACKING_MON battleCtx->battleMons[battleCtx->attacker]
#define ATTACKER_SELF_TURN_FLAGS battleCtx->selfTurnFlags[battleCtx->attacker]
#define MON_HAS_TYPE(b,t) (battleCtx->battleMons[b].type1==(t)||battleCtx->battleMons[b].type2==(t))
#define ITEM_POWER_CHECK_ALL 0
#define BATTLE_CONTROL_EXEC_SCRIPT 99
#define subscript_restore_a_little_hp 10
#define subscript_lose_hp_from_item 11
#define LOAD_SUBSEQ(s) (battleCtx->loadedScript=(s))
static int Battler_Ability(BattleContext *c, int b) { return c->battleMons[b].suppressed ? ABILITY_NONE : c->battleMons[b].ability; }
static int Battler_IgnorableAbility(BattleContext *c,int a,int d,int ability) { return Battler_Ability(c,a)!=ABILITY_MOLD_BREAKER && Battler_Ability(c,d)==ability; }
static int Battler_HeldItemEffect(BattleContext *c,int b) { return c->battleMons[b].itemEffect; }
static int Battler_HeldItemPower(BattleContext *c,int b,int mode) { return c->battleMons[b].itemPower; }
static int BattleSystem_Divide(int n,int d) { return n/d ? n/d : (n < 0 ? -1 : 1); }
static int BattleSystem_RandNext(BattleSystem *sys) { return 0; }
static int Battler_SubstituteWasHit(BattleContext *c,int b) { return 0; }
static int MapSideEffectToSubscript(BattleContext *c,int source,u32 flags) { c->sideEffectMon=c->defender; return flags & 0x7fffff; }
static int BattleMon_Get(BattleContext *c,int b,int param,void *unused) { return param==BATTLEMON_TYPE_1 ? c->battleMons[b].type1 : c->battleMons[b].type2; }
static int BasicTypeMulApplies(BattleContext *c,int a,int d,int entry) { return TRUE; }
static int MoveIsOnDamagingTurn(BattleContext *c,int move) { return TRUE; }
static int BattleSystem_GetMaxBattlers(BattleSystem *sys) { return 2; }
static int BattleControllerPlayer_AnyFainted(BattleContext *c,int a,int b,int d) { return FALSE; }
enum { STATE_PROCESSING, STATE_BREAK_OUT, STATE_DONE };
'''
for signature in ('static BOOL MoveHasSheerForceEffect(u16 effect, u8 chance, u8 moveClass)',
                  'BOOL BattleSystem_SheerForceApplies(BattleContext *battleCtx, int attacker, u16 move)',
                  'static u32 SheerForceSecondaryFlags(u32 flags, u16 effect)',
                  'static inline void SetupSideEffect(BattleContext *battleCtx, int *effect, int source)',
                  'BOOL BattleSystem_TriggerSecondaryEffect(BattleSystem *battleSys, BattleContext *battleCtx, int *effect)',
                  'static u16 BoostSpecialMovePower(u16 power, u16 move, u8 ability, u16 effect, u8 chance, u8 moveClass)',
                  'static int ApplyMultiscaleDamage(int damage, int hp, int maxHP, BOOL abilityApplies)',
                  'static int ApplyAuraGuardDamage(int damage, BOOL contact, BOOL abilityApplies)',
                  'static int ApplyParentalBondDamage(int damage, BOOL secondHit)',
                  'u8 BattleSystem_ApplyMoveTypeAbility(u16 move, u8 ability, u8 type)',
                  'u8 BattleSystem_GetMoveType(BattleContext *battleCtx, int attacker, u16 move, u8 inType)'):
    code += function(source, signature) + '\n'
code += function(source, 'static int ApplyTypeMultiplier(BattleContext *battleCtx, int attacker, int mul, int damage, BOOL update, u32 *moveStatus)')
code += re.search(r'static const u8 sTypeMatchupMultipliers\[\]\[3\] = \{.*?\n};', source, re.S)[0]
code += function(source, 'int BattleSystem_ApplyTypeChart(BattleSystem *battleSys, BattleContext *battleCtx, int move, int inType, int attacker, int defender, int damage, u32 *moveStatusMask)')
code += re.search(r'enum AfterMoveHitState \{.*?\n};', controller, re.S)[0]
code += function(controller, 'static BOOL BattleControllerPlayer_TriggerAfterMoveHitEffects(BattleSystem *battleSys, BattleContext *battleCtx)')
code += '\nint main(void) {\nBattleContext ctx={0}; BattleContext *battleCtx=&ctx;\n'
# Actual native move data; expected qualifying moves reviewed against the reference.
names=('water_pulse','dark_pulse','dragon_pulse','aura_sphere','dragon_breath','hydro_pump',
       'bite','crunch','fire_fang','ice_fang','thunder_fang','poison_fang','hyper_fang','poison_tail',
       'flamethrower','ice_beam','fake_out','charge_beam','ancient_power','flare_blitz','volt_tackle',
       'skull_bash','overheat','close_combat','double_edge','brick_break','drain_punch','secret_power',
       'seismic_toss','super_fang','roost','thunder_wave','struggle')
launcher=set(names[:4]); jaw={'bite','crunch','fire_fang','ice_fang','thunder_fang','poison_fang','hyper_fang'}
sheer={'water_pulse','dark_pulse','dragon_breath','bite','crunch','fire_fang','ice_fang','thunder_fang','poison_fang','hyper_fang','flamethrower','ice_beam','fake_out','charge_beam','ancient_power','flare_blitz','volt_tackle','secret_power','poison_tail'}
for name in names:
    d=json.loads((ROOT / 'res/moves' / name / 'data.json').read_text())
    move='MOVE_'+name.upper();effect=d['effect']['type'];chance=d['effect']['chance'];cls=d['class'];power=d['power']
    code+=f'ctx.moveTable[{move}]=(Move){{{d["type"]},{power},{effect},{chance},{cls}}};\n'
    for ability,eligible,factor in [('MEGA_LAUNCHER',launcher,6144),('STRONG_JAW',jaw,6144),('SHEER_FORCE',sheer,5325)]:
        expected=(power*factor+2047)//4096 if name in eligible else power
        code+=f'assert(BoostSpecialMovePower({power},{move},ABILITY_{ability},{effect},{chance},{cls})=={expected});\n'
    code+=f'assert(MoveHasSheerForceEffect({effect},{chance},{cls})=={int(name in sheer)});\n'
code+=r'''
ctx.attacker=0; ctx.defender=1; ctx.sideEffectMon=1;
// Parental Bond only rolls Secret Power's environmental effect on the child hit;
// normal secondary effects remain eligible on both hits.
ctx.battleMons[0].curHP=ctx.battleMons[1].curHP=100;
ctx.battleMons[0].ability=ABILITY_PARENTAL_BOND;ctx.parentalBondActive=1;
int parentalEffect=0;
for(int hit=2;hit>=1;hit--) {
 ctx.multiHitCounter=hit;ctx.moveSelfEffectApplied=FALSE;ctx.moveCur=MOVE_SECRET_POWER;
 ctx.sideEffectIndirectFlags=MOVE_SIDE_EFFECT_TO_DEFENDER|MOVE_SUBSCRIPT_PTR_BURN;
 assert(BattleSystem_TriggerSecondaryEffect(0,&ctx,&parentalEffect)==(hit==1));
 ctx.moveSelfEffectApplied=FALSE;ctx.moveCur=MOVE_FLAMETHROWER;
 ctx.sideEffectIndirectFlags=MOVE_SIDE_EFFECT_TO_DEFENDER|MOVE_SUBSCRIPT_PTR_BURN;
 assert(BattleSystem_TriggerSecondaryEffect(0,&ctx,&parentalEffect));
}
ctx.moveSelfEffectApplied=FALSE;ctx.moveCur=MOVE_SUPERPOWER;ctx.multiHitCounter=2;
ctx.sideEffectIndirectFlags=MOVE_SIDE_EFFECT_ON_HIT|MOVE_SIDE_EFFECT_TO_ATTACKER|MOVE_SUBSCRIPT_PTR_USER_ATK_AND_DEF_DOWN_1_STAGE;
assert(!BattleSystem_TriggerSecondaryEffect(0,&ctx,&parentalEffect));
assert(ctx.parentalBondDeferredSelfFlags && ctx.sideEffectIndirectFlags==0);
ctx.multiHitCounter=1;ctx.sideEffectIndirectFlags=ctx.parentalBondDeferredSelfFlags;
assert(BattleSystem_TriggerSecondaryEffect(0,&ctx,&parentalEffect));
assert(ctx.parentalBondDeferredSelfFlags==0);
ctx.parentalBondActive=0;ctx.multiHitCounter=0;

ctx.battleMons[0].curHP=80; ctx.battleMons[0].maxHP=100;
ctx.battleMons[1].curHP=ctx.battleMons[1].maxHP=100;
ctx.battleMons[0].ability=ABILITY_SHEER_FORCE;
ctx.moveSelfEffectApplied=FALSE;ctx.moveCur=MOVE_FLAMETHROWER;
assert(BattleSystem_SheerForceApplies(&ctx,0,ctx.moveCur));
ctx.battleMons[0].suppressed=1;
assert(!BattleSystem_SheerForceApplies(&ctx,0,ctx.moveCur));
ctx.battleMons[0].suppressed=0;
int effect=0;
ctx.sideEffectIndirectFlags=MOVE_SIDE_EFFECT_TO_DEFENDER|MOVE_SUBSCRIPT_PTR_BURN;
assert(!BattleSystem_TriggerSecondaryEffect(0,&ctx,&effect));
assert(ctx.sideEffectIndirectFlags==0);
ctx.moveSelfEffectApplied=FALSE;ctx.moveCur=MOVE_CHARGE_BEAM;
ctx.sideEffectIndirectFlags=MOVE_SIDE_EFFECT_TO_ATTACKER|MOVE_SUBSCRIPT_PTR_SP_ATTACK_UP_1_STAGE;
assert(!BattleSystem_TriggerSecondaryEffect(0,&ctx,&effect));
// Combined recoil/status scripts must keep recoil, with no status roll.
int recoilMoves[]={MOVE_FLARE_BLITZ,MOVE_VOLT_TACKLE};
for(int i=0;i<2;i++) {
 ctx.moveSelfEffectApplied=FALSE;ctx.moveCur=recoilMoves[i];
 ctx.sideEffectIndirectFlags=MOVE_SIDE_EFFECT_PROBABILISTIC|MOVE_SIDE_EFFECT_TO_DEFENDER|MOVE_SUBSCRIPT_PTR_RECOIL_1_3_CHANCE_TO_BURN;
 ctx.battleStatusMask=SYSCTL_APPLY_SECONDARY_EFFECT;
 assert(BattleSystem_TriggerSecondaryEffect(0,&ctx,&effect));
 assert(effect==MOVE_SUBSCRIPT_PTR_RECOIL_1_3);
 assert(!(ctx.battleStatusMask & SYSCTL_APPLY_SECONDARY_EFFECT));
}
// Primary charge effects retain native dispatch and chance.
ctx.moveSelfEffectApplied=FALSE;ctx.moveCur=MOVE_SKULL_BASH;
ctx.sideEffectIndirectFlags=MOVE_SIDE_EFFECT_TO_ATTACKER|MOVE_SUBSCRIPT_PTR_DEFENSE_UP_1_STAGE;
assert(BattleSystem_TriggerSecondaryEffect(0,&ctx,&effect));
assert(effect==MOVE_SUBSCRIPT_PTR_DEFENSE_UP_1_STAGE);
// Suppression restores Flamethrower's chance; ability reactions survive.
ctx.moveSelfEffectApplied=FALSE;ctx.moveCur=MOVE_FLAMETHROWER;
ctx.battleMons[0].suppressed=1;
ctx.sideEffectIndirectFlags=MOVE_SIDE_EFFECT_TO_DEFENDER|MOVE_SUBSCRIPT_PTR_BURN;
assert(BattleSystem_TriggerSecondaryEffect(0,&ctx,&effect));
ctx.battleMons[0].suppressed=0;
ctx.sideEffectAbilityFlags=MOVE_SUBSCRIPT_PTR_PARALYZE;
ctx.sideEffectIndirectFlags=0;
assert(BattleSystem_TriggerSecondaryEffect(0,&ctx,&effect));
assert(effect==MOVE_SUBSCRIPT_PTR_PARALYZE);
// Real after-move state machine: Life Orb and Shell Bell only skip boosted moves.
ctx.battleStatusMask=SYSCTL_MOVE_HIT;
ctx.selfTurnFlags[0].shellBellDamageDealt=-80;
int items[]={HOLD_EFFECT_HP_DRAIN_ON_ATK,HOLD_EFFECT_HP_RESTORE_ON_DMG};
for(int i=0;i<2;i++) {
 ctx.battleMons[0].itemEffect=items[i]; ctx.battleMons[0].itemPower=8;
 ctx.afterMoveHitCheckState=0; ctx.moveSelfEffectApplied=FALSE;ctx.moveCur=MOVE_FLAMETHROWER;
 assert(!BattleControllerPlayer_TriggerAfterMoveHitEffects(0,&ctx));
 ctx.moveSelfEffectApplied=FALSE;ctx.moveCur=MOVE_HYDRO_PUMP;
 assert(BattleControllerPlayer_TriggerAfterMoveHitEffects(0,&ctx));
 ctx.afterMoveHitCheckState=0; ctx.battleMons[0].suppressed=1; ctx.moveSelfEffectApplied=FALSE;ctx.moveCur=MOVE_FLAMETHROWER;
 assert(BattleControllerPlayer_TriggerAfterMoveHitEffects(0,&ctx));
 ctx.battleMons[0].suppressed=0;
}
// Multiscale is a final damage modifier after STAB/type effectiveness.
ctx.battleStatusMask=0; ctx.battleStatusMask2=0;
ctx.battleMons[0].itemEffect=0; ctx.battleMons[0].ability=ABILITY_NONE;
ctx.battleMons[0].type1=ctx.battleMons[0].type2=TYPE_WATER;
ctx.battleMons[1].type1=TYPE_DRAGON; ctx.battleMons[1].type2=TYPE_FLYING;
ctx.battleMons[1].ability=ABILITY_MULTISCALE;
u32 status=0;
assert(BattleSystem_ApplyTypeChart(0,&ctx,MOVE_ICE_BEAM,0,0,1,100,&status)==200);
assert(BattleSystem_ApplyTypeChart(0,&ctx,MOVE_ICE_BEAM,0,0,1,-100,&status)==-200);
ctx.battleMons[1].curHP=99;
assert(BattleSystem_ApplyTypeChart(0,&ctx,MOVE_ICE_BEAM,0,0,1,100,&status)==400);
ctx.battleMons[1].curHP=100;ctx.battleMons[0].ability=ABILITY_MOLD_BREAKER;
assert(BattleSystem_ApplyTypeChart(0,&ctx,MOVE_ICE_BEAM,0,0,1,100,&status)==400);
ctx.battleMons[0].ability=ABILITY_NONE;ctx.battleMons[1].suppressed=1;
assert(BattleSystem_ApplyTypeChart(0,&ctx,MOVE_ICE_BEAM,0,0,1,100,&status)==400);
ctx.battleMons[1].suppressed=0;ctx.battleStatusMask=SYSCTL_IGNORE_TYPE_CHECKS;
assert(BattleSystem_ApplyTypeChart(0,&ctx,MOVE_SEISMIC_TOSS,0,0,1,50,&status)==50);
ctx.battleStatusMask=0;
assert(BattleSystem_ApplyTypeChart(0,&ctx,MOVE_STRUGGLE,0,0,1,100,&status)==50);
assert(ApplyMultiscaleDamage(1,100,100,TRUE)==1);
assert(ApplyMultiscaleDamage(-1,100,100,TRUE)==-1);
assert(ApplyMultiscaleDamage(0,100,100,TRUE)==0);
assert(ApplyMultiscaleDamage(101,100,100,TRUE)==50);
assert(ApplyMultiscaleDamage(-101,100,100,TRUE)==-50);
return 0;
}
'''
# Ensure modifiers feed live damage/AI and the pivot path, not just helper tests.
assert 'movePower = BoostSpecialMovePower(movePower, move, attackerParams.ability, MOVE_DATA(move).effect, MOVE_DATA(move).effectChance, moveClass);' in source
pivot=function(source,'BOOL BattleSystem_TriggerHeldItemOnPivotMove(BattleSystem *battleSys, BattleContext *battleCtx, int *subscript)')
assert pivot.count('!BattleSystem_SheerForceApplies')==2
assert 'if (BattleSystem_SheerForceApplies' in source[source.index('    case ABILITY_COLOR_CHANGE:'):source.index('    case ABILITY_ROUGH_SKIN:')]
with tempfile.TemporaryDirectory(prefix='four-mega-abilities-') as work:
    p=Path(work);(p/'test.c').write_text(code)
    subprocess.run(['gcc','-std=c99','-O2','-I',str(ROOT/'build'),'-I',str(ROOT/'include'),str(p/'test.c'),'-o',str(p/'test')],check=True)
    subprocess.run([str(p/'test')],check=True)
print('Passed: pulse/bite boosts, Sheer Force eligibility and secondary removal, recoil preservation, suppression, Life Orb/Shell Bell dispatch, Multiscale/STAB/type chart, multi-hit HP changes, Mold Breaker and fixed damage.')
