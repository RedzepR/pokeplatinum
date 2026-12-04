#include "overlay005/pokemon_follower.h"

#include <nitro.h>
#include <string.h>

#include "constants/field/map_load.h"
#include "constants/player_avatar.h"
#include "constants/scrcmd.h"
#include "constants/species.h"
#include "generated/genders.h"
#include "generated/movement_types.h"
#include "generated/object_events_gfx.h"

#include "field/field_system.h"

#include "field_task.h"
#include "map_header.h"
#include "map_object.h"
#include "map_object_move.h"
#include "party.h"
#include "player_avatar.h"
#include "pokemon.h"
#include "script_manager.h"
#include "system_flags.h"
#include "terrain_collision_manager.h"

typedef struct FollowerSpriteSpec {
    u16 offset;
    u8 maxForm;
    u8 female;
} FollowerSpriteSpec;

#include "overlay005/pokemon_follower_data.h"

static int PokemonFollower_GraphicsID(Pokemon *mon)
{
    int species = Pokemon_GetValue(mon, MON_DATA_SPECIES, NULL);
    if (species <= SPECIES_NONE || species > NATIONAL_DEX_COUNT) {
        return OBJ_EVENT_GFX_INVISIBLE;
    }

    const FollowerSpriteSpec *sprite = &sFollowerSprites[species];
    int offset = sprite->offset;
    int form = Pokemon_GetValue(mon, MON_DATA_FORM, NULL);

    if (sprite->female) {
        if (Pokemon_GetValue(mon, MON_DATA_GENDER, NULL) == GENDER_FEMALE) {
            offset++;
        }
    } else if (form <= sprite->maxForm) {
        offset += form;
    }

    // Mega forms are battle-only; unsupported forms use the base sprite.
    return (Pokemon_IsShiny(mon) ? OBJ_EVENT_GFX_FOLLOWER_SHINY_BASE : OBJ_EVENT_GFX_FOLLOWER_BASE) + offset;
}

static Pokemon *PokemonFollower_GetLead(FieldSystem *fieldSystem)
{
    Party *party = SaveData_GetParty(fieldSystem->saveData);
    int count = Party_GetCurrentCount(party);

    for (int slot = 0; slot < count; slot++) {
        Pokemon *mon = Party_GetPokemonBySlotIndex(party, slot);
        if (!Pokemon_GetValue(mon, MON_DATA_IS_EGG, NULL)
            && Pokemon_GetValue(mon, MON_DATA_HP, NULL) != 0) {
            return mon;
        }
    }

    return NULL;
}

void PokemonFollower_Remove(FieldSystem *fieldSystem)
{
    if (fieldSystem->mapObjMan != NULL) {
        MapObject *follower = MapObjMan_LocalMapObjByIndex(fieldSystem->mapObjMan, LOCALID_LEAD_MON);
        if (follower != NULL) {
            MapObject_Delete(follower);
        }
    }
}

static BOOL PokemonFollower_CanFollow(FieldSystem *fieldSystem)
{
    if (!fieldSystem->runningFieldMap
        || fieldSystem->mapLoadType != MAP_LOAD_TYPE_OVERWORLD
        || fieldSystem->playerAvatar == NULL
        || PlayerAvatar_GetPlayerState(fieldSystem->playerAvatar) != PLAYER_AVATAR_WALKING
        || MapHeader_IsAmitySquare(fieldSystem->location->mapHeaderID)
        || SystemFlag_CheckHasPartner(SaveData_GetVarsFlags(fieldSystem->saveData))) {
        return FALSE;
    }

    return !MapObject_IsHidden(PlayerAvatar_GetMapObject(fieldSystem->playerAvatar));
}

