#ifndef POKEPLATINUM_POKEMON_FOLLOWER_H
#define POKEPLATINUM_POKEMON_FOLLOWER_H

#include "field/field_system_decl.h"
#include "billboard.h"
#include "struct_decls/map_object.h"

void PokemonFollower_Update(FieldSystem *fieldSystem);
void PokemonFollower_Remove(FieldSystem *fieldSystem);
BOOL PokemonFollower_AnimateIdle(MapObject *follower, Billboard *billboard);

#endif
