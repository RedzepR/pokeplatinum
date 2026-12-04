#!/usr/bin/env python3
"""Run native bag/teaching code against reusable and duplicate TM scenarios."""
from pathlib import Path
import json
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def function(path, name):
    source = (ROOT / path).read_text()
    return re.search(r'^(?:static )?\w+(?: \*)? ' + name + r'\([^\n]+\)\n\{.*?\n}', source, re.M | re.S)[0]


code = r'''
#include <assert.h>
#include <stdint.h>
#include <string.h>
typedef uint8_t u8;
typedef uint16_t u16;
typedef uint32_t u32;
typedef int BOOL;
#define TRUE 1
#define FALSE 0
#include "constants/items.h"
#include "generated/moves.h"
enum HeapID { HEAP_ID_PARTY_MENU, HEAP_ID_FIELD2 };
enum { ITEM_PARAM_FIELD_POCKET };
#define BAG_SLOT_INVALID ((u32)-1)
#define BAG_MAX_QUANTITY_ITEM 999
#define BAG_MAX_QUANTITY_TMHM 99
'''
header = (ROOT / 'include/bag.h').read_text()
code += '\n'.join(re.findall(r'^#define \w+_POCKET_SIZE\s+\d+', header, re.M)) + '\n'
code += re.search(r'typedef struct BagItem \{.*?} BagItem;', header, re.S)[0] + '\n'
code += re.search(r'typedef struct Bag \{.*?} Bag;', header, re.S)[0] + '\n'
code += r'''
static int Item_LoadParam(u16 item, int param, enum HeapID heap) {
    assert(param == ITEM_PARAM_FIELD_POCKET);
    if (item >= FIRST_TMHM_IDX && item <= LAST_TMHM_IDX) return POCKET_TMHMS;
    if (item == ITEM_POTION) return POCKET_MEDICINE;
    return POCKET_ITEMS;
}
void Pocket_Sort(BagItem *, u32);
void Pocket_SortEmpty(BagItem *, u32);
u16 Bag_GetItemQuantity(Bag *, u16, enum HeapID);
'''
code += function('src/item.c', 'Item_IsTM') + '\n'
for name in ['Bag_GetPocketForItem', 'Pocket_FindSlotToAddItem', 'Bag_FindSlotToAddItem',
             'Bag_CanFitItem', 'Bag_CanBuyItem', 'Bag_TryAddItem',
             'Pocket_FindSlotWithItemQuantity', 'Bag_FindSlotWithItemQuantity',
             'Bag_TryRemoveItem', 'Bag_GetItemQuantity', 'BagItem_Swap',
             'Pocket_SortEmpty', 'Pocket_Sort']:
    # Pointer-returning native signatures have the star adjacent to the name.
    source = (ROOT / 'src/bag.c').read_text()
    code += re.search(r'^(?:static )?[^\n;]+\b' + name + r'\([^\n]+\)\n\{.*?\n}', source, re.M | re.S)[0] + '\n'
