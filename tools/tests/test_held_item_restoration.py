#!/usr/bin/env python3
"""Exercise native item consumption and the battle-result restoration hook."""
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def function(path, signature):
    return re.search(re.escape(signature) + r'\n\{.*?\n}',
                     (ROOT / path).read_text(), re.S)[0]


code = r'''
#include <assert.h>
#include <stdint.h>
#include <string.h>
typedef uint16_t u16;
typedef uint32_t u32;
typedef int BOOL;
#define FALSE 0
#define MAX_BATTLERS 4
#define MAX_PARTY_SIZE 6
#include "constants/items.h"
enum { MON_DATA_PERSONALITY, MON_DATA_OT_ID, MON_DATA_HELD_ITEM };
typedef struct {
    u32 personality, otID;
    u16 heldItem, hp, status, pp[4];
    u32 experience;
} Pokemon;
typedef struct { int count; Pokemon mons[MAX_PARTY_SIZE]; } Party;
typedef struct { Party *parties[MAX_BATTLERS]; int bag[20]; } BattleSystem;
typedef struct { Party *parties[MAX_BATTLERS]; } FieldBattleDTO;
typedef struct {
    u16 recycleItem[MAX_BATTLERS];
    struct { u16 heldItem; } battleMons[MAX_BATTLERS];
    int selectedPartySlot[MAX_BATTLERS];
    int scriptBattler;
} BattleContext;
static int Party_GetCurrentCount(const Party *party) { return party->count; }
static Pokemon *Party_GetPokemonBySlotIndex(const Party *party, int slot) {
    assert(slot >= 0 && slot < party->count);
    return (Pokemon *)&party->mons[slot];
}
static u32 Pokemon_GetValue(Pokemon *mon, int key, void *unused) {
    switch (key) {
    case MON_DATA_PERSONALITY: return mon->personality;
    case MON_DATA_OT_ID: return mon->otID;
    case MON_DATA_HELD_ITEM: return mon->heldItem;
    default: assert(0); return 0;
    }
}
static void Pokemon_SetValue(Pokemon *mon, int key, const u16 *value) {
    assert(key == MON_DATA_HELD_ITEM); mon->heldItem = *value;
}
static void BattleScript_Iter(BattleContext *ctx, int count) { assert(count == 1); }
static int BattleScript_Read(BattleContext *ctx) { return ctx->scriptBattler; }
static int BattleScript_Battler(BattleSystem *sys, BattleContext *ctx, int battler) {
    assert(battler >= 0 && battler < MAX_BATTLERS); return battler;
}
static void BattleMon_CopyToParty(BattleSystem *sys, BattleContext *ctx, int battler) {
    Party_GetPokemonBySlotIndex(sys->parties[battler], ctx->selectedPartySlot[battler])->heldItem = ctx->battleMons[battler].heldItem;
}
'''
code += function('src/battle/battle_main.c',
                 'static void BattleMain_RestoreHeldItems(BattleSystem *battleSys, const FieldBattleDTO *dto)') + '\n'
code += function('src/battle/battle_script.c',
                 'static BOOL BtlCmd_RemoveItem(BattleSystem *battleSys, BattleContext *battleCtx)') + '\n'
