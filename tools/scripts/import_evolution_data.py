#!/usr/bin/env python3
"""Validate/import editable evolution rules; other Pokémon properties are preserved."""
import argparse
import hashlib
import json
from pathlib import Path

from export_evolution_data import ROOT, reference, validate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('--apply', action='store_true', help='Write validated rules to source data')
    args = parser.parse_args()
    document = json.loads(args.input.read_text())
    validate(document, reference())
    graph = {p['species_key']: [r['target'] for r in p['evolutions']] for p in document['pokemon']}

    def visit(key, ancestors):
        if key in ancestors:
            raise ValueError(f'Evolution cycle: {ancestors + [key]}')
        for target in graph[key]:
            visit(target, ancestors + [key])

    for key in graph:
        visit(key, [])
    changes = []
    for species_id, pokemon in enumerate(document['pokemon'], 1):
        if pokemon['species_id'] != species_id:
            raise ValueError(f'Incorrect species ID for {pokemon["species_key"]}')
        rules = pokemon['evolutions']
        if len({json.dumps(r, sort_keys=True) for r in rules}) != len(rules):
            raise ValueError(f'Duplicate evolution rule for {pokemon["species_key"]}')
        path = ROOT / 'res/pokemon' / pokemon['species_key'][8:].lower() / 'data.json'
        data = json.loads(path.read_text())
        updated = [[r['method']] + ([] if r['parameter'] is None else [r['parameter']]) + [r['target']]
                   for r in rules]
        if updated != data['evolutions']:
            changes.append((path, data, updated))
    print(f'Validated {len(graph)} species; {len(changes)} evolution tables differ.')
    if not args.apply:
        return
    backup = ROOT / 'build/evolution-import-backup'
    manifest = {'input': str(args.input), 'input_sha256': hashlib.sha256(args.input.read_bytes()).hexdigest(),
                'species_count': len(graph), 'rule_count': sum(map(len, graph.values())), 'changes': []}
    for path, data, updated in changes:
        relative = path.relative_to(ROOT)
        saved = backup / relative
        saved.parent.mkdir(parents=True, exist_ok=True)
        if not saved.exists():
            saved.write_bytes(path.read_bytes())
        manifest['changes'].append({'species': relative.parts[-2], 'before': data['evolutions'], 'after': updated})
        data['evolutions'] = updated
        path.write_text(json.dumps(data, indent=4, ensure_ascii=False) + '\n')
    (ROOT / 'exports/evolution-import-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print('Evolution rules applied. Run make rom to rebuild.')


if __name__ == '__main__':
    main()