code += r'''
enum { MON_DATA_MOVE1, MON_DATA_MOVE1_PP_UPS = 4, MON_DATA_MOVE1_PP = 8,
       FRIENDSHIP_EVENT_LEARN_TMHM };
typedef struct { u32 values[12]; int friendshipEvents; } Pokemon;
typedef struct { u16 learnedMove, usedItemID; Bag *bag; } PartyMenu;
typedef struct { PartyMenu *partyMenu; } PartyMenuApplication;
static void Pokemon_SetValue(Pokemon *p, int key, const u32 *v) { p->values[key] = *v; }
static u32 MoveTable_CalcMaxPP(u16 move, int ups) { assert(ups == 0); return 15; }
static u16 GetCurrentMapLabel(PartyMenuApplication *a) { return 42; }
static void Pokemon_UpdateFriendship(Pokemon *p, int event, u16 map) {
    assert(event == FRIENDSHIP_EVENT_LEARN_TMHM && map == 42); p->friendshipEvents++;
}
'''
# Use the real TM/HM mapping to ensure randomizing a TM to an HM move is safe.
code += '#include "res/items/item_tm_move_map.h"\n'
code += function('src/item.c', 'Item_IsHMMove') + '\n'
code += function('src/applications/party_menu/callbacks.c', 'TeachMove') + '\n'
code += r'''
int main(void) {
    Bag bag = {0};
    for (int tm = ITEM_TM01; tm <= ITEM_TM92; tm++) {
        assert(Item_IsTM(tm));
        assert(Bag_CanBuyItem(&bag, tm, 1, 0));
        assert(!Bag_CanBuyItem(&bag, tm, 2, 0));
        assert(!Bag_CanBuyItem(&bag, tm, 0, 0));
        assert(Bag_TryAddItem(&bag, tm, 65535, 0));
        assert(Bag_GetItemQuantity(&bag, tm, 0) == 1);
        assert(!Bag_CanBuyItem(&bag, tm, 1, 0));
        assert(Bag_CanFitItem(&bag, tm, 65535, 0));
        assert(Bag_TryAddItem(&bag, tm, 65535, 0));
        assert(Bag_GetItemQuantity(&bag, tm, 0) == 1);
    }
    assert(!Item_IsTM(ITEM_TM01 - 1) && !Item_IsTM(ITEM_HM01));
    // A randomized count of zero must not create a ghost bag entry.
    Bag empty = {0}, snapshot = {0};
    assert(Bag_TryAddItem(&empty, ITEM_TM01, 0, 0));
    assert(memcmp(&empty, &snapshot, sizeof(empty)) == 0);
    // HMs and ordinary consumables retain their native stacking limits.
    for (int hm = ITEM_HM01; hm <= ITEM_HM08; hm++) {
        assert(!Item_IsTM(hm));
        assert(Bag_TryAddItem(&bag, hm, 99, 0));
        assert(!Bag_TryAddItem(&bag, hm, 1, 0));
    }
    assert(Bag_TryAddItem(&bag, ITEM_POTION, 999, 0));
    assert(!Bag_CanBuyItem(&bag, ITEM_POTION, 1, 0));
    assert(Bag_TryRemoveItem(&bag, ITEM_POTION, 5, 0));
    assert(Bag_CanBuyItem(&bag, ITEM_POTION, 5, 0));
    // All 100 TM/HM slots are occupied. Duplicate rewards still finish.
    assert(Bag_CanFitItem(&bag, ITEM_TM92, 65535, 0));
    bag.tmHms[91].quantity = 65535; // Inject an old/randomized oversized stack.
    assert(!Bag_CanBuyItem(&bag, ITEM_TM92, 1, 0));
    assert(Bag_TryAddItem(&bag, ITEM_TM92, 65535, 0));
    assert(Bag_GetItemQuantity(&bag, ITEM_TM92, 0) == 1);
    for (int i = 0; i < TMHM_POCKET_SIZE; i++) {
        assert(bag.tmHms[i].item == ITEM_TM01 + i);
    }
    // Teach repeatedly into each move slot: move/PP/friendship still update.
    PartyMenu menu = { .learnedMove = MOVE_THUNDERBOLT, .usedItemID = ITEM_TM24, .bag = &bag };
    PartyMenuApplication app = { .partyMenu = &menu };
    Pokemon mon = {0};
    for (int i = 0; i < 100; i++) {
        TeachMove(&app, &mon, i % 4);
        assert(Bag_GetItemQuantity(&bag, ITEM_TM24, 0) == 1);
        assert(mon.values[i % 4] == MOVE_THUNDERBOLT);
        assert(mon.values[4 + i % 4] == 0);
        assert(mon.values[8 + i % 4] == 15);
    }
    assert(mon.friendshipEvents == 100);
    // Existing oversized stacks can also be taught safely before normalization.
    bag.tmHms[23].quantity = 99;
    TeachMove(&app, &mon, 0);
    assert(Bag_GetItemQuantity(&bag, ITEM_TM24, 0) == 99);
    menu.usedItemID = ITEM_HM03; menu.learnedMove = MOVE_SURF;
    TeachMove(&app, &mon, 0);
    assert(Bag_GetItemQuantity(&bag, ITEM_HM03, 0) == 99);
    menu.usedItemID = ITEM_TM24; // Randomizer TM that teaches an HM move.
    TeachMove(&app, &mon, 0);
    assert(Bag_GetItemQuantity(&bag, ITEM_TM24, 0) == 99);
    menu.usedItemID = ITEM_NONE; // Free move reminder has no item to consume.
    TeachMove(&app, &mon, 0);
    assert(mon.friendshipEvents == 103);
    return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='reusable-tms-') as temp:
    path = Path(temp) / 'test.c'
    binary = Path(temp) / 'test'
    path.write_text(code)
    subprocess.run(['cc', '-std=c99', '-fsanitize=undefined,bounds',
                    '-I', str(ROOT / 'build'), '-I', str(ROOT / 'include'),
                    str(path), '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)

for n in range(1, 93):
    item = json.loads((ROOT / f'res/items/data/tm{n:02}.json').read_text())
    assert item['preventToss'] and item['fieldUseFunc'] == 'ITEM_USE_FUNC_TM_HM'
    assert item['price'] > 0

print('Passed: all 92 reusable TMs, duplicate and oversized rewards, full bag, purchase limits, repeated teaching, HM/consumable/reminder compatibility and permanent ownership flags.')
