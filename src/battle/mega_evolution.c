#include "battle/mega_evolution.h"

#include "constants/battle.h"
#include "constants/heap.h"
#include "constants/species.h"
#include "generated/abilities.h"
#include "generated/items.h"
#include "generated/pokemon_types.h"

#include "battle/battle_system.h"
#include "battle/battle_controller_player.h"
#include "battle/common.h"
#include "battle/battle_lib.h"
#include "heap.h"
#include "pokemon.h"

typedef struct {
    u16 species;
    u16 stone;
    u8 form;
    u8 ability;
    u16 weight;
    u8 type1;
    u8 type2;
    SpeciesBaseStats baseStats;
    u16 spriteIndex;
} MegaEvolutionData;

static const MegaEvolutionData sMegaForms[] = {
#include "battle/mega_forms.inc"
};

static const MegaEvolutionData *MegaEvolution_Find(u16 species, u8 form)
{
    for (int i = 0; i < NELEMS(sMegaForms); i++) {
        if (sMegaForms[i].species == species && sMegaForms[i].form == form) {
            return &sMegaForms[i];
        }
    }
    return NULL;
}

BOOL MegaEvolution_SpeciesHasMega(u16 species)
{
    for (int i = 0; i < NELEMS(sMegaForms); i++) {
        if (sMegaForms[i].species == species) {
            return TRUE;
        }
    }
    return FALSE;
}

int MegaEvolution_GetSpriteIndex(u16 species, u8 form)
{
    const MegaEvolutionData *data = MegaEvolution_Find(species, form);
    return data ? data->spriteIndex : -1;
}

u16 MegaEvolution_GetStone(int index)
{
    return index >= 0 && index < NELEMS(sMegaForms) ? sMegaForms[index].stone : ITEM_NONE;
}

void MegaEvolution_ApplySpeciesData(u16 species, u8 form, SpeciesData *speciesData)
{
    const MegaEvolutionData *data = MegaEvolution_Find(species, form);
    if (data) {
        speciesData->baseStats = data->baseStats;
        speciesData->types[0] = data->type1;
        speciesData->types[1] = data->type2;
        speciesData->abilities[0] = data->ability;
        speciesData->abilities[1] = data->ability;
    }
}

u8 MegaEvolution_GetAbility(u16 species, u8 form)
{
    const MegaEvolutionData *data = MegaEvolution_Find(species, form);
    return data ? data->ability : ABILITY_NONE;
}

// A trainer can control two battlers in doubles. Share the limit using the
// party's identity, rather than granting a separate Mega to each battler.
static int MegaOwner(BattleSystem *battleSys, int battler)
{
    for (int i = 0; i < battler; i++) {
        if (BattleSystem_GetParty(battleSys, i) == BattleSystem_GetParty(battleSys, battler)) {
            return i;
        }
    }
    return battler;
}

BOOL MegaEvolution_ItemIsLocked(const BattleMon *mon)
{
    for (int i = 0; i < NELEMS(sMegaForms); i++) {
        if (mon->species == sMegaForms[i].species && mon->heldItem == sMegaForms[i].stone) {
            return TRUE;
        }
    }
    return FALSE;
}

BOOL MegaEvolution_CanUse(BattleSystem *battleSys, BattleContext *battleCtx, int battler)
{
    BattleMon *mon = &battleCtx->battleMons[battler];
    u32 type = BattleSystem_GetBattleType(battleSys);

    // Link/recorded battles need an extended command protocol before enabling
    // the mechanic. Safari, tutorial, and no-ability battles also opt out.
    if (type & (BATTLE_TYPE_LINK | BATTLE_TYPE_SAFARI | BATTLE_TYPE_PAL_PARK | BATTLE_TYPE_NO_ABILITIES)
        || BattleSystem_GetBattleStatusMask(battleSys) & BATTLE_STATUS_RECORDING) {
        return FALSE;
    }
    if (!MegaEvolution_ItemIsLocked(mon) || mon->formNum != 0 || !mon->curHP
        || mon->statusVolatile & VOLATILE_CONDITION_TRANSFORM
        || battleCtx->megaPartyMask[MegaOwner(battleSys, battler)] != 0) {
        return FALSE;
    }
    if (BattleSystem_GetBattlerSide(battleSys, battler) == BATTLER_US) {
        return TRUE;
    }
    return (type & BATTLE_TYPE_TRAINER) != 0;
}

BOOL MegaEvolution_ToggleRequest(BattleSystem *battleSys, BattleContext *battleCtx, int battler)
{
    if (BattleSystem_GetBattlerSide(battleSys, battler) != BATTLER_US
        || !MegaEvolution_CanUse(battleSys, battleCtx, battler)) {
        return FALSE;
    }
    if (battleCtx->megaRequestedMask & (1 << battler)) {
        battleCtx->megaRequestedMask &= ~(1 << battler);
    } else {
        // Only one pending Mega per trainer, including shared-party doubles.
        for (int i = 0; i < BattleSystem_GetMaxBattlers(battleSys); i++) {
            if (MegaOwner(battleSys, i) == MegaOwner(battleSys, battler)) {
                battleCtx->megaRequestedMask &= ~(1 << i);
            }
        }
        battleCtx->megaRequestedMask |= 1 << battler;
    }
    return TRUE;
}

BOOL MegaEvolution_IsPartySlotMega(BattleSystem *battleSys, BattleContext *battleCtx, int battler, int partySlot)
{
    return (battleCtx->megaPartyMask[MegaOwner(battleSys, battler)] & (1 << partySlot)) != 0;
}