void PokemonFollower_Update(FieldSystem *fieldSystem)
{
    if (fieldSystem->mapObjMan == NULL
        || !MapObjectMan_IsDrawInitialized(fieldSystem->mapObjMan)) {
        return;
    }

    if (!PokemonFollower_CanFollow(fieldSystem)) {
        PokemonFollower_Remove(fieldSystem);
        return;
    }

    Pokemon *lead = PokemonFollower_GetLead(fieldSystem);
    if (lead == NULL) {
        PokemonFollower_Remove(fieldSystem);
        return;
    }

    MapObject *follower = MapObjMan_LocalMapObjByIndex(fieldSystem->mapObjMan, LOCALID_LEAD_MON);
    if (FieldSystem_IsFollowerCutscene(fieldSystem)) {
        if (follower != NULL) {
            MapObject_SetHidden(follower, TRUE);
        }
        return;
    }

    int graphicsID = PokemonFollower_GraphicsID(lead);
    MapObject *player = PlayerAvatar_GetMapObject(fieldSystem->playerAvatar);
    int x = MapObject_GetX(player);
    int z = MapObject_GetZ(player);

    if (follower != NULL) {
        int dx = MapObject_GetX(follower) - x;
        int dz = MapObject_GetZ(follower) - z;
        // Recreate after teleports, ledges that span multiple tiles, lead
        // changes and map connections. Never walk a straight line through walls.
        if (MapObject_GetGraphicsID(follower) == graphicsID
            && MapObject_GetMapHeaderID(follower) == fieldSystem->location->mapHeaderID
            && dx >= -2 && dx <= 2 && dz >= -2 && dz <= 2) {
            MapObject_SetHidden(follower, FALSE);
            return;
        }
        MapObject_Delete(follower);
    }

    if (graphicsID == OBJ_EVENT_GFX_INVISIBLE) {
        return;
    }

    int dir = MapObject_GetFacingDir(player);
    int back = Direction_GetOpposite(dir);
    int behindX = x + MapObject_GetDxFromDir(back);
    int behindZ = z + MapObject_GetDzFromDir(back);

    // On entering a doorway there may be no space behind the player. Start
    // beneath the player instead and emerge naturally with the next step.
    if (behindX >= 0 && behindZ >= 0
        && !TerrainCollisionManager_CheckCollision(fieldSystem, behindX, behindZ)
        && sub_0206326C(fieldSystem->mapObjMan, behindX, behindZ, FALSE) == NULL) {
        x = behindX;
        z = behindZ;
    }

    ObjectEvent event;
    memset(&event, 0, sizeof(event));
    ObjectEvent_SetLocalID(&event, LOCALID_LEAD_MON);
    ObjectEvent_SetGraphicsID(&event, graphicsID);
    ObjectEvent_SetMovementType(&event, MOVEMENT_TYPE_FOLLOW_PLAYER);
    ObjectEvent_SetInitialDir(&event, dir);
    ObjectEvent_SetMovementRangeX(&event, -1);
    ObjectEvent_SetMovementRangeZ(&event, -1);
    ObjectEvent_SetX(&event, x);
    ObjectEvent_SetZ(&event, z);
    ObjectEvent_SetY(&event, MapObject_GetPosY(player));

    follower = MapObjectMan_AddMapObjectFromHeader(fieldSystem->mapObjMan, &event, fieldSystem->location->mapHeaderID);
    if (follower == NULL) {
        return; // A busy map may have no free object slot.
    }

    // Native Amity Square following already ignores object collision. Also
    // disable interaction so pressing A cannot invoke an unrelated map script.
    MapObject_SetStatusFlagOn(follower, MAP_OBJ_STATUS_18 | MAP_OBJ_STATUS_19);
}

BOOL PokemonFollower_AnimateIdle(MapObject *follower, Billboard *billboard)
{
    if (MapObject_GetLocalID(follower) != LOCALID_LEAD_MON) {
        return FALSE;
    }

    FieldSystem *fieldSystem = MapObject_FieldSystem(follower);
    if (FieldSystem_IsRunningTask(fieldSystem)
        || fieldSystem->processManager->pause
        || MapObject_IsMovementPaused(follower)
        || MapObject_CheckStatus(follower, MAP_OBJ_STATUS_PAUSE_ANIMATION)) {
        return TRUE; // Preserve the exact frame while menus/dialogue are open.
    }
    if (MapObject_IsMoving(follower)) {
        return FALSE; // Keep Platinum's normal walking animation and timing.
    }

    int dir = MapObject_GetFacingDir(follower);
    if (Billboard_GetAnimNum(billboard) != dir) {
        Billboard_SetAnimNum(billboard, dir);
        Billboard_SetAnimFrameNum(billboard, 0);
    }
    Billboard_AdvanceAnim(billboard, FX32_ONE / 4);
    return TRUE;
}
