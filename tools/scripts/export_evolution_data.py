#!/usr/bin/env python3
"""Export editable evolution alternatives without changing Pokémon or ROM data."""
import argparse
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]


def keys(filename, prefix):
    return [s for s in (ROOT / 'generated' / filename).read_text().splitlines()
            if s.startswith(prefix) and re.fullmatch(r'[A-Z0-9_]+', s)]


def reference():
    methods = keys('evolution_methods.txt', 'EVO_')
    descriptions = [
        ('none', 'Disabled rule; normally remove the rule instead.'),
        ('none', 'Level up with friendship at least 220.'),
        ('none', 'Level up with friendship at least 220 during daytime.'),
        ('none', 'Level up with friendship at least 220 at night.'),
        ('level', 'Level up at or above this level.'),
        ('none', 'Trade.'),
        ('item', 'Trade while holding this item; item is consumed.'),
        ('item', 'Use this item from the bag; item is consumed.'),
        ('level', 'Level up at or above this level with Attack greater than Defense.'),
        ('level', 'Level up at or above this level with Attack equal to Defense.'),
        ('level', 'Level up at or above this level with Attack less than Defense.'),
        ('level', 'Level up at or above this level; lower personality branch (Wurmple).'),
        ('level', 'Level up at or above this level; upper personality branch (Wurmple).'),
        ('level', 'Nincada main evolution; paired with the special Shedinja rule.'),
        ('level', 'Special Shedinja extra-party-member rule; use only with its native paired evolution.'),
        ('beauty', 'Level up with Beauty at or above this value.'),
        ('item', 'Use this item on a male Pokémon.'),
        ('item', 'Use this item on a female Pokémon.'),
        ('item', 'Level up holding this item during daytime; item is consumed.'),
        ('item', 'Level up holding this item at night; item is consumed.'),
        ('move', 'Level up while knowing this move.'),
        ('species', 'Level up with this species in the party.'),
        ('level', 'Male Pokémon levels up at or above this level.'),
        ('level', 'Female Pokémon levels up at or above this level.'),
        ('none', 'Level up in a magnetic-field location.'),
        ('none', 'Level up near the Moss Rock.'),
        ('none', 'Level up near the Ice Rock.'),
    ]
    assert len(methods) == len(descriptions), 'Document any newly implemented methods first'
    maximum = int(re.search(r'#define MAX_EVOLUTIONS (\d+)',
                           (ROOT / 'include/struct_defs/species.h').read_text())[1])
    return {
        'max_rules_per_species': maximum,
        'methods': {key: {'parameter_kind': kind, 'description': description}
                    for key, (kind, description) in zip(methods, descriptions)},
        'allowed_items': keys('items.txt', 'ITEM_'),
        'allowed_moves': keys('moves.txt', 'MOVE_'),
        'allowed_species': keys('species.txt', 'SPECIES_')[1:494],
    }


def validate(document, ref):
    entries = document['pokemon']
    assert [p['species_key'] for p in entries] == ref['allowed_species'], 'Keep all 493 species in order'
    for pokemon in entries:
        rules = pokemon['evolutions']
        assert len(rules) <= ref['max_rules_per_species'], pokemon['species_key']
        for rule in rules:
            assert set(rule) == {'method', 'parameter', 'target'}, rule
            assert rule['method'] in ref['methods'], rule
            assert rule['target'] in ref['allowed_species'], rule
            kind = ref['methods'][rule['method']]['parameter_kind']
            value = rule['parameter']
            if kind == 'none':
                assert value is None, rule
            elif kind in ('level', 'beauty'):
                assert type(value) is int and 1 <= value <= (100 if kind == 'level' else 255), rule
            else:
                assert value in ref['allowed_' + {'item': 'items', 'move': 'moves', 'species': 'species'}[kind]], rule


def export():
    ref = reference()
    entries = []
    for species_id, key in enumerate(ref['allowed_species'], 1):
        source = ROOT / 'res/pokemon' / key.removeprefix('SPECIES_').lower() / 'data.json'
        data = json.loads(source.read_text())
        rules = [{'method': r[0], 'parameter': r[1] if len(r) == 3 else None, 'target': r[-1]}
                 for r in data['evolutions']]
        # Verify the export can reproduce every current source rule exactly.
        assert [[r['method']] + ([] if r['parameter'] is None else [r['parameter']]) + [r['target']]
                for r in rules] == data['evolutions']
        entries.append({'species_id': species_id, 'species_key': key,
                        'name': data.get('pokedex_data', {}).get('en', {}).get('name', key.removeprefix('SPECIES_').title()),
                        'evolutions': rules})
    document = {
        'format_version': 1,
        'instructions': {
            'edit': 'Edit each Pokémon evolutions array. Add rules for alternatives (OR), remove rules to disable routes, or use [] for no evolution. Keep species_id and species_key unchanged.',
            'parameters': 'Use null for methods without a parameter, an integer for level/Beauty, or an exact ITEM_, MOVE_, or SPECIES_ key. See evolution-reference.json.',
            'limits': f'Up to {ref["max_rules_per_species"]} rules per species. Rule order matters: the first matching rule for the current trigger wins.',
            'items': 'EVO_USE_ITEM means use from the bag, not hold or trade. EVO_TRADE_WITH_HELD_ITEM still requires trading. These are separate alternatives.',
            'forms': 'All 493 species are included, even those with no evolution. Ordinary forms and Mega forms share their species evolution table. Mega Evolution is a separate battle mechanic, not an evolution rule here.',
            'apply': 'Editing this export does not change the ROM. Return it for validation, import and rebuilding. New evolution methods require code changes.',
        },
        'examples_not_applied': {
            'rhydon_use_protector_OR_level_50': [
                {'method': 'EVO_USE_ITEM', 'parameter': 'ITEM_PROTECTOR', 'target': 'SPECIES_RHYPERIOR'},
                {'method': 'EVO_LEVEL', 'parameter': 50, 'target': 'SPECIES_RHYPERIOR'},
            ],
        },
        'pokemon': entries,
    }
    validate(document, ref)
    destination = ROOT / 'exports/evolution-data.json'
    destination.write_text(json.dumps(document, indent=2, ensure_ascii=False) + '\n')
    (destination.parent / 'evolution-reference.json').write_text(json.dumps(ref, indent=2) + '\n')
    print(f'Exported {len(entries)} species and {sum(len(p["evolutions"]) for p in entries)} rules to {destination}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', type=Path, help='Validate an edited export without importing it')
    args = parser.parse_args()
    if args.check:
        validate(json.loads(args.check.read_text()), reference())
        print('Evolution export is valid; no ROM data changed.')
    else:
        export()
