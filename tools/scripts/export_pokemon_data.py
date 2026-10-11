#!/usr/bin/env python3
"""Export current editable species and Mega properties without changing ROM data."""
import argparse
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
STATS = ('hp', 'attack', 'defense', 'special_attack', 'special_defense', 'speed')
MEGA_STATS = dict(zip(STATS, ('hp', 'atk', 'def', 'spa', 'spd', 'spe')))
ALTERNATE_FORMS = {
    'deoxys': ('attack', 'defense', 'speed'),
    'wormadam': ('sandy', 'trash'),
    'giratina': ('origin',),
    'shaymin': ('sky',),
    'rotom': ('heat', 'wash', 'frost', 'fan', 'mow'),
}


def export():
    species_keys = (ROOT / 'generated/species.txt').read_text().splitlines()
    ability_keys = (ROOT / 'generated/abilities.txt').read_text().splitlines()
    ability_messages = json.loads((ROOT / 'res/text/ability_names.json').read_text())['messages']
    ability_names = {key: ability_messages[i]['en_US'] if i else 'None'
                     for i, key in enumerate(ability_keys)}
    type_names = [line.removeprefix('TYPE_').title()
                  for line in (ROOT / 'generated/pokemon_types.txt').read_text().splitlines()
                  if line.startswith('TYPE_') and line != 'TYPE_MYSTERY' and '=' not in line]
    type_names.insert(9, 'Fairy')
    megas = json.loads((ROOT / 'res/pokemon/mega_forms.json').read_text())['forms']
    entries = []

    def ordinary(species_id, species_key, form_id, path, form_name=None):
        data = json.loads(path.read_text())
        name = species_key.removeprefix('SPECIES_').replace('_', ' ').title()
        display = data.get('pokedex_data', {}).get('en', {}).get('name')
        if display:
            name = display.title().replace("'D", "'d")
        if form_name:
            name += '-' + form_name.title()
        entries.append({
            'id': f'{species_key}:{form_id}',
            'name': name,
            'species_id': species_id,
            'species_key': species_key,
            'form_id': form_id,
            'kind': 'alternate' if form_id else 'base',
            'source': path.relative_to(ROOT).as_posix(),
            'types': list(dict.fromkeys('Fairy' if t == 'TYPE_MYSTERY' else t.removeprefix('TYPE_').title() for t in data['types'])),
            'base_stats': {stat: data['base_stats'][stat] for stat in STATS},
            'abilities': list(dict.fromkeys(ability_names[a] for a in data['abilities'] if a != 'ABILITY_NONE')),
        })

    for species_id in range(1, 494):
        species_key = species_keys[species_id]
        directory = species_key.removeprefix('SPECIES_').lower()
        ordinary(species_id, species_key, 0, ROOT / 'res/pokemon' / directory / 'data.json')
        for form_id, form_name in enumerate(ALTERNATE_FORMS.get(directory, ()), 1):
            ordinary(species_id, species_key, form_id,
                     ROOT / 'res/pokemon' / directory / 'forms' / form_name / 'data.json', form_name)
        for mega in sorted((m for m in megas if m['species'] == species_id), key=lambda m: m['form']):
            entries.append({
                'id': f'{species_key}:{mega["form"]}',
                'name': mega['name'],
                'species_id': species_id,
                'species_key': species_key,
                'form_id': mega['form'],
                'kind': 'mega',
                'source': 'res/pokemon/mega_forms.json',
                'mega_key': mega['key'],
                'mega_stone': mega['stone'],
                'types': mega['types'],
                'base_stats': {stat: mega['stats'][MEGA_STATS[stat]] for stat in STATS},
                'abilities': [ability_names[mega['ability_key']]],
            })

    assert len(entries) == 493 + sum(map(len, ALTERNATE_FORMS.values())) + len(megas)
    assert len({p['id'] for p in entries}) == len(entries)
    assert {p['source'] for p in entries if p['kind'] != 'mega'} == {
        p.relative_to(ROOT).as_posix() for p in (ROOT/'res/pokemon').rglob('data.json')
        if p.parts[-2] not in ('none', 'egg', 'bad_egg')
    }, 'An ordinary species data file is missing from the export'
    for entry in entries:
        assert 1 <= len(entry['types']) <= 2 and set(entry['types']) <= set(type_names)
        assert 1 <= len(entry['abilities']) <= 2
        assert all(1 <= value <= 255 for value in entry['base_stats'].values())
    return {
        'format_version': 1,
        'source_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        'instructions': {
            'editable_fields': ['types', 'base_stats', 'abilities'],
            'identifiers': 'Keep id, species_id, species_key, form_id, kind, source, mega_key and mega_stone unchanged. Names are display labels.',
            'types': 'Use one or two names from allowed_types. A pure type uses one name, e.g. ["Fairy"].',
            'base_stats': 'Base stats are integers from 1 to 255, not the current level-dependent stats shown in a save.',
            'abilities': 'Use one or two names from allowed_abilities for ordinary forms, and exactly one for a Mega. New abilities require implementation.',
            'mega_hp': 'Mega HP must equal its base species HP in the current engine. If changing base HP, update all its Megas to match.',
            'forms': 'Cosmetic forms and ability/item/weather-driven forms share base species data and are not separate editable personal-data entries here. All 12 ordinary forms with their own personal data are included.',
            'apply': 'Return the edited file to apply its changes to source data and rebuild the ROM. Editing this file alone does not change the game.',
        },
        'counts': {'base_species': 493, 'alternate_forms': sum(map(len, ALTERNATE_FORMS.values())), 'mega_forms': len(megas), 'total_entries': len(entries)},
        'allowed_types': type_names,
        'allowed_abilities': list(ability_names.values()),
        'pokemon': entries,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', nargs='?', type=Path, default=ROOT/'exports/pokemon-data.json')
    args = parser.parse_args()
    data = export()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')
    print(f'Exported {data["counts"]["total_entries"]} entries to {args.output}')


if __name__ == '__main__':
    main()
