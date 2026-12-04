#!/usr/bin/env python3
"""Run native Sturdy, OHKO, HP-survival dispatch and delayed/Pursuit handlers."""
from pathlib import Path
import re
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[2]
lib=(ROOT/'src/battle/battle_lib.c').read_text()
controller=(ROOT/'src/battle/battle_controller_player.c').read_text()
script=(ROOT/'src/battle/battle_script.c').read_text()
def function(s,signature):
    return re.search(re.escape(signature)+r'\n\{.*?\n}',s,re.S)[0]

code=r'''
#include <assert.h>
#include <stdint.h>
#include <string.h>
typedef uint8_t u8;
typedef uint16_t u16;
typedef uint32_t u32;
typedef int BOOL;
#define TRUE 1
#define FALSE 0
#define GF_ASSERT assert
#include "constants/battle.h"
#include "constants/battle/battle_script.h"
#include "generated/battle_script_battlers.h"
#define ITEM_POWER_CHECK_ALL 0
#define BTLSCR_MSG_TEMP 0xFF
#include "generated/abilities.h"
#include "generated/item_hold_effects.h"
#include "generated/move_battle_effects.h"
#include "generated/moves.h"
#include "generated/pokemon_types.h"
#include "battle/common.h"
typedef struct { int curHP,maxHP,ability,level,itemEffect,itemPower,type1,type2;u32 statusVolatile,moveEffectsMask;
 struct { int substituteHP,lockOnTarget; } moveEffectsData;
} BattleMon;
typedef struct { BattleMon battleMons[4];
 struct { int enduring; } turnFlags[4];
 struct { int focusItemActivated,moldBreakerActivated,shellBellDamageDealt,statusFlags; } selfTurnFlags[4];
 struct { int effect,accuracy; } moveTable[1];
 u32 moveStatusFlags,battleStatusMask,fieldConditionsMask;
 int attacker,defender,msgAttacker,msgBattlerTemp,moveCur,damage,hpCalcTemp,hitDamage,lastHitByBattler[4];
 int command,commandNext,loadedScript,faintedMon,multiHitNumHits,multiHitCounter,scriptInput;
} BattleContext;
#undef MON_HAS_TYPE
#define MON_HAS_TYPE(mon,type) (battleCtx->battleMons[mon].type1==(type) || battleCtx->battleMons[mon].type2==(type))
typedef struct { int unused; } BattleSystem;
#define subscript_hit_substitute 1
#define subscript_move_followup_message 2
#undef LOAD_SUBSEQ
#define LOAD_SUBSEQ(x) (battleCtx->loadedScript=(x))
#define RECORD_ATTACKED_ALLY 0
#undef CURRENT_MOVE_DATA
#define CURRENT_MOVE_DATA (battleCtx->moveTable[battleCtx->moveCur])
static int BattleSystem_GetBattlerSide(BattleSystem *s,int b) { return b&1; }
static void BattleController_EmitIncrementRecord(BattleSystem *s,int b,int a,int r) {}
static int BattleSystem_RandNext(BattleSystem *s) { return 0; }
static int Battler_HeldItemEffect(BattleContext *c,int b) { return c->battleMons[b].itemEffect; }
static int Battler_HeldItemPower(BattleContext *c,int b,int m) { return c->battleMons[b].itemPower; }
static void BattleScript_Iter(BattleContext *c,int n) {}
static int BattleScript_Read(BattleContext *c) { return c->scriptInput; }
static int BattleScript_Battler(BattleSystem *s,BattleContext *c,int b) {
 return b==BTLSCR_ATTACKER?c->attacker:b==BTLSCR_DEFENDER?c->defender:c->msgBattlerTemp;
}
'''
code+=re.search(r'enum BattleControlSequence \{.*?\};', (ROOT/'include/battle/battle_controller_player.h').read_text(), re.S)[0]
for sig in ('u8 Battler_Ability(BattleContext *battleCtx, int battler)',
            'BOOL Battler_IgnorableAbility(BattleContext *battleCtx, int attacker, int defender, int ability)',
            'BOOL BattleSystem_TrySturdy(BattleContext *battleCtx, int attacker, int defender, int *damage)'):
    code+=function(lib,sig)
