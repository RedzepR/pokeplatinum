#include "game_start.h"

#include "constants/charcode.h"
#include "constants/game_options.h"
#include "constants/heap.h"
#include "constants/species.h"
#include "generated/battle_terrains.h"
#include "generated/items.h"
#include "generated/moves.h"
#include "generated/vars_flags.h"

#include "appearance.h"
#include "bag.h"
#include "battle/mega_evolution.h"
#include "berry_patches.h"
#include "field_overworld_state.h"
#include "game_options.h"
#include "heap.h"
#include "location.h"
#include "main.h"
#include "map_header.h"
#include "math_util.h"
#include "overlay_manager.h"
#include "party.h"
#include "play_time_manager.h"
#include "pokemon.h"
#include "record_mixed_rng.h"
#include "save_catchrecords.h"
#include "save_player.h"
#include "savedata.h"
#include "savedata_misc.h"
#include "string_gf.h"
#include "system.h"
#include "system_data.h"
#include "system_flags.h"
#include "system_vars.h"
#include "trainer_info.h"
#include "unk_0206B9D8.h"
#include "vars_flags.h"

#include "constdata/const_020EA10C.h"
#include "constdata/const_020EA11C.h"

static int GameStartRowanIntro_Init(ApplicationManager *appMan, int *state);
static int GameStartRowanIntro_Main(ApplicationManager *appMan, int *state);
static int GameStartRowanIntro_Exit(ApplicationManager *appMan, int *state);
static int GameStartNewSave_Init(ApplicationManager *appMan, int *state);
static int GameStartNewSave_Main(ApplicationManager *appMan, int *state);
static int GameStartNewSave_Exit(ApplicationManager *appMan, int *state);
static int GameStartLoadSave_Init(ApplicationManager *appMan, int *state);
static int GameStartLoadSave_Main(ApplicationManager *appMan, int *state);
static int GameStartLoadSave_Exit(ApplicationManager *appMan, int *state);

static void InitializeNewSave(enum HeapID heapID, SaveData *saveData, BOOL setTrainerID);
static void TryLoadingSave(int unused, SaveData *saveData);
static void StartNewSave(int unused, SaveData *saveData);

extern const ApplicationManagerTemplate gRowanIntroAppTemplate;
static BOOL sMegaTestNewGame;

const ApplicationManagerTemplate gGameStartRowanIntroAppTemplate = {
    .init = GameStartRowanIntro_Init,
    .main = GameStartRowanIntro_Main,
    .exit = GameStartRowanIntro_Exit,
    .overlayID = FS_OVERLAY_ID_NONE,
};

const ApplicationManagerTemplate gGameStartNewSaveAppTemplate = {
    .init = GameStartNewSave_Init,
    .main = GameStartNewSave_Main,
    .exit = GameStartNewSave_Exit,
    .overlayID = FS_OVERLAY_ID_NONE,
};

const ApplicationManagerTemplate gGameStartLoadSaveAppTemplate = {
    .init = GameStartLoadSave_Init,
    .main = GameStartLoadSave_Main,
    .exit = GameStartLoadSave_Exit,
    .overlayID = FS_OVERLAY_ID_NONE,
};

static BOOL GameStartRowanIntro_Init(ApplicationManager *appMan, int *state)
{
    Heap_Create(HEAP_ID_APPLICATION, HEAP_ID_GAME_START, HEAP_SIZE_GAME_START);
    InitRNG();
    return TRUE;
}

static BOOL GameStartRowanIntro_Main(ApplicationManager *appMan, int *state)
{
    SaveData *saveData = ((ApplicationArgs *)ApplicationManager_Args(appMan))->saveData;
    sMegaTestNewGame = (gSystem.heldKeys & PAD_BUTTON_SELECT) != 0;
    StartNewSave(HEAP_ID_GAME_START, saveData);
    return TRUE;
}

