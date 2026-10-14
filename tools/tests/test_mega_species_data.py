#!/usr/bin/env python3
"""Exercise the real form loader and public accessor behind summary types."""
from pathlib import Path
import re
import json
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
source = (ROOT / 'src/pokemon.c').read_text()

def function(signature):
    return re.search(re.escape(signature) + r'\n\{.*?\n\}', source, re.S)[0]

code = r'''
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
typedef uint8_t u8;
typedef uint16_t u16;
typedef uint32_t u32;
typedef int BOOL;
#define ALIGN_4
#define GF_ASSERT assert
#define POKEPLATINUM_GENERATED_ENUM
#include "generated/species_data_params.h"
#include "generated/species.h"
#include "generated/abilities.h"
#include "generated/items.h"
#include "generated/pokemon_types.h"
#include "struct_defs/species.h"
enum HeapID { HEAP_ID_SYSTEM };
#define NARC_INDEX_POKETOOL__PERSONAL__PL_PERSONAL 0
static void *Heap_Alloc(enum HeapID heap, size_t size) { return malloc(size); }
static int Pokemon_GetFormNarcIndex(int species, int form) { return species; }
static void NARC_ReadWholeMemberByIndexPair(SpeciesData *data, int narc, int species) {
    memset(data, 0, sizeof(*data));
    if (species == SPECIES_CHARIZARD) {
        data->baseStats = (SpeciesBaseStats){78,84,78,100,109,85};
        data->types[0] = TYPE_FIRE; data->types[1] = TYPE_FLYING;
        data->abilities[0] = data->abilities[1] = ABILITY_BLAZE;
    }
}
'''
mega_source = (ROOT / 'src/battle/mega_evolution.c').read_text()
code += '\n#define TRUE 1\n#define FALSE 0\n#define NELEMS(a) (sizeof(a) / sizeof((a)[0]))\n'
code += re.search(r'typedef struct \{.*?} MegaEvolutionData;', mega_source, re.S)[0]
code += re.search(r'static const MegaEvolutionData sMegaForms\[\] = \{.*?\n};', mega_source, re.S)[0].replace('#include "battle/mega_forms.inc"', (ROOT / 'include/battle/mega_forms.inc').read_text())
for signature in ('static const MegaEvolutionData *MegaEvolution_Find(u16 species, u8 form)', 'BOOL MegaEvolution_SpeciesHasMega(u16 species)', 'int MegaEvolution_GetSpriteIndex(u16 species, u8 form)', 'void MegaEvolution_ApplySpeciesData(u16 species, u8 form, SpeciesData *speciesData)', 'u8 MegaEvolution_GetAbility(u16 species, u8 form)'):
    code += re.search(re.escape(signature) + r'\n\{.*?\n}', mega_source, re.S)[0]
