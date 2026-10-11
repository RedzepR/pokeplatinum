#!/usr/bin/env python3
"""Compile real Mega rules and controller dispatch with mock engine services.

Run after `make rom`: python3 tools/tests/test_mega_rules.py
Stats/graphics/save integration is tested separately in the emulator.
"""
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
source = (ROOT / 'src/battle/mega_evolution.c').read_text()
source = source.replace('#include "battle/mega_forms.inc"', (ROOT / 'include/battle/mega_forms.inc').read_text())
source = re.sub(r'^#include.*\n', '', source, flags=re.M)
controller_header = (ROOT / 'include/battle/battle_controller_player.h').read_text()
commands = re.search(r'enum BattleControlSequence \{.*?\};', controller_header, re.S)[0]
controller_source = (ROOT / 'src/battle/battle_controller_player.c').read_text()
# Execute the real controller's Mega/ability dispatch, stopping before the
# unrelated native move-order calculation (which needs the full game engine).
controller_start = controller_source.index('static void BattleControllerPlayer_CalcTurnOrder(BattleSystem *battleSys, BattleContext *battleCtx)\n{')
controller_end = controller_source.index('    int maxBattlers = ', controller_start)
controller_dispatch = controller_source[controller_start:controller_end] + '    moveOrderReached++;\n}\n'
prefix = r'''
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
typedef uint8_t u8;
typedef uint16_t u16;
typedef uint32_t u32;
typedef int BOOL;
#define NELEMS(a) (sizeof(a) / sizeof((a)[0]))
#define TRUE 1
#define FALSE 0
#include "constants/battle.h"
#include "constants/heap.h"
#include "constants/species.h"
#include "generated/items.h"
#include "generated/abilities.h"
#include "generated/pokemon_types.h"
#include "battle/common.h"
#define ALIGN_4
#include "struct_defs/species.h"
'''
# Only the engine interfaces used by the real module are mocked.
mocks = r'''
enum { MON_DATA_FORM, MON_DATA_ATK, MON_DATA_DEF, MON_DATA_SPEED,
    MON_DATA_SP_ATK, MON_DATA_SP_DEF };
typedef struct { int form; int stats[6]; } Pokemon;
typedef struct { Pokemon mons[6]; } Party;
typedef struct { int ring; } Bag;
typedef struct { int species, formNum, heldItem, curHP; u32 statusVolatile;
    int attack, defense, speed, spAttack, spDefense, ability, weight, type1, type2;
    int weatherAbilityAnnounced, intimidateAnnounced, traceAnnounced,
        downloadAnnounced, anticipationAnnounced, forewarnAnnounced,
        friskAnnounced, moldBreakerAnnounced, pressureAnnounced,
        slowStartAnnounced, slowStartFinished;
    struct { int slowStartTurnNumber, truant; } moveEffectsData;
} BattleMon;
typedef struct { BattleMon battleMons[4]; u8 megaPartyMask[4], megaPartyForm[4][6];
    u8 megaRequestedMask, selectedPartySlot[4]; int battlerActions[4][4];
    int msgBattlerTemp, megaAbilityCheckPending, totalTurns, command, commandNext, loadedScript; } BattleContext;
typedef struct { u32 type, status; Party *party[4]; Bag bag; } BattleSystem;
static int effectCalls, sortCalls, queuedEffects, moveOrderReached;
#define subscript_mega_evolution 999
#undef LOAD_SUBSEQ
#define LOAD_SUBSEQ(script) (battleCtx->loadedScript = (script))
static void BattleSystem_SortMonSpeedOrder(BattleSystem *b, BattleContext *c) { sortCalls++; }
static int BattleSystem_TriggerEffectOnSwitch(BattleSystem *b, BattleContext *c) {
    effectCalls++;
    return queuedEffects > 0 ? queuedEffects-- : 0;
}
static Party *BattleSystem_GetParty(BattleSystem *b, int i) { return b->party[i]; }
static int BattleSystem_GetMaxBattlers(BattleSystem *b) { return 4; }
static u32 BattleSystem_GetBattleType(BattleSystem *b) { return b->type; }
static u32 BattleSystem_GetBattleStatusMask(BattleSystem *b) { return b->status; }
static int BattleSystem_GetBattlerSide(BattleSystem *b, int i) { return i & 1; }
static Bag *BattleSystem_GetBag(BattleSystem *b) { return &b->bag; }
static BOOL Bag_CanRemoveItem(Bag *b, int item, int count, int heap) { return b->ring; }
static Pokemon *BattleSystem_GetPartyPokemon(BattleSystem *b, int i, int slot) { return &b->party[i]->mons[slot]; }
static Pokemon *Pokemon_New(int heap) { return calloc(1, sizeof(Pokemon)); }
static void Pokemon_Copy(Pokemon *src, Pokemon *dst) { *dst = *src; }
static void Pokemon_SetValue(Pokemon *p, int field, u8 *value) { p->form = *value; }
static int lastCalculatedForm;
static void Pokemon_CalcStats(Pokemon *p) { lastCalculatedForm = p->form; for (int i = 1; i < 6; i++) p->stats[i] = 100 + i; }
static int Pokemon_GetValue(Pokemon *p, int field, void *out) { return p->stats[field]; }
static void Heap_Free(void *p) { free(p); }
'''
tests = r'''
int main(void) {
    Party player = {0}, enemy = {0};
    BattleSystem b = { .type = BATTLE_TYPE_TRAINER, .party = { &player, &enemy, &player, &enemy }, .bag = {1} };
    BattleContext c = {0};
    for (int i = 0; i < 4; i++) {
        c.battleMons[i] = (BattleMon){ .species = SPECIES_LUCARIO, .heldItem = ITEM_LUCARIONITE, .curHP = 23 };
        c.battlerActions[i][BATTLE_ACTION_PICK_COMMAND] = BATTLE_CONTROL_FIGHT;
    }
    assert(MegaEvolution_CanUse(&b, &c, 0));
    assert(MegaEvolution_ToggleRequest(&b, &c, 0));
    assert(c.megaRequestedMask == 1);
    assert(MegaEvolution_ToggleRequest(&b, &c, 0));
    assert(c.megaRequestedMask == 0);
    assert(MegaEvolution_ToggleRequest(&b, &c, 0));
    assert(MegaEvolution_ToggleRequest(&b, &c, 2));
    assert(c.megaRequestedMask == 4); // reassign shared trainer's pending Mega
    assert(MegaEvolution_ToggleRequest(&b, &c, 2));
    assert(c.megaRequestedMask == 0);
    assert(!MegaEvolution_ToggleRequest(&b, &c, 1)); // NPCs use automatic policy

    c.battleMons[0].heldItem = ITEM_EVERSTONE;
    assert(!MegaEvolution_CanUse(&b, &c, 0));
    assert(!MegaEvolution_ToggleRequest(&b, &c, 0));
    c.battleMons[0].heldItem = ITEM_LUCARIONITE;
    b.bag.ring = 0;
    assert(MegaEvolution_CanUse(&b, &c, 0)); // ring is unnecessary
    assert(MegaEvolution_CanUse(&b, &c, 1));
    b.type = 0;
    assert(!MegaEvolution_CanUse(&b, &c, 1));
    b.type = BATTLE_TYPE_TRAINER | BATTLE_TYPE_LINK;
    assert(!MegaEvolution_CanUse(&b, &c, 1));
    b.type = BATTLE_TYPE_TRAINER;
    b.status = BATTLE_STATUS_RECORDING;
    assert(!MegaEvolution_CanUse(&b, &c, 0));
    b.status = 0;
    c.battleMons[1].statusVolatile = VOLATILE_CONDITION_TRANSFORM;
    assert(!MegaEvolution_CanUse(&b, &c, 1));
    c.battleMons[1].statusVolatile = 0;
    c.battleMons[1].curHP = 0;
    assert(!MegaEvolution_CanUse(&b, &c, 1));
    c.battleMons[1].curHP = 23;
    // A trainer switches first, then Mega Evolves on its next Fight action.
    c.battlerActions[1][BATTLE_ACTION_PICK_COMMAND] = BATTLE_CONTROL_PARTY;
    assert(!MegaEvolution_Try(&b, &c, 1));
    assert(c.megaPartyMask[1] == 0);
    c.battlerActions[1][BATTLE_ACTION_PICK_COMMAND] = BATTLE_CONTROL_FIGHT;
    assert(MegaEvolution_TriggerAbility(&b, &c) == 0);
    assert(effectCalls == 0); // no checks without a transformation
    c.battleMons[1].intimidateAnnounced = TRUE;
    c.battleMons[1].weatherAbilityAnnounced = TRUE;
    assert(MegaEvolution_Try(&b, &c, 1));
    assert(!c.battleMons[1].intimidateAnnounced);
    assert(!c.battleMons[1].weatherAbilityAnnounced);
    assert(c.megaAbilityCheckPending);
    queuedEffects = 2;
    assert(MegaEvolution_TriggerAbility(&b, &c) == 2);
    assert(c.megaAbilityCheckPending);
    assert(MegaEvolution_TriggerAbility(&b, &c) == 1);
    assert(c.megaAbilityCheckPending);
    assert(MegaEvolution_TriggerAbility(&b, &c) == 0);
    assert(!c.megaAbilityCheckPending);
    assert(sortCalls == 3 && effectCalls == 3);
    assert(MegaEvolution_TriggerAbility(&b, &c) == 0);
    assert(effectCalls == 3); // do not repeat completed activations
    assert(c.battleMons[1].formNum == 1 && c.battleMons[1].ability == ABILITY_ADAPTABILITY);
    assert(c.battleMons[1].weight == 575);
    assert(c.battleMons[1].curHP == 23 && enemy.mons[0].form == 0);
    assert(!MegaEvolution_Try(&b, &c, 1));
    assert(!MegaEvolution_CanUse(&b, &c, 3)); // same trainer's second doubles battler
    assert(!MegaEvolution_Try(&b, &c, 0)); // player declined
    c.megaRequestedMask = 1;
    c.battleMons[0].ability = ABILITY_ADAPTABILITY;
    c.battleMons[0].intimidateAnnounced = TRUE;
    assert(MegaEvolution_Try(&b, &c, 0));
    assert(c.battleMons[0].intimidateAnnounced); // unchanged ability is not rearmed
    assert(!MegaEvolution_CanUse(&b, &c, 2));
    assert(MegaEvolution_IsPartySlotMega(&b, &c, 2, 0));
    assert(!MegaEvolution_IsPartySlotMega(&b, &c, 0, 1));
    assert(!MegaEvolution_ToggleRequest(&b, &c, 0)); // already evolved
    c.battleMons[0].formNum = 0;
    MegaEvolution_RestoreOnSwitch(&b, &c, 0, 0);
    assert(c.battleMons[0].formNum == 1 && c.battleMons[0].ability == ABILITY_ADAPTABILITY);
    assert(player.mons[0].form == 0);
    assert(MegaEvolution_ItemIsLocked(&c.battleMons[0]));
    c.battleMons[0].species = SPECIES_CHIMCHAR;
    assert(!MegaEvolution_ItemIsLocked(&c.battleMons[0]));
    // Manectric shares trainer limits but needs its own stone and ability.
    c = (BattleContext){0};
    c.battleMons[0] = (BattleMon){ .species = SPECIES_MANECTRIC,
        .heldItem = ITEM_MANECTITE, .curHP = 23, .ability = ABILITY_STATIC };
    c.battlerActions[0][BATTLE_ACTION_PICK_COMMAND] = BATTLE_CONTROL_FIGHT;
    assert(MegaEvolution_SpeciesHasMega(SPECIES_MANECTRIC));
    assert(MegaEvolution_GetAbility(SPECIES_MANECTRIC, 1) == ABILITY_INTIMIDATE);
    assert(MegaEvolution_GetAbility(SPECIES_LUCARIO, 1) == ABILITY_ADAPTABILITY);
    assert(!MegaEvolution_SpeciesHasMega(SPECIES_CHIMCHAR));
    assert(MegaEvolution_ItemIsLocked(&c.battleMons[0]));
    c.battleMons[0].heldItem = ITEM_LUCARIONITE;
    assert(!MegaEvolution_CanUse(&b, &c, 0));
    c.battleMons[0].heldItem = ITEM_MANECTITE;
    assert(MegaEvolution_CanUse(&b, &c, 0));
    c.battleMons[0].intimidateAnnounced = TRUE;
    assert(MegaEvolution_ToggleRequest(&b, &c, 0));
    assert(MegaEvolution_Try(&b, &c, 0));
    assert(c.battleMons[0].formNum == 1);
    assert(c.battleMons[0].ability == ABILITY_INTIMIDATE);
    assert(c.battleMons[0].weight == 440);
    assert(!c.battleMons[0].intimidateAnnounced && c.megaAbilityCheckPending);
    assert(player.mons[0].form == 0);
    c.battleMons[0].intimidateAnnounced = TRUE;
    assert(MegaEvolution_TriggerAbility(&b, &c) == 0);
    assert(c.battleMons[0].intimidateAnnounced); // checker does not rearm it
    c.battleMons[0].formNum = 0;
    c.battleMons[0].ability = ABILITY_STATIC;
    MegaEvolution_RestoreOnSwitch(&b, &c, 0, 0);
    assert(c.battleMons[0].formNum == 1);
    assert(c.battleMons[0].ability == ABILITY_INTIMIDATE);
    assert(c.battleMons[0].weight == 440);
    // Two stones select two distinct forms of the same species. Record the
    // chosen form so switching/summary do not infer it from a later held item.
    for (int form = 1; form <= 2; form++) {
        c = (BattleContext){0};
        int stone = form == 1 ? ITEM_CHARIZARDITE_X : ITEM_CHARIZARDITE_Y;
        int ability = form == 1 ? ABILITY_TOUGH_CLAWS : ABILITY_DROUGHT;
        c.selectedPartySlot[0] = 3;
        c.battleMons[0] = (BattleMon){ .species = SPECIES_CHARIZARD,
            .heldItem = stone, .curHP = 24, .ability = ABILITY_BLAZE };
        c.battlerActions[0][BATTLE_ACTION_PICK_COMMAND] = BATTLE_CONTROL_FIGHT;
        assert(MegaEvolution_ItemIsLocked(&c.battleMons[0]));
        assert(MegaEvolution_CanUse(&b, &c, 0));
        assert(MegaEvolution_ToggleRequest(&b, &c, 0));
        assert(MegaEvolution_Try(&b, &c, 0));
        assert(c.battleMons[0].formNum == form);
        assert(c.battleMons[0].ability == ability);
        assert(MegaEvolution_GetAbility(SPECIES_CHARIZARD, form) == ability);
        assert(c.battleMons[0].type1 == TYPE_FIRE);
        assert(c.battleMons[0].type2 == (form == 1 ? TYPE_DRAGON : TYPE_FLYING));
        assert(lastCalculatedForm == form);
        assert(c.battleMons[0].curHP == 24 && player.mons[3].form == 0);
        assert(MegaEvolution_GetPartyForm(&b, &c, 0, 3) == form);
        assert(MegaEvolution_GetPartyForm(&b, &c, 2, 3) == form); // shared party
        assert(MegaEvolution_GetPartyForm(&b, &c, 0, 0) == 0);
        assert(!MegaEvolution_CanUse(&b, &c, 0)); // cannot change form mid-battle
        c.battleMons[2] = (BattleMon){ .species = SPECIES_CHARIZARD,
            .heldItem = form == 1 ? ITEM_CHARIZARDITE_Y : ITEM_CHARIZARDITE_X,
            .curHP = 24, .ability = ABILITY_BLAZE };
        assert(!MegaEvolution_CanUse(&b, &c, 2)); // shared trainer limit
        MegaEvolution_RestoreOnSwitch(&b, &c, 2, 3);
        assert(c.battleMons[2].formNum == form && c.battleMons[2].ability == ability);
        assert(c.battleMons[2].weight == (form == 1 ? 1105 : 1005));
        assert(lastCalculatedForm == form);
    }
    c = (BattleContext){0};
    c.battleMons[0] = (BattleMon){ .species = SPECIES_CHARIZARD,
        .heldItem = ITEM_MANECTITE, .curHP = 24 };
    assert(!MegaEvolution_CanUse(&b, &c, 0));
    assert(!MegaEvolution_ItemIsLocked(&c.battleMons[0]));
    c.battleMons[0].species = SPECIES_MANECTRIC;
    c.battleMons[0].heldItem = ITEM_CHARIZARDITE_X;
    assert(!MegaEvolution_CanUse(&b, &c, 0));
    assert(MegaEvolution_GetAbility(SPECIES_CHARIZARD, 0) == ABILITY_NONE);
    assert(MegaEvolution_GetAbility(SPECIES_CHARIZARD, 3) == ABILITY_NONE);
    // Controller must finish the transformation animation, then drain ability
    // scripts, and only then allow move-order calculation / battle actions.
    c = (BattleContext){0};
    c.battleMons[1] = (BattleMon){ .species = SPECIES_LUCARIO,
        .heldItem = ITEM_LUCARIONITE, .curHP = 23 };
    c.battlerActions[1][BATTLE_ACTION_PICK_COMMAND] = BATTLE_CONTROL_FIGHT;
    BattleControllerPlayer_CalcTurnOrder(&b, &c);
    assert(c.loadedScript == subscript_mega_evolution);
    assert(c.command == BATTLE_CONTROL_EXEC_SCRIPT);
    assert(c.commandNext == BATTLE_CONTROL_CALC_TURN_ORDER);
    assert(moveOrderReached == 0 && c.megaAbilityCheckPending);
    queuedEffects = 2;
    BattleControllerPlayer_CalcTurnOrder(&b, &c);
    assert(c.loadedScript == 2 && moveOrderReached == 0);
    BattleControllerPlayer_CalcTurnOrder(&b, &c);
    assert(c.loadedScript == 1 && moveOrderReached == 0);
    BattleControllerPlayer_CalcTurnOrder(&b, &c);
    assert(moveOrderReached == 1 && !c.megaAbilityCheckPending);
    // Check every newly imported form and stone through the real dispatch.
    for (int i = 4; i < NELEMS(sMegaForms); i++) {
        const MegaEvolutionData *row = &sMegaForms[i];
        c = (BattleContext){0};
        c.battleMons[0] = (BattleMon){ .species = row->species,
            .heldItem = row->stone, .curHP = 23 };
        c.battlerActions[0][BATTLE_ACTION_PICK_COMMAND] = BATTLE_CONTROL_FIGHT;
        assert(MegaEvolution_SpeciesHasMega(row->species));
        assert(MegaEvolution_GetStone(i) == row->stone);
        assert(MegaEvolution_ToggleRequest(&b, &c, 0));
        assert(MegaEvolution_Try(&b, &c, 0));
        assert(c.battleMons[0].formNum == row->form);
        assert(c.battleMons[0].ability == row->ability);
        assert(c.battleMons[0].type1 == row->type1 && c.battleMons[0].type2 == row->type2);
        assert(c.battleMons[0].weight == row->weight && c.battleMons[0].curHP == 23);
        assert(c.megaAbilityCheckPending);
        assert(MegaEvolution_GetPartyForm(&b, &c, 0, 0) == row->form);
        assert(!MegaEvolution_CanUse(&b, &c, 0));
        c = (BattleContext){0};
        c.battleMons[1] = (BattleMon){ .species = row->species,
            .heldItem = row->stone, .curHP = 23 };
        c.battlerActions[1][BATTLE_ACTION_PICK_COMMAND] = BATTLE_CONTROL_FIGHT;
        assert(MegaEvolution_Try(&b, &c, 1));
        assert(c.battleMons[1].formNum == row->form && c.battleMons[1].ability == row->ability);
    }
    assert(MegaEvolution_GetStone(-1) == ITEM_NONE);
    assert(MegaEvolution_GetStone(NELEMS(sMegaForms)) == ITEM_NONE);
    puts("Passed: all newly imported forms select their matching stone, stats form, ability, types and weight for both player and trainers.");
    puts("Passed: Lucario/Manectric/Charizard X/Y forms, matching stones and abilities, stone eligibility without a ring, immediate ability check draining, trainer auto-Mega after switching, toggle on/off, consent, shared doubles limit, temporary form restore.");
}
'''
with tempfile.TemporaryDirectory(prefix='mega-rules-') as work:
    path = Path(work)
    (path / 'test.c').write_text(prefix + commands + mocks + source + controller_dispatch + tests)
    subprocess.run(['gcc', '-std=c99', '-O2', '-I', str(ROOT / 'include'), '-I', str(ROOT / 'build'), str(path / 'test.c'), '-o', str(path / 'test')], check=True)
    subprocess.run([str(path / 'test')], check=True)
