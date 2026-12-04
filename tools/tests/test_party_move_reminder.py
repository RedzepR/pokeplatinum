#!/usr/bin/env python3
"""Exercise native reminder eligibility, party menu capacity and return cleanup."""
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def function(path, signature):
    source = (ROOT / path).read_text()
    return re.search(re.escape(signature) + r'\n\{.*?\n}', source, re.S)[0]


code = r'''
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
typedef uint8_t u8;
typedef uint16_t u16;
typedef uint32_t u32;
typedef int BOOL;
#define TRUE 1
#define FALSE 0
#define GF_ASSERT assert
enum HeapID { HEAP_ID_PARTY_MENU, HEAP_ID_FIELD2 };
enum { MON_DATA_SPECIES, MON_DATA_FORM, MON_DATA_LEVEL, MON_DATA_MOVE1 };
#define LEARNED_MOVES_MAX 4
#define MAX_NUMBER_REMINDER_MOVES 22
#define LEVEL_UP_MOVESET_TERMINATOR 0xffff
#define GET_LEVEL(move) (((move) & 0xffff0000) >> 16)
#define GET_MOVE(move) ((move) & 0xffff)
typedef struct { int level; u16 moves[4]; } Pokemon;
typedef struct { Pokemon mons[6]; int count; } Party;
typedef struct { Party *saveData; int salon; } FieldSystem;
typedef struct { Party *party; FieldSystem *fieldSystem; } PartyMenu;
typedef struct {
    PartyMenu *partyMenu;
    int currPartySlot;
    struct { int isEgg, heldItem; } partyMembers[6];
} PartyMenuApplication;
typedef struct { Pokemon *mon; u16 *moves; } MoveReminderData;
typedef struct { void *taskData; int fieldMoveContext; int callbackSet; } StartMenu;
typedef struct { FieldSystem *fieldSystem; StartMenu *menu; } FieldTask;
static int allocations, returnedSlot;
static u32 learnset[22];
static void *Heap_Alloc(enum HeapID heap, size_t size) {
    void *p = malloc(size); assert(p); allocations++; return p;
}
static void Heap_Free(void *p) { assert(p); allocations--; free(p); }
static void MoveReminderData_Free(MoveReminderData *p) { Heap_Free(p); }
static int Pokemon_GetValue(Pokemon *p, int field, void *unused) {
    if (field == MON_DATA_LEVEL) return p->level;
    if (field >= MON_DATA_MOVE1) return p->moves[field - MON_DATA_MOVE1];
    return 0;
}
static void Pokemon_LoadLevelUpMovesOf(int species, int form, u32 *buffer) {
    memcpy(buffer, learnset, sizeof(learnset));
}
static Pokemon *Party_GetPokemonBySlotIndex(Party *p, int slot) {
    assert(slot >= 0 && slot < p->count); return &p->mons[slot];
}
static int Party_GetCurrentCount(Party *p) { return p->count; }
static Party *SaveData_GetParty(Party *p) { return p; }
static int FieldSystem_IsInBattleTowerSalon(FieldSystem *s) { return s->salon; }
static int Item_IsMail(int item) { return item == 99; }
static int GetFieldMoveIndex(int move) { return move >= 10 && move <= 13 ? 16 + move - 10 : 0xff; }
static void PartyMenu_SetKnownFieldMove(PartyMenuApplication *a, int move, int entry) { assert(entry < 4); }
static FieldSystem *FieldTask_GetFieldSystem(FieldTask *t) { return t->fieldSystem; }
static StartMenu *FieldTask_GetEnv(FieldTask *t) { return t->menu; }
static BOOL StartMenu_ExitPartyMenu(FieldTask *t) { return FALSE; }
static void *FieldSystem_OpenPartyMenu(FieldSystem *s, void *ctx, int slot) {
    assert(allocations == 0); returnedSlot = slot; return s;
}
static void StartMenu_SetCallback(StartMenu *m, BOOL (*callback)(FieldTask *)) {
    assert(callback == StartMenu_ExitPartyMenu); m->callbackSet++;
}
'''
header = (ROOT / 'include/applications/party_menu/context_menu.h').read_text()
code += re.search(r'enum PartyMenuActionID \{.*?\n};', header, re.S)[0] + '\n'
for path, signature in [
    ('src/move_reminder_data.c', 'u16 *MoveReminderData_GetMoves(Pokemon *mon, enum HeapID heapID)'),
    ('src/move_reminder_data.c', 'BOOL MoveReminderData_HasMoves(u16 *moves)'),
    ('src/applications/party_menu/main.c', 'static u8 GetContextMenuEntriesForPartyMon(PartyMenuApplication *application, u8 *menuEntriesBuffer)'),
    ('src/start_menu.c', 'static BOOL StartMenu_ExitMoveReminder(FieldTask *fieldTask)'),
]:
    code += function(path, signature) + '\n'
