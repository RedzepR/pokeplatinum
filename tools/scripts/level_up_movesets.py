#!/usr/bin/env python3
"""Export or validate/import the editable level-up moveset spreadsheet."""
import argparse
import csv
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
SHEET = ROOT / 'exports/level-up-movesets.csv'
MANIFEST = ROOT / 'exports/level-up-movesets-manifest.json'
LIMIT = int(re.search(r'#define MAX_LEARNSET_ENTRIES\s+(\d+)',
                     (ROOT / 'include/struct_defs/species.h').read_text())[1])
FIELDS = ['national_dex', 'species', 'type', 'evolution_level', 'forms'] + [
    f'move_{i:02d}' for i in range(1, LIMIT + 1)]


def form_label(paths, shared):
    if shared:
        return 'all'
    return ' / '.join('base' if len(Path(p).parts) == 4 else Path(p).parent.name
                      for p in paths)


def read(path):
    return json.loads(path.read_text())


def export():
    from export_evolution_data import reference
    level_methods = {k for k, v in reference()['methods'].items() if v['parameter_kind'] == 'level'}
    rows, manifest = [], {}
    species = (ROOT / 'generated/species.txt').read_text().splitlines()[1:494]
    for number, species_key in enumerate(species, 1):
        stem = species_key[8:].lower()
        base = ROOT / 'res/pokemon' / stem / 'data.json'
        groups = {}
        for path in [base, *sorted(base.parent.glob('forms/*/data.json'))]:
            data = read(path)
            moves = data['learnset']['by_level']
            group = groups.setdefault(json.dumps(moves), [])
            group.append((path, data))
        for group in groups.values():
            path, data = group[0]
            key = stem if path == base else stem + '/' + path.parent.name
            manifest[key] = [str(p.relative_to(ROOT)) for p, _ in group]
            forms = form_label(manifest[key], len(groups) == 1)
            name = read(base).get('pokedex_data', {}).get('en', {}).get('name', stem.replace('_', ' ').title())
            types = list(dict.fromkeys('/'.join(dict.fromkeys(t[5:].title() for t in d['types'])) for _, d in group))
            evolutions = read(base)['evolutions']
            levels = sorted({r[1] for r in evolutions if r[0] in level_methods})
            evolution = ' / '.join(map(str, levels))
            if any(r[0] not in level_methods for r in evolutions):
                evolution += ('; ' if evolution else '') + 'non-level method'
            row = dict(zip(FIELDS[:5], [number, name, ' | '.join(types), evolution or 'none', forms]))
            moves = data['learnset']['by_level']
            if len(moves) > LIMIT:
                raise ValueError(f'{key}: exceeds engine limit of {LIMIT}')
            for i, (level, move) in enumerate(moves, 1):
                row[f'move_{i:02d}'] = f"{level} {move.removeprefix('MOVE_').replace('_', ' ').title()}"
            rows.append(row)
    SHEET.parent.mkdir(exist_ok=True)
    with SHEET.open('w', newline='', encoding='utf-8-sig') as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    MANIFEST.write_text(json.dumps(manifest, indent=2) + '\n')
    print(f'Exported {len(rows)} movesets covering {sum(map(len, manifest.values()))} source tables to {SHEET}')


def validate(path):
    manifest = read(MANIFEST)
    allowed = {m for m in (ROOT / 'generated/moves.txt').read_text().splitlines()
               if m.startswith('MOVE_') and m not in ('MOVE_NONE', 'MOVE_STRUGGLE')}
    with path.open(newline='', encoding='utf-8-sig') as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != FIELDS:
            raise ValueError('Keep the original CSV column headers and order')
        rows = list(reader)
    species = (ROOT / 'generated/species.txt').read_text().splitlines()[1:494]
    identities = {}
    for key, paths in manifest.items():
        stem = key.split('/')[0]
        number = str(species.index('SPECIES_' + stem.upper()) + 1)
        shared = sum(k.split('/')[0] == stem for k in manifest) == 1
        identities[number, form_label(paths, shared)] = key
    seen, changes = set(), []
    for row in rows:
        key = identities.get((row['national_dex'], row['forms']))
        if key is None or key in seen or None in row or any(v is None for v in row.values()):
            raise ValueError(f'Unknown/duplicate moveset or malformed row: {key}')
        seen.add(key)
        moves = []
        for i in range(1, LIMIT + 1):
            cell = row[f'move_{i:02d}'].strip()
            if not cell:
                continue
            entry = re.fullmatch(r'(\d+)\s+(.+)', cell)
            if not entry:
                raise ValueError(f'{key}, slot {i}: use LEVEL MOVE, for example 7 Leech Seed')
            level, move = entry.groups()
            normalized = re.sub(r'[\s-]+', '_', move.upper())
            normalized = normalized if normalized.startswith('MOVE_') else 'MOVE_' + normalized
            if not level.isdigit() or not 1 <= int(level) <= 100 or normalized not in allowed:
                raise ValueError(f'{key}, slot {i}: use level 1–100 and an existing move name/key')
            moves.append([int(level), normalized])
        original = read(ROOT / manifest[key][0])['learnset']['by_level']
        if not moves or (moves != original and (moves != sorted(moves, key=lambda x: x[0]) or len({tuple(m) for m in moves}) != len(moves))):
            raise ValueError(f'{key}: provide moves in ascending level order without duplicate level/move pairs')
        for relative in manifest[key]:
            target = ROOT / relative
            if not target.resolve().is_relative_to((ROOT / 'res/pokemon').resolve()) or target.name != 'data.json':
                raise ValueError(f'Invalid manifest path: {relative}')
            source = target.read_text()
            data = json.loads(source)
            if data['learnset']['by_level'] != moves:
                # Preserve surrounding data and its existing formatting.
                replacement = '"by_level": [\n' + ',\n'.join(
                    f'            [ {level}, "{move}" ]' for level, move in moves) + '\n        ]'
                updated, count = re.subn(r'"by_level"\s*:\s*\[.*?\](?=\s*,\s*"by_tm")',
                                         lambda _: replacement, source, flags=re.S)
                if count != 1 or json.loads(updated)['learnset']['by_level'] != moves:
                    raise ValueError(f'Cannot safely replace learnset: {relative}')
                changes.append((target, updated))
    if seen != set(manifest):
        raise ValueError('Keep every moveset row; some rows are missing')
    return changes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--export', action='store_true')
    action.add_argument('--check', type=Path)
    action.add_argument('--apply', type=Path)
    args = parser.parse_args()
    if args.export:
        export()
    else:
        changes = validate(args.check or args.apply)
        if args.apply:
            for target, updated in changes:
                target.write_text(updated)
        print(f'Valid spreadsheet; {len(changes)} source tables ' + ('updated.' if args.apply else 'would change. No data written.'))


if __name__ == '__main__':
    main()