u8 MegaEvolution_GetPartyForm(BattleSystem *battleSys, BattleContext *battleCtx, int battler, int partySlot)
{
    return battleCtx->megaPartyForm[MegaOwner(battleSys, battler)][partySlot];
}

void MegaEvolution_RecalculateStats(BattleSystem *battleSys, BattleContext *battleCtx, int battler, int partySlot)
{
    BattleMon *battleMon = &battleCtx->battleMons[battler];
    if (!MegaEvolution_Find(battleMon->species, battleMon->formNum)
        || battleMon->statusVolatile & VOLATILE_CONDITION_TRANSFORM) {
        return;
    }

    // Calculate on a copy: no Mega form, ability, or boosted stats ever enter
    // the persistent party/save. HP, status, PP and stat stages stay intact.
    Pokemon *copy = Pokemon_New(HEAP_ID_BATTLE);
    Pokemon_Copy(BattleSystem_GetPartyPokemon(battleSys, battler, partySlot), copy);
    u8 form = battleMon->formNum;
    Pokemon_SetValue(copy, MON_DATA_FORM, &form);
    Pokemon_CalcStats(copy);
    battleMon->attack = Pokemon_GetValue(copy, MON_DATA_ATK, NULL);
    battleMon->defense = Pokemon_GetValue(copy, MON_DATA_DEF, NULL);
    battleMon->speed = Pokemon_GetValue(copy, MON_DATA_SPEED, NULL);
    battleMon->spAttack = Pokemon_GetValue(copy, MON_DATA_SP_ATK, NULL);
    battleMon->spDefense = Pokemon_GetValue(copy, MON_DATA_SP_DEF, NULL);
    Heap_Free(copy);
}

void MegaEvolution_RestoreOnSwitch(BattleSystem *battleSys, BattleContext *battleCtx, int battler, int partySlot)
{
    u8 form = MegaEvolution_GetPartyForm(battleSys, battleCtx, battler, partySlot);
    const MegaEvolutionData *data = MegaEvolution_Find(battleCtx->battleMons[battler].species, form);
    if (data && MegaEvolution_IsPartySlotMega(battleSys, battleCtx, battler, partySlot)) {
        battleCtx->battleMons[battler].formNum = data->form;
        battleCtx->battleMons[battler].ability = data->ability;
        battleCtx->battleMons[battler].weight = data->weight; // hectograms
        battleCtx->battleMons[battler].type1 = data->type1;
        battleCtx->battleMons[battler].type2 = data->type2;
        MegaEvolution_RecalculateStats(battleSys, battleCtx, battler, partySlot);
    }
}

BOOL MegaEvolution_Try(BattleSystem *battleSys, BattleContext *battleCtx, int battler)
{
    if (battleCtx->battlerActions[battler][BATTLE_ACTION_PICK_COMMAND] != BATTLE_CONTROL_FIGHT
        || !MegaEvolution_CanUse(battleSys, battleCtx, battler)) {
        return FALSE;
    }
    if (BattleSystem_GetBattlerSide(battleSys, battler) == BATTLER_US
        && !(battleCtx->megaRequestedMask & (1 << battler))) {
        return FALSE;
    }

    int slot = battleCtx->selectedPartySlot[battler];
    BattleMon *mon = &battleCtx->battleMons[battler];
    int owner = MegaOwner(battleSys, battler);
    for (int i = 0; i < NELEMS(sMegaForms); i++) {
        if (mon->species == sMegaForms[i].species && mon->heldItem == sMegaForms[i].stone) {
            battleCtx->megaPartyForm[owner][slot] = sMegaForms[i].form;
            break;
        }
    }
    battleCtx->megaPartyMask[owner] |= 1 << slot;
    u8 oldAbility = mon->ability;
    MegaEvolution_RestoreOnSwitch(battleSys, battleCtx, battler, slot);
    if (mon->ability != oldAbility) {
        // A newly acquired ability gets its own activation, even if a previous
        // ability was already announced. Keep these flags after activation so
        // the ordinary after-move checks cannot announce it again.
        mon->weatherAbilityAnnounced = FALSE;
        mon->intimidateAnnounced = FALSE;
        mon->traceAnnounced = FALSE;
        mon->downloadAnnounced = FALSE;
        mon->anticipationAnnounced = FALSE;
        mon->forewarnAnnounced = FALSE;
        mon->friskAnnounced = FALSE;
        mon->moldBreakerAnnounced = FALSE;
        mon->pressureAnnounced = FALSE;
        mon->slowStartAnnounced = FALSE;
        mon->slowStartFinished = FALSE;
        mon->moveEffectsData.slowStartTurnNumber = battleCtx->totalTurns + 1;
        mon->moveEffectsData.truant = battleCtx->totalTurns & 1;
    }
    battleCtx->megaAbilityCheckPending = TRUE;
    battleCtx->msgBattlerTemp = battler;
    return TRUE;
}

int MegaEvolution_TriggerAbility(BattleSystem *battleSys, BattleContext *battleCtx)
{
    if (!battleCtx->megaAbilityCheckPending) {
        return 0;
    }

    // Resume the native checker until every queued ability script completes.
    // The controller calls this after the Mega animation, before another
    // transformation or any action. It also handles weather and Download.
    BattleSystem_SortMonSpeedOrder(battleSys, battleCtx);
    int subscript = BattleSystem_TriggerEffectOnSwitch(battleSys, battleCtx);
    if (!subscript) {
        battleCtx->megaAbilityCheckPending = FALSE;
    }
    return subscript;
}
