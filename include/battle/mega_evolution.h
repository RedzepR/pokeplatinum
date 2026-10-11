#ifndef POKEPLATINUM_MEGA_EVOLUTION_H
#define POKEPLATINUM_MEGA_EVOLUTION_H

#include "battle/battle_context.h"
#include "struct_decls/battle_system.h"
#include "struct_defs/species.h"

BOOL MegaEvolution_ItemIsLocked(const BattleMon *mon);
BOOL MegaEvolution_SpeciesHasMega(u16 species);
u8 MegaEvolution_GetAbility(u16 species, u8 form);
int MegaEvolution_GetSpriteIndex(u16 species, u8 form);
u16 MegaEvolution_GetStone(int index);
void MegaEvolution_ApplySpeciesData(u16 species, u8 form, SpeciesData *speciesData);
u8 MegaEvolution_GetPartyForm(BattleSystem *battleSys, BattleContext *battleCtx, int battler, int partySlot);
BOOL MegaEvolution_CanUse(BattleSystem *battleSys, BattleContext *battleCtx, int battler);
BOOL MegaEvolution_ToggleRequest(BattleSystem *battleSys, BattleContext *battleCtx, int battler);
BOOL MegaEvolution_IsPartySlotMega(BattleSystem *battleSys, BattleContext *battleCtx, int battler, int partySlot);
BOOL MegaEvolution_Try(BattleSystem *battleSys, BattleContext *battleCtx, int battler);
int MegaEvolution_TriggerAbility(BattleSystem *battleSys, BattleContext *battleCtx);
void MegaEvolution_RestoreOnSwitch(BattleSystem *battleSys, BattleContext *battleCtx, int battler, int partySlot);
void MegaEvolution_RecalculateStats(BattleSystem *battleSys, BattleContext *battleCtx, int battler, int partySlot);

#endif