code += r'''
int main(void) {
    Party originals[MAX_BATTLERS] = {0}, parties[MAX_BATTLERS] = {0};
    BattleSystem sys = {0};
    FieldBattleDTO dto = {0};
    BattleContext ctx = {0};
    for (int side = 0; side < MAX_BATTLERS; side++) {
        sys.parties[side] = &parties[side]; dto.parties[side] = &originals[side];
        originals[side].count = MAX_PARTY_SIZE;
        for (int slot = 0; slot < MAX_PARTY_SIZE; slot++) {
            originals[side].mons[slot] = (Pokemon) {
                .personality = side * 10 + slot, .otID = 42 + side,
                .heldItem = ITEM_ORAN_BERRY + slot, .hp = 100, .experience = 500
            };
        }
        parties[side] = originals[side];
    }
    Party snapshot[MAX_BATTLERS];
    memcpy(snapshot, originals, sizeof(snapshot));
    // Every berry, single-use item, ordinary held item and empty slot returns.
    for (int item = ITEM_NONE; item < MAX_ITEMS; item++) {
        originals[0].mons[0].heldItem = item;
        parties[0].mons[0].heldItem = item;
        ctx.battleMons[0].heldItem = item;
        assert(BtlCmd_RemoveItem(&sys, &ctx) == FALSE);
        assert(ctx.recycleItem[0] == item);
        assert(ctx.battleMons[0].heldItem == ITEM_NONE);
        assert(parties[0].mons[0].heldItem == ITEM_NONE); // Gone during battle.
        BattleMain_RestoreHeldItems(&sys, &dto);
        assert(parties[0].mons[0].heldItem == item);
        assert(ctx.battleMons[0].heldItem == ITEM_NONE); // No mid-battle refill.
    }
    memcpy(originals, snapshot, sizeof(snapshot));
    // All party slots, including fainted/benched Pokemon and NPC partner slots.
    for (int side = 0; side < MAX_BATTLERS; side++) {
        for (int slot = 0; slot < MAX_PARTY_SIZE; slot++) {
            Pokemon *mon = &parties[side].mons[slot];
            mon->heldItem = ITEM_NONE;
            mon->hp = slot * 3;
            mon->status = side + 1;
            mon->experience += 123;
            mon->pp[0] = 2;
        }
    }
    Party expected[MAX_BATTLERS];
    memcpy(expected, parties, sizeof(expected));
    for (int side = 0; side < MAX_BATTLERS; side++) {
        for (int slot = 0; slot < MAX_PARTY_SIZE; slot++) {
            expected[side].mons[slot].heldItem = originals[side].mons[slot].heldItem;
        }
    }
    sys.bag[0] = 3; // Consumed Bag items are outside held-item restoration.
    BattleMain_RestoreHeldItems(&sys, &dto);
    assert(memcmp(parties, expected, sizeof(expected)) == 0);
    assert(memcmp(originals, snapshot, sizeof(snapshot)) == 0);
    assert(sys.bag[0] == 3);
    // Trick/Thief: reset both holders, including a previously empty slot.
    originals[0].mons[0].heldItem = ITEM_NONE;
    originals[1].mons[0].heldItem = ITEM_SITRUS_BERRY;
    parties[0].mons[0].heldItem = ITEM_SITRUS_BERRY;
    parties[1].mons[0].heldItem = ITEM_NONE;
    BattleMain_RestoreHeldItems(&sys, &dto);
    assert(parties[0].mons[0].heldItem == ITEM_NONE);
    assert(parties[1].mons[0].heldItem == ITEM_SITRUS_BERRY);
    // An item consumed, Recycled, then consumed again still returns only once.
    originals[0].mons[0].heldItem = ITEM_FOCUS_SASH;
    for (int cycle = 0; cycle < 3; cycle++) {
        ctx.battleMons[0].heldItem = ITEM_FOCUS_SASH;
        BtlCmd_RemoveItem(&sys, &ctx);
    }
    BattleMain_RestoreHeldItems(&sys, &dto);
    assert(parties[0].mons[0].heldItem == ITEM_FOCUS_SASH && sys.bag[0] == 3);
    BattleMain_RestoreHeldItems(&sys, &dto); // Idempotent cleanup, no duplication.
    assert(parties[0].mons[0].heldItem == ITEM_FOCUS_SASH);
    // A captured Pokemon appended to the party keeps its own held item.
    originals[0].count = 1; parties[0].count = 2;
    parties[0].mons[1].heldItem = ITEM_LUM_BERRY;
    BattleMain_RestoreHeldItems(&sys, &dto);
    assert(parties[0].mons[1].heldItem == ITEM_LUM_BERRY);
    // Empty parties and shorter/mismatched parties are safe.
    originals[2].count = parties[2].count = 0;
    parties[1].count = 1;
    parties[1].mons[0].personality++;
    parties[1].mons[0].heldItem = ITEM_LEFTOVERS;
    BattleMain_RestoreHeldItems(&sys, &dto);
    assert(parties[1].mons[0].heldItem == ITEM_LEFTOVERS);
    parties[1].mons[0].personality--;
    parties[1].mons[0].otID++;
    BattleMain_RestoreHeldItems(&sys, &dto);
    assert(parties[1].mons[0].heldItem == ITEM_LEFTOVERS);
    return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='held-item-restoration-') as temp:
    source = Path(temp) / 'test.c'
    binary = Path(temp) / 'test'
    source.write_text(code)
    subprocess.run(['cc', '-std=c99', '-fsanitize=undefined,bounds',
                    '-I', str(ROOT / 'build'), '-I', str(ROOT / 'include'),
                    str(source), '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)

cleanup = function('src/battle/battle_main.c',
                   'static void BattleMain_CopyBattleSysToDTOAndFree(ApplicationManager *appMan)')
assert cleanup.index('BattleMain_RestoreHeldItems(battleSys, dto);') < cleanup.index('Party_Copy(')
assert 'resultMask' not in function('src/battle/battle_main.c',
                                  'static void BattleMain_RestoreHeldItems(BattleSystem *battleSys, const FieldBattleDTO *dto)')
print('Passed: native in-battle consumption, all held items restored at cleanup, fainted/benched/partner Pokemon, capture, transfer and Recycle safety, no Bag refill, and HP/status/PP/experience persistence.')