# Execute the real normal-hit controller up to HP survival. Remaining native
# accounting/UI is unrelated to Sturdy and is exercised by the ROM build.
update=function(controller,'static void BattleControllerPlayer_UpdateHP(BattleSystem *battleSys, BattleContext *battleCtx)')
code+=update[:update.index('        battleCtx->storedDamage')]+ '    }\n}\n'
code+=function(controller,'static BOOL BattleControllerPlayer_FollowupMessage(BattleSystem *battleSys, BattleContext *battleCtx)')
code+=function(script,'static BOOL BtlCmd_CheckHoldOnWith1HP(BattleSystem *battleSys, BattleContext *battleCtx)')
code+=function(script,'static BOOL BtlCmd_TryOHKOMove(BattleSystem *battleSys, BattleContext *battleCtx)')
code+=r'''
static BattleContext c;
static BattleSystem s;
static void setup(int hp,int maxHP) {
 memset(&c,0,sizeof(c));c.attacker=0;c.defender=1;c.msgAttacker=2;c.msgBattlerTemp=1;
 c.battleMons[1]=(BattleMon){.curHP=hp,.maxHP=maxHP,.ability=ABILITY_STURDY,.level=50};
 c.battleMons[0].level=c.battleMons[2].level=50;c.damage=c.hpCalcTemp=-200;
 c.faintedMon=BATTLER_NONE;c.moveTable[0].accuracy=30;
}
int main(void) {
 for(int b=0;b<4;b++) {
  setup(100,100);c.defender=b;c.attacker=b^1;
  c.battleMons[b]=c.battleMons[1];
  assert(BattleSystem_TrySturdy(&c,c.attacker,b,&c.damage));assert(c.damage==-99);
  assert(c.moveStatusFlags==MOVE_STATUS_ENDURED_STURDY);
 }
 setup(100,100);c.damage=-100;BattleControllerPlayer_UpdateHP(&s,&c);assert(c.damage==-99);
 setup(100,100);c.damage=-99;BattleControllerPlayer_UpdateHP(&s,&c);assert(c.damage==-99 && !c.moveStatusFlags);
 setup(99,100);BattleControllerPlayer_UpdateHP(&s,&c);assert(c.damage==-200 && !c.moveStatusFlags);
 setup(0,100);assert(!BattleSystem_TrySturdy(&c,0,1,&c.damage));
 setup(1,1);assert(BattleSystem_TrySturdy(&c,0,1,&c.damage) && c.damage==0);
 setup(100,100);c.damage=10;assert(!BattleSystem_TrySturdy(&c,0,1,&c.damage));
 setup(100,100);c.battleMons[1].ability=ABILITY_NONE;BattleControllerPlayer_UpdateHP(&s,&c);assert(c.damage==-200);
 setup(100,100);c.battleMons[1].moveEffectsMask=MOVE_EFFECT_ABILITY_SUPPRESSED;
 BattleControllerPlayer_UpdateHP(&s,&c);assert(c.damage==-200);
 setup(100,100);c.battleMons[0].ability=ABILITY_MOLD_BREAKER;
 BattleControllerPlayer_UpdateHP(&s,&c);assert(c.damage==-200 && c.selfTurnFlags[0].moldBreakerActivated);
 // Substitute never activates Sturdy; False Swipe and Endure keep precedence.
 setup(100,100);c.battleMons[1].statusVolatile=VOLATILE_CONDITION_SUBSTITUTE;c.battleMons[1].moveEffectsData.substituteHP=25;
 BattleControllerPlayer_UpdateHP(&s,&c);assert(!c.moveStatusFlags && c.hitDamage==-25);
 setup(100,100);c.moveTable[0].effect=BATTLE_EFFECT_LEAVE_WITH_1_HP;
 BattleControllerPlayer_UpdateHP(&s,&c);assert(c.damage==-99 && !c.moveStatusFlags);
 setup(100,100);c.turnFlags[1].enduring=1;
 BattleControllerPlayer_UpdateHP(&s,&c);assert(c.damage==-99 && c.moveStatusFlags==MOVE_STATUS_ENDURED);
 // Sturdy saves Focus Sash and never sets an item flag for the next hit.
 setup(100,100);c.battleMons[1].itemEffect=HOLD_EFFECT_ENDURE;
 BattleControllerPlayer_UpdateHP(&s,&c);assert(c.moveStatusFlags==MOVE_STATUS_ENDURED_STURDY && !c.selfTurnFlags[1].focusItemActivated);
 c.battleMons[1].curHP+=c.damage;c.damage=-10;c.moveStatusFlags=0;
 BattleControllerPlayer_UpdateHP(&s,&c);assert(c.damage==-10 && !c.moveStatusFlags); // second hit KOs
 c.battleMons[1].curHP=100;c.damage=-200;
 BattleControllerPlayer_UpdateHP(&s,&c);assert(c.damage==-99 && c.moveStatusFlags==MOVE_STATUS_ENDURED_STURDY); // healing re-arms it
 setup(100,100);c.battleMons[1].ability=ABILITY_NONE;c.battleMons[1].itemEffect=HOLD_EFFECT_ENDURE;
 BattleControllerPlayer_UpdateHP(&s,&c);assert(c.damage==-99 && c.moveStatusFlags==MOVE_STATUS_ENDURED_ITEM);
 // Pursuit uses the normal attacker; delayed attacks use MSG_ATTACKER.
 setup(100,100);c.scriptInput=BTLSCR_DEFENDER;BtlCmd_CheckHoldOnWith1HP(&s,&c);assert(c.hpCalcTemp==-99);
 setup(100,100);c.scriptInput=BTLSCR_MSG_TEMP;c.battleMons[0].ability=ABILITY_MOLD_BREAKER;
 BtlCmd_CheckHoldOnWith1HP(&s,&c);assert(c.hpCalcTemp==-99); // unrelated current attacker is ignored
 setup(100,100);c.scriptInput=BTLSCR_MSG_TEMP;c.battleMons[2].ability=ABILITY_MOLD_BREAKER;
 BtlCmd_CheckHoldOnWith1HP(&s,&c);assert(c.hpCalcTemp==-200);
 setup(100,100);c.scriptInput=BTLSCR_ATTACKER;c.battleMons[0]=c.battleMons[1];
 BtlCmd_CheckHoldOnWith1HP(&s,&c);assert(c.hpCalcTemp==-200 && !c.moveStatusFlags); // confusion
 // Existing OHKO protection works below full HP, and remains breakable.
 setup(10,100);BtlCmd_TryOHKOMove(&s,&c);assert(c.moveStatusFlags==MOVE_STATUS_STURDY);
 setup(10,100);c.battleMons[0].ability=ABILITY_MOLD_BREAKER;BtlCmd_TryOHKOMove(&s,&c);
 assert(c.moveStatusFlags & MOVE_STATUS_ONE_HIT_KO);
 setup(10,100);c.battleMons[1].moveEffectsMask=MOVE_EFFECT_ABILITY_SUPPRESSED;BtlCmd_TryOHKOMove(&s,&c);
 assert(c.moveStatusFlags & MOVE_STATUS_ONE_HIT_KO);
 // Announce Sturdy on the first hit, even when a multi-hit move is ongoing.
 setup(100,100);c.moveStatusFlags=MOVE_STATUS_ENDURED_STURDY;c.multiHitNumHits=2;c.multiHitCounter=2;
 assert(BattleControllerPlayer_FollowupMessage(&s,&c) && c.loadedScript==subscript_move_followup_message);
 return 0;
}
'''
assert not (1 << 21) & ((1 << 19) | (1 << 31))
for name in ('move_followup_message','future_sight_damage'):
    text=(ROOT/'res/battle/scripts/subscripts'/f'subscript_{name}.s').read_text()
    assert 'BattleStrings_Text_PokemonHungOnWithAbility_Ally, TAG_NICKNAME_ABILITY' in text
    assert 'UpdateVar OPCODE_FLAG_OFF, BTLVAR_MOVE_STATUS_FLAGS, MOVE_STATUS_ENDURED_STURDY' in text
assert 'CheckHoldOnWith1HP BTLSCR_DEFENDER' in (ROOT/'res/battle/scripts/subscripts/subscript_pursuit.s').read_text()
assert lib.count('BattleSystem_TrySturdy(')==1 and controller.count('BattleSystem_TrySturdy(')==1 and script.count('BattleSystem_TrySturdy(')==1
with tempfile.TemporaryDirectory(prefix='sturdy-') as work:
    p=Path(work);(p/'test.c').write_text(code)
    subprocess.run(['gcc','-std=c99','-O2','-I',str(ROOT/'build'),'-I',str(ROOT/'include'),str(p/'test.c'),'-o',str(p/'test')],check=True)
    subprocess.run([str(p/'test')],check=True)
print('Passed: Sturdy normal/fixed move damage, all battlers, full/partial/zero HP, suppression/Mold Breaker, Substitute, False Swipe/Endure/Focus Sash precedence, multi-hit KO and re-arming, Pursuit/delayed attacks, confusion exclusion, OHKO immunity and first-hit announcement.')
