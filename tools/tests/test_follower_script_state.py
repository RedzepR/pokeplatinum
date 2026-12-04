#!/usr/bin/env python3
"""Execute native cutscene tracking across nested scripts and movement lists."""
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
source = (ROOT / 'src/script_manager.c').read_text()
code = r'''
#include <assert.h>
#include <stddef.h>
#include <stdint.h>
typedef int BOOL;
typedef uint16_t u16;
#define TRUE 1
#define FALSE 0
#define LOCALID_LEAD_MON 240
#include "generated/movement_actions.h"
#include "overlay005/map_object_anim_cmd.h"
typedef struct { BOOL followerCutscene; } ScriptManager;
typedef struct FieldTask { struct FieldTask *prev; BOOL (*func)(struct FieldTask *); void *env; } FieldTask;
typedef struct { int hidden; } MapObject;
typedef struct { FieldTask *task; MapObject *mapObjMan; } FieldSystem;
static BOOL FieldTask_RunScript(FieldTask *task) { return FALSE; }
static BOOL OtherTask(FieldTask *task) { return FALSE; }
static MapObject *MapObjMan_LocalMapObjByIndex(MapObject *object, int id) { assert(id == 240); return object; }
static void MapObject_SetHidden(MapObject *object, BOOL hidden) { object->hidden = hidden; }
'''
for name in ['FieldSystem_IsFollowerCutscene', 'FieldSystem_MarkFollowerCutscene',
             'ScriptManager_IsFollowerCutsceneMovement']:
    code += re.search(r'(?:BOOL|void) ' + name + r'\([^\n]+\)\n\{.*?\n}', source, re.S)[0] + '\n'
code += r'''
int main(void) {
    ScriptManager manager = {0}, nested = {0};
    FieldTask parent = { .func = FieldTask_RunScript, .env = &manager };
    FieldTask child = { .prev = &parent, .func = OtherTask };
    MapObject follower = {0};
    FieldSystem field = { .task = &parent, .mapObjMan = &follower };
    assert(!FieldSystem_IsFollowerCutscene(&field)); // Ordinary NPC dialogue.
    field.task = &child;
    assert(!FieldSystem_IsFollowerCutscene(&field)); // Dialogue child app.
    FieldSystem_MarkFollowerCutscene(&field);
    assert(manager.followerCutscene && follower.hidden);
    assert(FieldSystem_IsFollowerCutscene(&field));
    child.func = FieldTask_RunScript; child.env = &nested;
    FieldSystem_MarkFollowerCutscene(&field);
    assert(manager.followerCutscene && nested.followerCutscene);
    field.task = &parent;
    assert(FieldSystem_IsFollowerCutscene(&field)); // Latched after movement.
    parent.env = NULL;
    assert(!FieldSystem_IsFollowerCutscene(&field)); // Completed script callback.
    FieldSystem_MarkFollowerCutscene(&field); // No freed-environment access.
    field.task = NULL;
    assert(!FieldSystem_IsFollowerCutscene(&field));
    for (int action = 0; action <= MOVEMENT_ACTION_END; action++) {
        MapObjectAnimCmd moves[] = { { action, 1 }, { MOVEMENT_ACTION_END, 0 } };
        BOOL still = action <= MOVEMENT_ACTION_FACE_EAST
            || (action >= MOVEMENT_ACTION_WALK_ON_SPOT_SLOWER_NORTH && action <= MOVEMENT_ACTION_JUMP_ON_SPOT_FAST_EAST)
            || (action >= MOVEMENT_ACTION_DELAY_1 && action <= MOVEMENT_ACTION_DELAY_32)
            || (action >= MOVEMENT_ACTION_LOCK_DIR && action <= MOVEMENT_ACTION_EMOTE_EXCLAMATION_MARK)
            || action == MOVEMENT_ACTION_PLAYER_RECEIVE || action == MOVEMENT_ACTION_END;
        assert(ScriptManager_IsFollowerCutsceneMovement(moves) == !still);
    }
    MapObjectAnimCmd gestures[] = { { MOVEMENT_ACTION_FACE_SOUTH, 1 }, { MOVEMENT_ACTION_DELAY_8, 1 }, { MOVEMENT_ACTION_EMOTE_EXCLAMATION_MARK, 1 }, { MOVEMENT_ACTION_END, 0 } };
    assert(!ScriptManager_IsFollowerCutsceneMovement(gestures));
    gestures[2].movementAction = MOVEMENT_ACTION_WALK_NORMAL_NORTH;
    assert(ScriptManager_IsFollowerCutsceneMovement(gestures));
    return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='follower-script-state-') as temp:
    path = Path(temp) / 'test.c'
    binary = Path(temp) / 'test'
    path.write_text(code)
    subprocess.run(['cc', '-std=c99', '-fsanitize=undefined,bounds',
                    '-I', str(ROOT / 'build'), '-I', str(ROOT / 'include'),
                    str(path), '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True)
print('Passed: NPC dialogue versus cutscene movement, nested script latching, callback cleanup and stationary gestures.')