code += function('static void SpeciesData_LoadForm(int monSpecies, int monForm, SpeciesData *speciesData)')
code += function('SpeciesData *SpeciesData_FromMonForm(int monSpecies, int monForm, enum HeapID heapID)')
code += function('u32 SpeciesData_GetValue(SpeciesData *speciesData, enum SpeciesDataParam param)')
code += '\nstatic void SpeciesData_Free(SpeciesData *data) { free(data); }\n'
code += function('u32 SpeciesData_GetFormValue(int monSpecies, int monForm, enum SpeciesDataParam param)')
code += r'''
int main(void) {
    assert(SpeciesData_GetFormValue(SPECIES_CHARIZARD, 0, SPECIES_DATA_TYPE_2) == TYPE_FLYING);
    assert(SpeciesData_GetFormValue(SPECIES_CHARIZARD, 0, SPECIES_DATA_ABILITY_1) == ABILITY_BLAZE);
    assert(SpeciesData_GetFormValue(SPECIES_CHARIZARD, 1, SPECIES_DATA_TYPE_1) == TYPE_FIRE);
    assert(SpeciesData_GetFormValue(SPECIES_CHARIZARD, 1, SPECIES_DATA_TYPE_2) == TYPE_DRAGON);
    assert(SpeciesData_GetFormValue(SPECIES_CHARIZARD, 1, SPECIES_DATA_ABILITY_1) == ABILITY_TOUGH_CLAWS);
    assert(SpeciesData_GetFormValue(SPECIES_CHARIZARD, 1, SPECIES_DATA_BASE_ATK) == 130);
    assert(SpeciesData_GetFormValue(SPECIES_CHARIZARD, 1, SPECIES_DATA_BASE_DEF) == 111);
    assert(SpeciesData_GetFormValue(SPECIES_CHARIZARD, 2, SPECIES_DATA_TYPE_2) == TYPE_FLYING);
    assert(SpeciesData_GetFormValue(SPECIES_CHARIZARD, 2, SPECIES_DATA_ABILITY_2) == ABILITY_DROUGHT);
    assert(SpeciesData_GetFormValue(SPECIES_CHARIZARD, 2, SPECIES_DATA_BASE_SP_ATK) == 159);
    assert(SpeciesData_GetFormValue(SPECIES_CHARIZARD, 2, SPECIES_DATA_BASE_SP_DEF) == 115);
    assert(SpeciesData_GetFormValue(SPECIES_LUCARIO, 1, SPECIES_DATA_ABILITY_1) == ABILITY_ADAPTABILITY);
    assert(SpeciesData_GetFormValue(SPECIES_MANECTRIC, 1, SPECIES_DATA_ABILITY_1) == ABILITY_INTIMIDATE);
    return 0;
}
'''
# Cover every imported form through the public query used by summaries.
checks = []
for row in json.loads((ROOT / 'res/pokemon/mega_forms.json').read_text())['forms']:
    species, form = row['species_key'], row['form']
    base = json.loads((ROOT / 'res/pokemon' / row['species_name'].lower() / 'data.json').read_text())
    assert row['stats']['hp'] == base['base_stats']['hp'], 'Mega evolution must retain max HP'
    checks.append(f'assert(MegaEvolution_SpeciesHasMega({species}));')
    checks.append(f'assert(MegaEvolution_GetSpriteIndex({species}, {form}) == {row["sprite_index"]});')
    checks.append(f'assert(MegaEvolution_GetAbility({species}, {form}) == {row["ability_key"]});')
    for param, value in [('TYPE_1', 'TYPE_' + row['types'][0].upper()), ('TYPE_2', 'TYPE_' + row['types'][-1].upper()), ('ABILITY_1', row['ability_key']), ('ABILITY_2', row['ability_key'])]:
        checks.append(f'assert(SpeciesData_GetFormValue({species}, {form}, SPECIES_DATA_{param}) == {value});')
    for param, stat in [('HP', 'hp'), ('ATK', 'atk'), ('DEF', 'def'), ('SPEED', 'spe'), ('SP_ATK', 'spa'), ('SP_DEF', 'spd')]:
        checks.append(f'assert(SpeciesData_GetFormValue({species}, {form}, SPECIES_DATA_BASE_{param}) == {row["stats"][stat]});')
checks += ['assert(MegaEvolution_GetAbility(SPECIES_RAICHU, 1) == ABILITY_SHEER_FORCE);', 'assert(MegaEvolution_GetAbility(SPECIES_RAICHU, 2) == ABILITY_NO_GUARD);', 'assert(MegaEvolution_GetAbility(SPECIES_GARCHOMP, 1) == ABILITY_TOUGH_CLAWS);', 'assert(MegaEvolution_GetAbility(SPECIES_GARCHOMP, 2) == ABILITY_LEVITATE);', 'assert(MegaEvolution_GetSpriteIndex(SPECIES_CHARIZARD, 0) == -1);']
code = code.replace('    return 0;\n}', '\n'.join(checks) + '\n    return 0;\n}')
with tempfile.TemporaryDirectory(prefix='mega-species-') as work:
    path = Path(work)
    (path / 'test.c').write_text(code)
    subprocess.run(['gcc', '-std=c99', '-O2', '-I', str(ROOT / 'build'), '-I', str(ROOT / 'include'), str(path / 'test.c'), '-o', str(path / 'test')], check=True)
    subprocess.run([str(path / 'test')], check=True)
print('Passed: all catalog forms expose correct summary types, base stats, abilities and appended sprite indexes; unsupported variants are rejected.')
