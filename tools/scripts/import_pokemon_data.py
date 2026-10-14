#!/usr/bin/env python3
"""Validate and apply an approved Pokemon export to ordinary and Mega source data."""
import argparse
import json
from pathlib import Path
import re

from export_pokemon_data import ROOT, STATS, MEGA_STATS, export


def read_unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f'Duplicate JSON key: {key}')
        result[key] = value
    return result


def prepare(filename):
    document = json.loads(filename.read_text(), object_pairs_hook=read_unique_object)
    if document.get('format_version') != 1:
        raise ValueError('Expected format_version 1')
    baseline = export()
    expected = {p['id']: p for p in baseline['pokemon']}
    entries = document['pokemon']
    supplied = {p['id']: p for p in entries}
    if len(entries) != len(supplied) or supplied.keys() != expected.keys():
        raise ValueError('Pokemon IDs must be unique and match all current species/forms')
    abilities = (ROOT/'generated/abilities.txt').read_text().splitlines()
    messages = json.loads((ROOT/'res/text/ability_names.json').read_text())['messages']
    ability_keys = {m['en_US'] if i else 'None': abilities[i] for i, m in enumerate(messages)}
    catalog_path = ROOT/'res/pokemon/mega_forms.json'
    catalog = json.loads(catalog_path.read_text())
    megas = {p['key']: p for p in catalog['forms']}
    changes = []
    pending = {}
    for p in entries:
        old = expected[p['id']]
        if p.keys() != old.keys():
            raise ValueError(f'Unexpected/missing fields in {p["id"]}')
        for key in old:
            if key not in ('types', 'base_stats', 'abilities') and p[key] != old[key]:
                raise ValueError(f'Identifier/display metadata changed: {p["id"]} {key}')
        types, stats, names = p['types'], p['base_stats'], p['abilities']
        if not isinstance(types, list) or not 1 <= len(types) <= 2 or len(set(types)) != len(types) or not set(types) <= set(baseline['allowed_types']):
            raise ValueError(f'Invalid types: {p["id"]}')
        if set(stats) != set(STATS) or any(type(v) is not int or not 1 <= v <= 255 for v in stats.values()):
            raise ValueError(f'Invalid stats: {p["id"]}')
        if not isinstance(names, list) or not 1 <= len(names) <= (1 if p['kind'] == 'mega' else 2) or len(set(names)) != len(names) or not set(names) <= ability_keys.keys() or 'None' in names:
            raise ValueError(f'Invalid abilities: {p["id"]}')
        if p['kind'] == 'mega' and stats['hp'] != supplied[p['species_key']+':0']['base_stats']['hp']:
            raise ValueError(f'Mega HP must match base species: {p["id"]}')
        if all(p[key] == old[key] for key in ('types', 'base_stats', 'abilities')):
            continue
        changes.append(p['id'])
        if p['kind'] == 'mega':
            row = megas[p['mega_key']]
            if row['ability'] != names[0]:
                row.setdefault('source_ability', row['ability'])
                row['ability_override_reason'] = 'User-approved balance redesign in exports/pokemon-data-proposed.json'
            row['types'] = types
            row['ability'], row['ability_key'] = names[0], ability_keys[names[0]]
            row['stats'] = {MEGA_STATS[stat]: stats[stat] for stat in STATS}
        else:
            path = ROOT/old['source']
            text = path.read_text()
            match = re.search(r'"base_stats"\s*:\s*\{(.*?)\}', text, re.S)
            block = match[1]
            for stat in STATS:
                block, count = re.subn(r'("'+stat+r'"\s*:\s*)\d+', lambda m: m[1]+str(stats[stat]), block)
                if count != 1:
                    raise ValueError(f'Cannot locate stat {stat} in {path}')
            text = text[:match.start(1)]+block+text[match.end(1):]
            for key, values in [('types', ['TYPE_'+t.upper() for t in types]),
                                ('abilities', [ability_keys[a] for a in names])]:
                if len(values) == 1:
                    values = values * 2
                replacement = '[ '+', '.join(json.dumps(v) for v in values)+' ]'
                text, count = re.subn(r'("'+key+r'"\s*:\s*)\[[^\]]*\]', lambda m: m[1]+replacement, text)
                if count != 1:
                    raise ValueError(f'Cannot locate {key} in {path}')
            before, after = json.loads(path.read_text()), json.loads(text)
            for key in ('base_stats', 'types', 'abilities'):
                before.pop(key)
                after.pop(key)
            if before != after:
                raise ValueError(f'Unrelated data changed in {path}')
            pending[path] = text
    if catalog != json.loads(catalog_path.read_text()):
        pending[catalog_path] = json.dumps(catalog, indent=2, ensure_ascii=False)+'\n'
    return document, changes, pending


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--apply', action='store_true', help='Write validated source changes')
    mode.add_argument('--check', action='store_true', help='Fail if source differs from the input')
    args = parser.parse_args()
    document, changes, pending = prepare(args.input)
    if args.check and changes:
        parser.error(f'{len(changes)} entries differ from source data')
    if args.apply:
        for path, contents in pending.items():
            path.write_text(contents)
    print(f'Validated {len(document["pokemon"])} entries; {len(changes)} changed forms; '
          f'{len(pending)} source files '+('updated.' if args.apply else 'would change.'))


if __name__ == '__main__':
    main()
