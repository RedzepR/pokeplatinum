#!/usr/bin/env python3
"""Execute native withdrawal healing and switch dispatch with mocked DS I/O."""
import json
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
lib = (ROOT / 'src/battle/battle_lib.c').read_text()
script = (ROOT / 'src/battle/battle_script.c').read_text()

def function(text, signature):
    return re.search(re.escape(signature) + r'\n\{.*?\n}', text, re.S)[0]

code = r'''
#include <assert.h>
#include <stdint.h>
#include <string.h>
typedef uint8_t u8;
typedef int BOOL;
#define FALSE 0
#define MAX_PARTY_SIZE 6
#define MON_DATA_HP 1
#define BATTLER_STATUS_SWITCHING 1
#define BATTLER_ENEMY_1 1
#define FlagIndex(i) (1u << (i))
#define FLAG_NEGATE(x) (~(x))
#include "constants/battle.h"
#include "generated/abilities.h"
enum { BTLSCR_ATTACKER, BTLSCR_SWITCHED_MON, BTLSCR_FORCED_OUT };
typedef struct { int hp, ability, form; } Pokemon;
typedef struct { int curHP,maxHP,ability,moveEffectsMask; } BattleMon;
typedef struct {
 BattleMon battleMons[4]; int selectedPartySlot[4],switchedPartySlot[4];
 int battlerStatusFlags[4],battlersSwitchingMask,attacker,switchedMon,defender,hpTemp,fieldConditionsMask;
} BattleContext;
typedef struct { Pokemon party[4][6]; int input,emitted,emittedSlot,emittedHP,initialized; } BattleSystem;
static Pokemon *BattleSystem_GetPartyPokemon(BattleSystem *sys,int battler,int slot) { return &sys->party[battler][slot]; }
static void Pokemon_SetValue(Pokemon *mon,int field,const void *value) { assert(field==MON_DATA_HP);mon->hp=*(const int*)value; }
static void BattleController_EmitUpdatePartyMon(BattleSystem *sys,BattleContext *ctx,int battler) {
 sys->emitted++;sys->emittedSlot=ctx->selectedPartySlot[battler];sys->emittedHP=ctx->battleMons[battler].curHP;
 assert(sys->party[battler][sys->emittedSlot].hp==sys->emittedHP);
}
static void BattleScript_Iter(BattleContext *ctx,int n) {}
static int BattleScript_Read(BattleContext *ctx) { extern BattleSystem sys;return sys.input; }
static void BattleSystem_InitBattleMon(BattleSystem *sys,BattleContext *ctx,int battler,int slot) {
 assert(ctx->switchedPartySlot[battler]==MAX_PARTY_SIZE);
 ctx->battleMons[battler].curHP=sys->party[battler][slot].hp;sys->initialized++;
}
static void BattleSystem_SwitchSlots(BattleSystem *sys,BattleContext *ctx,int battler,int slot) {}
static void BattleSystem_UpdateAfterSwitch(BattleSystem *sys,BattleContext *ctx,int battler) {}
BattleSystem sys;
'''
for signature in ('u8 Battler_Ability(BattleContext *battleCtx, int battler)',
                  'int BattleSystem_Divide(int dividend, int divisor)',
                  'void BattleSystem_ApplyRegeneratorOnSwitch(BattleSystem *battleSys, BattleContext *battleCtx, int battler)'):
    code += function(lib, signature)