code += r'''
static int contains(u8 *menu, int count, int value) {
    for (int i = 0; i < count; i++) if (menu[i] == value) return 1;
    return 0;
}
int main(void) {
    Party party = { .count = 6 };
    FieldSystem system = { .saveData = &party };
    PartyMenu menu = { .party = &party, .fieldSystem = &system };
    PartyMenuApplication app = { .partyMenu = &menu, .currPartySlot = 2 };
    Pokemon *mon = &party.mons[2];
    mon->level = 10;
    mon->moves[0] = 1;
    learnset[0] = (1 << 16) | 1;  // Already known.
    learnset[1] = (5 << 16) | 2;  // Eligible.
    learnset[2] = (8 << 16) | 2;  // Duplicate eligible entry.
    learnset[3] = (20 << 16) | 3; // Not yet available.
    learnset[4] = LEVEL_UP_MOVESET_TERMINATOR;
    u16 *moves = MoveReminderData_GetMoves(mon, HEAP_ID_PARTY_MENU);
    assert(MoveReminderData_HasMoves(moves));
    assert(moves[0] == 2 && moves[1] == LEVEL_UP_MOVESET_TERMINATOR);
    Heap_Free(moves);
    u8 entries[9];
    int count = GetContextMenuEntriesForPartyMon(&app, entries);
    assert(count == 5 && entries[0] == ACTION_SUMMARY);
    assert(entries[1] == ACTION_SWITCH && entries[2] == ACTION_REMEMBER_MOVE);
    assert(entries[3] == ACTION_ITEM && entries[4] == ACTION_CANCEL);
    assert(allocations == 0);

    // Expanded archive: move IDs beyond 511 and level 100 survive decoding.
    mon->level = 100;
    learnset[0] = (100u << 16) | 518;
    learnset[1] = LEVEL_UP_MOVESET_TERMINATOR;
    moves = MoveReminderData_GetMoves(mon, HEAP_ID_PARTY_MENU);
    assert(moves[0] == 518 && moves[1] == LEVEL_UP_MOVESET_TERMINATOR);
    Heap_Free(moves);
    mon->level = 10;
    learnset[0] = (5 << 16) | 2;
    learnset[1] = LEVEL_UP_MOVESET_TERMINATOR;

    // Full field-move menu must fit the new nine-entry buffer, including Mail.
    for (int i = 0; i < 4; i++) mon->moves[i] = 10 + i;
    app.partyMembers[2].heldItem = 99;
    count = GetContextMenuEntriesForPartyMon(&app, entries);
    assert(count == 9 && entries[5] == ACTION_SWITCH);
    assert(entries[6] == ACTION_REMEMBER_MOVE && entries[7] == ACTION_MAIL);
    assert(entries[8] == ACTION_CANCEL && allocations == 0);

    // Empty/future-only/known-only lists, Eggs and restricted menus hide it.
    learnset[0] = LEVEL_UP_MOVESET_TERMINATOR;
    count = GetContextMenuEntriesForPartyMon(&app, entries);
    assert(!contains(entries, count, ACTION_REMEMBER_MOVE));
    learnset[0] = (20 << 16) | 2;
    learnset[1] = LEVEL_UP_MOVESET_TERMINATOR;
    count = GetContextMenuEntriesForPartyMon(&app, entries);
    assert(!contains(entries, count, ACTION_REMEMBER_MOVE));
    learnset[0] = (1 << 16) | 10;
    count = GetContextMenuEntriesForPartyMon(&app, entries);
    assert(!contains(entries, count, ACTION_REMEMBER_MOVE));
    learnset[0] = (1 << 16) | 2;
    app.partyMembers[2].isEgg = 1;
    count = GetContextMenuEntriesForPartyMon(&app, entries);
    assert(!contains(entries, count, ACTION_REMEMBER_MOVE));
    app.partyMembers[2].isEgg = 0;
    system.salon = 1;
    count = GetContextMenuEntriesForPartyMon(&app, entries);
    assert(count == 2 && !contains(entries, count, ACTION_REMEMBER_MOVE));
    system.salon = 0;

    // Same return path after teaching or cancelling: preserve all six slots
    // and free both caller-owned allocations before reopening the party.
    for (int slot = 0; slot < 6; slot++) {
        MoveReminderData *data = Heap_Alloc(HEAP_ID_FIELD2, sizeof(*data));
        data->mon = &party.mons[slot];
        data->moves = Heap_Alloc(HEAP_ID_FIELD2, 2 * sizeof(u16));
        StartMenu start = { .taskData = data };
        FieldTask task = { .fieldSystem = &system, .menu = &start };
        assert(StartMenu_ExitMoveReminder(&task) == FALSE);
        assert(returnedSlot == slot && allocations == 0 && start.callbackSet == 1);
    }
    return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='party-move-reminder-') as temp:
    source = Path(temp) / 'test.c'
    binary = Path(temp) / 'test'
    source.write_text(code)
    subprocess.run(['cc', '-std=c99', '-Wall', '-Wextra', '-Wno-unused-parameter',
                    '-fsanitize=undefined,bounds', str(source), '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
print('Party reminder eligibility, duplicate filtering, nine-entry menus, Eggs, restrictions and return cleanup passed.')
