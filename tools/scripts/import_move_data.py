#!/usr/bin/env python3
"""Import the approved move sheet, retaining existing IDs and recording backups."""
import csv
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'exports/Red Platinum - Tabellenblatt2.tsv'
BACKUP = ROOT / 'build/move-import-backup'


def write(path, text):
    path = ROOT / path
    relative = path.relative_to(ROOT)
    backup = BACKUP / relative
    if path.exists() and not backup.exists():
        backup.parent.mkdir(parents=True, exist_ok=True)
        backup.write_bytes(path.read_bytes())
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def main():
    with SOURCE.open(newline='', encoding='utf-8-sig') as stream:
        reader = csv.DictReader(stream, delimiter='\t')
        fields = reader.fieldnames
        rows = list(reader)
    assert len(rows) == 519
    # Spreadsheet sorting must never renumber existing moves.
    reviewed = list(csv.DictReader((ROOT / 'exports/moves-reviewed.tsv').open(newline=''), delimiter='\t'))
    planned = {row['move_key']: index for index, row in enumerate(reviewed)}
    rows.sort(key=lambda row: int(row['move_id']) if row['move_id'] else planned[row['move_key']])
    old = (ROOT / 'generated/moves.txt').read_text().splitlines()
    existing = [key for key in old if key.startswith('MOVE_')]
    new = [row for row in rows if not row['move_id']]
    if len(existing) == 468:
        existing += [row['move_key'] for row in new]
    assert len(existing) == len(rows) and len(set(existing)) == len(rows)
    assert existing == [row['move_key'] for row in rows]
    write('generated/moves.txt', '\n'.join(existing + ['MAX_MOVES']) + '\n')
    effects = (ROOT / 'generated/move_battle_effects.txt').read_text().splitlines()
    custom = json.loads((ROOT / 'exports/moves-custom-effects.json').read_text())
    for key in custom:
        if key not in effects:
            effects.append(key)
    write('generated/move_battle_effects.txt', '\n'.join(effects) + '\n')

    widths = json.loads((ROOT / 'res/fonts/font_system.json').read_text())['glyphWidths']
    chars = {}
    for line in (ROOT / 'tools/msgenc/charmap.txt').read_text().splitlines():
        if re.match(r'^[0-9A-F]{4}=', line):
            number, char = line.split('=', 1)
            if len(char) == 1:
                chars[char] = int(number, 16)

    def width(text):
        return sum(widths[chars[c] - 1] for c in text)

    def wrap(text):
        lines = ['']
        for word in text.split():
            candidate = (lines[-1] + ' ' + word).strip()
            if width(candidate) <= 120:
                lines[-1] = candidate
            else:
                lines.append(word)
        assert len(lines) <= 5, text
        return '\\n'.join(lines)

    flags = {
        'FLAG_CONTACT':'MOVE_FLAG_MAKES_CONTACT', 'FLAG_CAN_PROTECT':'MOVE_FLAG_CAN_PROTECT',
        'FLAG_CAN_MAGIC_COAT':'MOVE_FLAG_CAN_MAGIC_COAT', 'FLAG_CAN_SNATCH':'MOVE_FLAG_CAN_SNATCH',
        'FLAG_CAN_MIRROR_MOVE':'MOVE_FLAG_CAN_MIRROR_MOVE', 'FLAG_TRIGGERS_KINGS_ROCK':'MOVE_FLAG_TRIGGERS_KINGS_ROCK',
        'FLAG_HIDES_HP_GAUGES':'MOVE_FLAG_HIDES_HP_GAUGES', 'FLAG_HIDES_SHADOWS':'MOVE_FLAG_HIDES_SHADOWS',
    }
    for move_id, row in enumerate(rows):
        assert not row['move_id'] or int(row['move_id']) == move_id
        row['move_id'] = str(move_id)
        text = ' '.join(row['description'].replace('\\n', ' ').split())
        show_priority = text.startswith('Priority ') or row['move_key'] in {
            'MOVE_THUNDER_SHOCK', 'MOVE_TWISTER', 'MOVE_AERIAL_ACE',
            'MOVE_ZIPPY_ZAP', 'MOVE_DRAINING_KISS', 'MOVE_MAGICAL_TORQUE',
        }
        text = re.sub(r'^Priority [+-]\d+\.\s*', '', text)
        # Refresh every nonzero priority description, including newly restored priority.
        if int(row['priority']) and move_id and show_priority:
            text = f"Priority {int(row['priority']):+d}. " + text
        if move_id:
            row['description'] = wrap(text)
        stem = row['move_key'].removeprefix('MOVE_').lower()
        data = dict(name=row['name'], description=[line + '\n' for line in row['description'].split('\\n')],
                    **{'class':row['category']}, type=row['type'], power=int(row['power']),
                    accuracy=int(row['accuracy']), pp=int(row['pp']),
                    effect=dict(type=row['effect'], chance=int(row['effect_chance'])),
                    range=row['target'], priority=int(row['priority']),
                    flags=[key for field, key in flags.items() if row[field] == '1'],
                    contest=dict(effect=row['contest_effect'], type=row['contest_type']))
        assert row['effect'] in effects
        write(f'res/moves/{stem}/data.json', json.dumps(data, ensure_ascii=False, indent=4) + '\n')
        if move_id >= 468:
            write(f'res/moves/{stem}/script.s', '#include "macros/btlcmd.inc"\n\n_000:\n    GoToEffectScript\n')
            animation = row['animation_template'].removeprefix('MOVE_').lower()
            write(f'res/moves/{stem}/anim.s', (ROOT / f'res/moves/{animation}/anim.s').read_text())

    # The classification columns are engine lists, not bits in MoveTable.flags.
    path = 'src/battle/battle_lib.c'
    source = (ROOT / path).read_text()
    for field, name in [('is_sound','sSoundMoves'),('is_punch','sPunchingMoves')]:
        body = '\n'.join('    ' + row['move_key'] + ',' for row in rows if row[field]=='1')
        source, count = re.subn(r'(\b' + name + r'\[\]\s*=\s*\{).*?\n};', lambda m:m[1]+'\n'+body+'\n};', source, flags=re.S)
        assert count == 1
    for field, start, end in [
        ('is_pulse','ability == ABILITY_MEGA_LAUNCHER','ability == ABILITY_STRONG_JAW'),
        ('is_bite','ability == ABILITY_STRONG_JAW','ability == ABILITY_SHEER_FORCE'),
        ('is_slicing','static u16 BoostSharpnessMovePower','static u16 BoostSandForceMovePower')]:
        a=source.index(start); b=source.index(end,a)
        section=source[a:b]
        cases='\n'.join('        case '+row['move_key']+':' for row in rows if row[field]=='1')
        section,count=re.subn(r'(\s*case MOVE_\w+:\n)+', '\n'+cases+'\n', section, count=1)
        assert count==1
        source=source[:a]+section+source[b:]
    write(path, source)
    for name, delimiter in [('moves-imported.tsv','\t'),('moves-imported.csv',',')]:
        with (ROOT / 'exports' / name).open('w',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=fields,delimiter=delimiter,lineterminator='\n')
            writer.writeheader();writer.writerows(rows)
    write('exports/moves-import-manifest.json',json.dumps(dict(
        input=str(SOURCE.relative_to(ROOT)),input_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        move_count=len(rows),new_moves={r['move_key']:int(r['move_id']) for r in rows if int(r['move_id'])>=468},
        custom_effects={key:effects.index(key) for key in custom},
        learnsets='Species/move assignments unchanged; encoding expanded separately.',
    ),indent=2)+'\n')
    print('Imported',len(rows),'moves, including',len(new),'new moves.')


if __name__ == '__main__':
    main()