code += function(script, 'static BOOL BtlCmd_SwitchAndUpdateMon(BattleSystem *battleSys, BattleContext *battleCtx)')
code += r'''
static BattleContext ctx;
static void setup(int battler,int hp,int maxHP) {
 memset(&sys,0,sizeof(sys));memset(&ctx,0,sizeof(ctx));
 ctx.attacker=ctx.switchedMon=ctx.defender=battler;
 ctx.selectedPartySlot[battler]=2;ctx.switchedPartySlot[battler]=4;
 ctx.battleMons[battler]=(BattleMon){hp,maxHP,ABILITY_REGENERATOR,0};
 sys.party[battler][2]=(Pokemon){hp,ABILITY_CHLOROPHYLL,0};
 sys.party[battler][4]=(Pokemon){80,ABILITY_INTIMIDATE,0};
}
int main(void) {
 // All script selectors, both sides and doubles, synchronize the outgoing slot
 // before replacement. The saved base ability/form never become the Mega's.
 for(int selector=0;selector<3;selector++)for(int b=0;b<4;b++) {
  setup(b,30,101);sys.input=selector;
  assert(!BtlCmd_SwitchAndUpdateMon(&sys,&ctx));
  assert(sys.emitted==1 && sys.emittedSlot==2 && sys.emittedHP==63);
  assert(sys.party[b][2].hp==63 && sys.party[b][2].ability==ABILITY_CHLOROPHYLL && sys.party[b][2].form==0);
  assert(ctx.selectedPartySlot[b]==4 && ctx.battleMons[b].curHP==80 && sys.initialized==1);
 }
 setup(0,95,101);BattleSystem_ApplyRegeneratorOnSwitch(&sys,&ctx,0);assert(sys.party[0][2].hp==101);
 setup(0,1,2);BattleSystem_ApplyRegeneratorOnSwitch(&sys,&ctx,0);assert(sys.party[0][2].hp==2);
 setup(0,101,101);BattleSystem_ApplyRegeneratorOnSwitch(&sys,&ctx,0);assert(!sys.emitted);
 // Pursuit has already resolved at this hook; damage is included and a KO stays a KO.
 setup(0,50,101);ctx.battleMons[0].curHP=10;BattleSystem_ApplyRegeneratorOnSwitch(&sys,&ctx,0);assert(sys.party[0][2].hp==43);
 setup(0,0,101);BtlCmd_SwitchAndUpdateMon(&sys,&ctx);assert(sys.party[0][2].hp==0 && !sys.emitted);
 setup(0,10,101);ctx.battleMons[0].moveEffectsMask=MOVE_EFFECT_ABILITY_SUPPRESSED;
 BattleSystem_ApplyRegeneratorOnSwitch(&sys,&ctx,0);assert(sys.party[0][2].hp==10 && !sys.emitted);
 setup(0,10,101);ctx.battleMons[0].ability=ABILITY_NONE;
 BattleSystem_ApplyRegeneratorOnSwitch(&sys,&ctx,0);assert(!sys.emitted);
 setup(0,10,101);ctx.battleMons[0].ability=ABILITY_CHLOROPHYLL;
 BattleSystem_ApplyRegeneratorOnSwitch(&sys,&ctx,0);assert(!sys.emitted);
 setup(0,10,101);ctx.selectedPartySlot[0]=6;BattleSystem_ApplyRegeneratorOnSwitch(&sys,&ctx,0);assert(!sys.emitted);
 setup(0,10,101);ctx.switchedPartySlot[0]=2;BattleSystem_ApplyRegeneratorOnSwitch(&sys,&ctx,0);assert(!sys.emitted);
 // Subsequent withdrawals can heal again; there is no once-per-battle flag.
 setup(0,10,101);BattleSystem_ApplyRegeneratorOnSwitch(&sys,&ctx,0);
 BattleSystem_ApplyRegeneratorOnSwitch(&sys,&ctx,0);assert(sys.party[0][2].hp==76 && sys.emitted==2);
 return 0;
}
'''
# Real replacement routes share the tested opcode. Escape/win/capture status
# cleanup must not run Regenerator. Manual switch resolves Pursuit first.
scripts = ROOT / 'res/battle/scripts/subscripts'
for name in ('switch_pokemon', 'force_target_to_switch_or_flee', 'show_party_list', 'replace_fainted'):
    assert 'SwitchAndUpdateMon' in (scripts / f'subscript_{name}.s').read_text()
for name in ('baton_pass', 'attack_then_switch_out'):
    assert 'BATTLE_SUBSCRIPT_SHOW_PARTY_LIST' in (scripts / f'subscript_{name}.s').read_text()
assert (scripts/'subscript_switch_pokemon.s').read_text().index('BATTLE_SUBSCRIPT_PURSUIT') < (scripts/'subscript_switch_pokemon.s').read_text().index('SwitchAndUpdateMon')
assert script.count('BattleSystem_ApplyRegeneratorOnSwitch(')==1
catalog=json.loads((ROOT/'res/pokemon/mega_forms.json').read_text())
row=next(r for r in catalog['forms'] if r['species']==71)
assert row['ability_key']=='ABILITY_REGENERATOR' and row['source_ability']=='Innards Out'
assert row['stone']=='Victreebelite' and row['stats']['hp']==80
assert not any(r['species']==384 for r in catalog['forms'])
with tempfile.TemporaryDirectory(prefix='regenerator-') as work:
    p=Path(work);(p/'test.c').write_text(code)
    subprocess.run(['gcc','-std=c99','-O2','-I',str(ROOT/'build'),'-I',str(ROOT/'include'),str(p/'test.c'),'-o',str(p/'test')],check=True)
    subprocess.run([str(p/'test')],check=True)
print('Passed: Regenerator withdrawal dispatch, both sides/doubles, rounding, cap, suppression, Pursuit damage/KO, repeated switches, party HP/base ability preservation; Mega Victreebel catalog and Rayquaza exclusion.')
