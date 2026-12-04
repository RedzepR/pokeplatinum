#!/usr/bin/env python3
"""Run native follower decisions and validate every packed HGSS sprite resource."""
from pathlib import Path
import re
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
source = (ROOT / 'src/overlay005/pokemon_follower.c').read_text()
source = re.sub(r'^#include .*\n', '', source, flags=re.M)
source = source.replace('} FollowerSpriteSpec;', '} FollowerSpriteSpec;\n' +
                        (ROOT / 'include/overlay005/pokemon_follower_data.h').read_text())
code = r'''
#include <assert.h>
#include <stdint.h>
#include <string.h>
typedef uint8_t u8;
typedef uint16_t u16;
typedef int BOOL;
#define FALSE 0
#define TRUE 1
#define GF_ASSERT assert
#define MAP_OBJ_STATUS_0 1
#define SPECIES_NONE 0
#define NATIONAL_DEX_COUNT 493
#define OBJ_EVENT_GFX_INVISIBLE 8192
#define OBJ_EVENT_GFX_FOLLOWER_BASE 1024
#define OBJ_EVENT_GFX_FOLLOWER_SHINY_BASE 2048
#define GENDER_FEMALE 1
#define LOCALID_LEAD_MON 240
#define MOVEMENT_TYPE_FOLLOW_PLAYER 48
#define PLAYER_AVATAR_WALKING 0
#define MAP_LOAD_TYPE_OVERWORLD 0
#define MAP_OBJ_STATUS_18 (1 << 18)
#define MAP_OBJ_STATUS_19 (1 << 19)
#define MAP_OBJ_STATUS_PAUSE_ANIMATION (1 << 8)
#define MAP_OBJ_STATUS_HIDE (1 << 9)
#define FX32_ONE 4096
enum { MON_DATA_SPECIES, MON_DATA_FORM, MON_DATA_GENDER, MON_DATA_IS_EGG, MON_DATA_HP };
typedef struct { int fields[5]; int shiny; } Pokemon;
typedef struct { Pokemon mons[6]; int count, partner; } Party;
typedef struct { int localID, graphicsID, movementType, dir, x, z, y, rx, rz; } ObjectEvent;
typedef struct { int graphicsID, mapHeaderID, x, z, dir, hidden, flags, y, localID, paused, moving; } MapObject;
typedef struct { int anim, frame, advances, draw; } Billboard;
typedef struct { int localID; } MapObjectSave;
typedef struct { MapObject follower; int active, ready, capacity; } MapObjectManager;
typedef struct { MapObject object; int state; } PlayerAvatar;
typedef struct { int pause; } ProcessManager;
typedef struct { int mapHeaderID; } Location;
typedef struct {
    int runningFieldMap, mapLoadType, task, cutscene;
    MapObjectManager *mapObjMan;
    PlayerAvatar *playerAvatar;
    ProcessManager *processManager;
    Location *location;
    Party *saveData;
} FieldSystem;
static int creates, deletes, blocked;
static FieldSystem *currentField;
static FieldSystem *MapObject_FieldSystem(MapObject *p) { return currentField; }
static int FieldSystem_IsFollowerCutscene(FieldSystem *s) { return s->cutscene; }
static int MapObject_IsMovementPaused(MapObject *p) { return p->paused; }
static int MapObject_IsMoving(MapObject *p) { return p->moving; }
static int MapObject_CheckStatus(MapObject *p, int flag) { return p->flags & flag; }
static void MapObject_SetHidden(MapObject *p, int flag);
static int Billboard_GetAnimNum(Billboard *b) { return b->anim; }
static void Billboard_SetAnimNum(Billboard *b, int n) { b->anim = n; }
static void Billboard_SetAnimFrameNum(Billboard *b, int n) { b->frame = n; }
static void Billboard_AdvanceAnim(Billboard *b, int delta) { b->frame = (b->frame + delta) % (16 * FX32_ONE); b->advances++; }
static void Billboard_SetDrawFlag(Billboard *b, int draw) { b->draw = draw; }
static Billboard renderedFollower;
static Billboard *ov5_021EB1A0(MapObject *p) { return &renderedFollower; }
static int Pokemon_GetValue(Pokemon *p, int field, void *unused) { return p->fields[field]; }
static int Pokemon_IsShiny(Pokemon *p) { return p->shiny; }
static Party *SaveData_GetParty(Party *p) { return p; }
static Party *SaveData_GetVarsFlags(Party *p) { return p; }
static int Party_GetCurrentCount(Party *p) { return p->count; }
static Pokemon *Party_GetPokemonBySlotIndex(Party *p, int slot) { assert(slot < p->count); return &p->mons[slot]; }
static int SystemFlag_CheckHasPartner(Party *p) { return p->partner; }
static int FieldSystem_IsRunningTask(FieldSystem *s) { return s->task; }
static int PlayerAvatar_GetPlayerState(PlayerAvatar *p) { return p->state; }
static MapObject *PlayerAvatar_GetMapObject(PlayerAvatar *p) { return &p->object; }
static int MapHeader_IsAmitySquare(int id) { return id == 99; }
static int MapObject_IsHidden(MapObject *p) { return p->hidden; }
static MapObject *MapObjMan_LocalMapObjByIndex(MapObjectManager *m, int id) { assert(id == LOCALID_LEAD_MON); return m->active ? &m->follower : NULL; }
static void MapObject_Delete(MapObject *p);
static MapObjectManager *manager;
static MapObjectManager *MapObject_MapObjectManager(MapObject *p) { return manager; }
static void MapObject_Delete(MapObject *p) { assert(p == &manager->follower); manager->active = 0; deletes++; }
static int MapObjectMan_IsDrawInitialized(MapObjectManager *m) { return m->ready; }
static int MapObject_GetGraphicsID(MapObject *p) { return p->graphicsID; }
static int MapObject_GetMapHeaderID(MapObject *p) { return p->mapHeaderID; }
static int MapObject_GetX(MapObject *p) { return p->x; }
static int MapObject_GetZ(MapObject *p) { return p->z; }
static int MapObject_GetFacingDir(MapObject *p) { return p->dir; }
static int MapObject_GetPosY(MapObject *p) { return p->y; }
static int Direction_GetOpposite(int d) { return d ^ 1; }
static int MapObject_GetDxFromDir(int d) { return d == 2 ? -1 : d == 3 ? 1 : 0; }
static int MapObject_GetDzFromDir(int d) { return d == 0 ? -1 : d == 1 ? 1 : 0; }
static int TerrainCollisionManager_CheckCollision(FieldSystem *s, int x, int z) { assert(x >= 0 && z >= 0); return blocked; }
static MapObject *sub_0206326C(MapObjectManager *m, int x, int z, int prev) { return NULL; }
static void ObjectEvent_SetLocalID(ObjectEvent *e, int v) { e->localID = v; }
static void ObjectEvent_SetGraphicsID(ObjectEvent *e, int v) { e->graphicsID = v; }
static void ObjectEvent_SetMovementType(ObjectEvent *e, int v) { e->movementType = v; }
static void ObjectEvent_SetInitialDir(ObjectEvent *e, int v) { e->dir = v; }
static void ObjectEvent_SetMovementRangeX(ObjectEvent *e, int v) { e->rx = v; }
static void ObjectEvent_SetMovementRangeZ(ObjectEvent *e, int v) { e->rz = v; }
static void ObjectEvent_SetX(ObjectEvent *e, int v) { e->x = v; }
static void ObjectEvent_SetZ(ObjectEvent *e, int v) { e->z = v; }
static void ObjectEvent_SetY(ObjectEvent *e, int v) { e->y = v; }
static MapObject *MapObjectMan_AddMapObjectFromHeader(MapObjectManager *m, ObjectEvent *e, int map) {
    if (!m->capacity) return NULL;
    assert(e->localID == LOCALID_LEAD_MON && e->movementType == MOVEMENT_TYPE_FOLLOW_PLAYER);
    assert(e->rx == -1 && e->rz == -1);
    m->follower = (MapObject){ .graphicsID = e->graphicsID, .mapHeaderID = map, .x = e->x, .z = e->z, .dir = e->dir, .y = e->y, .localID = e->localID };
    m->active = 1; creates++; return &m->follower;
}
static void MapObject_SetStatusFlagOn(MapObject *p, int f) { p->flags |= f; if (f & MAP_OBJ_STATUS_HIDE) p->hidden = 1; }
static void MapObject_SetStatusFlagOff(MapObject *p, int f) { p->flags &= ~f; if (f & MAP_OBJ_STATUS_HIDE) p->hidden = 0; }
static int MapObject_GetLocalID(MapObject *p) { return p->localID; }
static BOOL MapObjectMan_FindObjectWithStatus(const MapObjectManager *m, MapObject **p, int *index, int status) {
    static MapObject npc = { .localID = 42 };
    if (*index == 0) {
        (*index)++;
        if (m->active) { *p = (MapObject *)&m->follower; return TRUE; }
    }
    if (*index == 1) { (*index)++; *p = &npc; return TRUE; }
    return FALSE;
}
static void MapObject_Save(FieldSystem *s, MapObject *p, MapObjectSave *save) { save->localID = p->localID; }
'''
code += source
map_source = (ROOT / 'src/map_object.c').read_text()
code += re.search(r'void MapObjectMan_SaveAll\([^\n]+\)\n\{.*?\n}', map_source, re.S)[0]
code += re.search(r'void MapObject_SetHidden\([^\n]+\)\n\{.*?\n}', map_source, re.S)[0]
code += r'''
int main(void) {
    Party party = { .count = 3 };
    party.mons[0].fields[MON_DATA_IS_EGG] = 1;
    party.mons[0].fields[MON_DATA_HP] = 10;
    party.mons[1].fields[MON_DATA_HP] = 0;
    Pokemon *lead = &party.mons[2];
    lead->fields[MON_DATA_HP] = 10;
    PlayerAvatar player = { .object = { .x = 10, .z = 10, .y = 12345, .dir = 1 } };
    MapObjectManager objects = { .ready = 1, .capacity = 1 };
    manager = &objects;
    ProcessManager process = {0}; Location location = { .mapHeaderID = 1 };
    FieldSystem field = { .runningFieldMap = 1, .saveData = &party, .playerAvatar = &player,
        .mapObjMan = &objects, .processManager = &process, .location = &location };
    currentField = &field;
    assert(PokemonFollower_GetLead(&field) == lead);
    for (int species = 1; species <= 493; species++) {
        lead->fields[MON_DATA_SPECIES] = species;
        lead->fields[MON_DATA_FORM] = 0; lead->shiny = 0;
        int expected = 1024 + sFollowerSprites[species].offset;
        assert(PokemonFollower_GraphicsID(lead) == expected);
        lead->shiny = 1;
        assert(PokemonFollower_GraphicsID(lead) == expected + 1024);
        lead->shiny = 0;
        if (sFollowerSprites[species].female) {
            lead->fields[MON_DATA_GENDER] = GENDER_FEMALE;
            assert(PokemonFollower_GraphicsID(lead) == expected + 1);
            lead->fields[MON_DATA_GENDER] = 0;
        } else {
            for (int form = 0; form <= sFollowerSprites[species].maxForm; form++) {
                lead->fields[MON_DATA_FORM] = form;
                assert(PokemonFollower_GraphicsID(lead) == expected + form);
            }
            lead->fields[MON_DATA_FORM] = 100;
            assert(PokemonFollower_GraphicsID(lead) == expected);
        }
    }
    lead->fields[MON_DATA_SPECIES] = 398; lead->fields[MON_DATA_FORM] = 0;
    PokemonFollower_Update(&field);
    assert(objects.active && creates == 1 && objects.follower.x == 10 && objects.follower.z == 9);
    assert(objects.follower.y == 12345);
    assert(objects.follower.flags == (MAP_OBJ_STATUS_18 | MAP_OBJ_STATUS_19));
    for (int i = 0; i < 100; i++) PokemonFollower_Update(&field);
    assert(creates == 1); // No repeated spawning or resource churn while idle.
    lead->fields[MON_DATA_SPECIES] = 25;
    PokemonFollower_Update(&field); assert(creates == 2 && deletes == 1);
    player.object.x = 50;
    PokemonFollower_Update(&field); assert(creates == 3 && objects.follower.x == 50);
    location.mapHeaderID = 2;
    PokemonFollower_Update(&field); assert(creates == 4 && objects.follower.mapHeaderID == 2);
    blocked = 1; PokemonFollower_Remove(&field); PokemonFollower_Update(&field);
    assert(objects.follower.x == player.object.x && objects.follower.z == player.object.z);
    for (int state = 1; state <= 30; state++) {
        player.state = state; PokemonFollower_Update(&field); assert(!objects.active);
        player.state = 0; PokemonFollower_Update(&field); assert(objects.active);
    }
    Billboard billboard = {0};
    assert(PokemonFollower_AnimateIdle(&objects.follower, &billboard));
    assert(billboard.advances == 1);
    field.task = 1; PokemonFollower_Update(&field); assert(objects.active && !objects.follower.hidden);
    int frozenFrame = billboard.frame;
    for (int i = 0; i < 32; i++) assert(PokemonFollower_AnimateIdle(&objects.follower, &billboard));
    assert(billboard.frame == frozenFrame && billboard.advances == 1);
    field.cutscene = 1; PokemonFollower_Update(&field);
    assert(objects.active && objects.follower.hidden && !renderedFollower.draw);
    field.cutscene = field.task = 0; PokemonFollower_Update(&field);
    assert(objects.active && !objects.follower.hidden && renderedFollower.draw);
    assert(PokemonFollower_AnimateIdle(&objects.follower, &billboard));
    assert(billboard.advances == 2);
    objects.follower.moving = 1;
    assert(!PokemonFollower_AnimateIdle(&objects.follower, &billboard));
    objects.follower.moving = 0;
    process.pause = 1; PokemonFollower_Update(&field);
    assert(objects.active && !objects.follower.hidden);
    frozenFrame = billboard.frame;
    PokemonFollower_AnimateIdle(&objects.follower, &billboard);
    assert(billboard.frame == frozenFrame);
    process.pause = 0;
    party.partner = 1; PokemonFollower_Update(&field); assert(!objects.active); party.partner = 0;
    location.mapHeaderID = 99; PokemonFollower_Update(&field); assert(!objects.active); location.mapHeaderID = 1;
    player.object.hidden = 1; PokemonFollower_Update(&field); assert(!objects.active); player.object.hidden = 0;
    for (int load = 1; load <= 4; load++) {
        field.mapLoadType = load; PokemonFollower_Update(&field); assert(!objects.active);
    }
    field.mapLoadType = 0; lead->fields[MON_DATA_HP] = 0;
    PokemonFollower_Update(&field); assert(!objects.active);
    lead->fields[MON_DATA_HP] = 10; objects.capacity = 0;
    PokemonFollower_Update(&field); assert(!objects.active);
    objects.capacity = 1; PokemonFollower_Update(&field); assert(objects.active);
    MapObjectSave saved[2] = { { 999 }, { 999 } };
    MapObjectMan_SaveAll(&field, &objects, saved, 2);
    assert(saved[0].localID == 42 && saved[1].localID == 0);
    PokemonFollower_Remove(&field); PokemonFollower_Remove(&field); assert(!objects.active);
    blocked = 0; player.object.x = player.object.z = 0;
    for (int dir = 1; dir <= 3; dir += 2) {
        player.object.dir = dir;
        PokemonFollower_Update(&field);
        assert(objects.active && objects.follower.x == 0 && objects.follower.z == 0);
        PokemonFollower_Remove(&field);
    }
    return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='pokemon-follower-') as temp:
    path = Path(temp) / 'test.c'
    binary = Path(temp) / 'test'
    path.write_text(code)
    subprocess.run(['cc', '-std=c99', '-Wall', '-Wextra', '-Wno-unused-parameter',
                    '-fsanitize=undefined,bounds', str(path), '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)

# Check the built NARC, not just source filenames: existing members retain IDs.
order = (ROOT / 'res/graphics/field_sprites/field_sprites.order').read_text().splitlines()
blob = (ROOT / 'build/res/graphics/field_sprites/field_sprites.narc').read_bytes()
offset = 16
while offset < len(blob):
    tag, size = struct.unpack_from('<4sI', blob, offset)
    if tag == b'BTAF':
        count = struct.unpack_from('<H', blob, offset + 8)[0]
        ranges = [struct.unpack_from('<II', blob, offset + 12 + 8 * i) for i in range(count)]
    if tag == b'GMIF':
        payload = blob[offset + 8:offset + size]
    offset += size
assert count == len(order)
for index in range(566):
    name = f'hgss_{index:03d}.nsbtx'
    member = order.index(name)
    start, end = ranges[member]
    assert payload[start:end] == (ROOT / 'res/graphics/field_sprites/followers' / name).read_bytes()
for name, palette in [('follower.bin', 0), ('follower_shiny.bin', 1)]:
    start, end = ranges[order.index(name)]
    data = payload[start:end]
    assert len(data) == 68 and data[36:52] == bytes([0, 1, 0, 1, 2, 3, 2, 3, 4, 5, 4, 5, 6, 7, 6, 7])
    assert data[52:68] == bytes([palette] * 16)
print('Passed: all 493 species/forms/genders/shinies, eligibility, lead changes, warps, transport/script recall, capacity, full-height spawning, save exclusion and 566 packed sprite resources.')