static int GameStartRowanIntro_Exit(ApplicationManager *appMan, int *state)
{
    Heap_Destroy(HEAP_ID_GAME_START);
    EnqueueApplication(FS_OVERLAY_ID_NONE, sMegaTestNewGame ? &gGameStartNewSaveAppTemplate : &gRowanIntroAppTemplate);
    return TRUE;
}

static int GameStartNewSave_Init(ApplicationManager *appMan, int *state)
{
    Heap_Create(HEAP_ID_APPLICATION, HEAP_ID_GAME_START, HEAP_SIZE_GAME_START);
    InitRNG();
    return TRUE;
}

static int GameStartNewSave_Main(ApplicationManager *appMan, int *state)
{
    SaveData *saveData = ((ApplicationArgs *)ApplicationManager_Args(appMan))->saveData;
    InitializeNewSave(HEAP_ID_GAME_START, saveData, 1);
    if (sMegaTestNewGame) {
        static const charcode_t playerName[] = { CHAR_M, CHAR_E, CHAR_G, CHAR_A, CHAR_EOS };
        static const charcode_t rivalName[] = { CHAR_B, CHAR_A, CHAR_R, CHAR_R, CHAR_Y, CHAR_EOS };
        TrainerInfo *trainer = SaveData_GetTrainerInfo(saveData);
        TrainerInfo_SetName(trainer, playerName);
        TrainerInfo_SetID(trainer, 0x12345678);
        String *name = String_Init(8, HEAP_ID_GAME_START);
        String_CopyChars(name, rivalName);
        MiscSaveBlock_SetRivalName(SaveData_MiscSaveBlock(saveData), name);
        String_Free(name);

        Pokemon *mon = Pokemon_New(HEAP_ID_GAME_START);
        Pokemon_InitWith(mon, SPECIES_STARAPTOR, 5, 31, TRUE, 0, OTID_SET, TrainerInfo_ID(trainer));
        Pokemon_SetCatchData(mon, trainer, ITEM_POKE_BALL, MapHeader_GetMapLabelTextID(MAP_HEADER_ROUTE_201), TERRAIN_MAX, HEAP_ID_GAME_START);
        u16 stone = ITEM_STARAPTITE;
        Pokemon_SetValue(mon, MON_DATA_HELD_ITEM, &stone);
        Pokemon_SetMoveSlot(mon, MOVE_SUPERPOWER, 0);
        Pokemon_SetMoveSlot(mon, MOVE_GROWL, 1);
        Pokemon_SetMoveSlot(mon, MOVE_WING_ATTACK, 2);
        Pokemon_SetMoveSlot(mon, MOVE_ROOST, 3);
        Party_AddPokemon(SaveData_GetParty(saveData), mon);
        SaveData_UpdateCatchRecords(saveData, mon);
        Heap_Free(mon);
        // The optional Mega fixture provides every supported stone.
        for (int i = 0; (stone = MegaEvolution_GetStone(i)) != ITEM_NONE; i++) {
            if (stone != ITEM_STARAPTITE) {
                Bag_TryAddItem(SaveData_GetBag(saveData), stone, 1, HEAP_ID_GAME_START);
            }
        }
        VarsFlags *vars = SaveData_GetVarsFlags(saveData);
        SystemVars_SetPlayerStarter(vars, SPECIES_STARAPTOR);
        *VarsFlags_GetVarAddress(vars, VAR_MEGA_TEST) = 1;
        *VarsFlags_GetVarAddress(vars, VAR_FOLLOWER_RIVAL_STATE) = 4;
        VarsFlags_SetFlag(vars, FLAG_HIDE_ROUTE_201_PROF_ROWAN);
        VarsFlags_SetFlag(vars, FLAG_HIDE_ROUTE_201_COUNTERPART);
        VarsFlags_SetFlag(vars, FLAG_HIDE_ROUTE_201_BRIEFCASE);
        VarsFlags_ClearFlag(vars, FLAG_HIDE_ROUTE_201_RIVAL);
        Location_Set(FieldOverworldState_GetPlayerLocation(SaveData_GetFieldOverworldState(saveData)),
            MAP_HEADER_ROUTE_201, WARP_ID_NONE, 112, 856, FACE_UP);
    }
    PlayTime_Start(SaveData_GetPlayTime(saveData));
    return TRUE;
}

static int GameStartNewSave_Exit(ApplicationManager *appMan, int *state)
{
    Heap_Destroy(HEAP_ID_GAME_START);
    EnqueueApplication(FS_OVERLAY_ID_NONE, &gFieldSystemNewGameTemplate);
    return TRUE;
}

static int GameStartLoadSave_Init(ApplicationManager *appMan, int *state)
{
    Heap_Create(HEAP_ID_APPLICATION, HEAP_ID_GAME_START, HEAP_SIZE_GAME_START);
    InitRNG();
    return TRUE;
}

static int GameStartLoadSave_Main(ApplicationManager *appMan, int *state)
{
    SaveData *saveData = ((ApplicationArgs *)ApplicationManager_Args(appMan))->saveData;
    SystemData *systemData = SaveData_GetSystemData(saveData);

    TryLoadingSave(HEAP_ID_GAME_START, saveData);
    Options_SetSystemButtonMode(saveData, OPTIONS_BUTTON_MODE_NORMAL);

    if (!SystemData_MatchesCurrentSystem(systemData) || !SystemData_MatchesCurrentRTCOffset(systemData)) {
        GameTime_StartPenalty(SaveData_GetGameTime(saveData));
        SystemData_Init(systemData);
        Party_SetShayminLandForm(SaveData_GetParty(saveData));
    }

    PlayTime_Start(SaveData_GetPlayTime(saveData));
    return TRUE;
}

static int GameStartLoadSave_Exit(ApplicationManager *appMan, int *state)
{
    Heap_Destroy(HEAP_ID_GAME_START);
    EnqueueApplication(FS_OVERLAY_ID_NONE, &gFieldSystemContinueTemplate);
    return TRUE;
}

#include "data/berry_init.h"

static void InitializeNewSave(enum HeapID heapID, SaveData *saveData, BOOL setTrainerID)
{
    u32 rnd;
    BerryPatch *berryPatches;
    TrainerInfo *trainerInfo;
    GameTime *gameTime;
    RecordMixedRNG *rngCollection;

    SystemData_Init(SaveData_GetSystemData(saveData));

    gameTime = SaveData_GetGameTime(saveData);
    GameTime_Clear(gameTime);

    rngCollection = SaveData_GetRecordMixedRNG(saveData);
    RecordMixedRNG_SetEntrySeed(rngCollection, RECORD_MIXED_RNG_PLAYER_OVERRIDE, MTRNG_Next());
    sub_0206C008(saveData);

    trainerInfo = SaveData_GetTrainerInfo(saveData);
    rnd = MTRNG_Next();

    if (setTrainerID) {
        TrainerInfo_SetID(trainerInfo, rnd);
    }

    TrainerInfo_SetAppearance(trainerInfo, Appearance_CalculateFromTrainerInfo(rnd, TrainerInfo_Gender(trainerInfo), 0));

    berryPatches = MiscSaveBlock_GetBerryPatches(saveData);
    BerryPatches_Init(berryPatches, heapID, (const u16 *)sBerryInitTable, NELEMS(sBerryInitTable));
}

static void TryLoadingSave(int unused, SaveData *saveData)
{
    if (!SaveData_Load(saveData)) {
        OS_ResetSystem(RESET_CLEAN);
    }
}

static void StartNewSave(int unused, SaveData *saveData)
{
    SaveData_Clear(saveData);
    InitPlayerStartLocation(saveData);
    TrainerInfo_SetMoney(SaveData_GetTrainerInfo(saveData), 3000);
    SystemFlag_SetBagAcquired(SaveData_GetVarsFlags(saveData));
}
