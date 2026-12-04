#!/usr/bin/env python3
"""Update only exported move CSV data using Pokemon Showdown's Gen 9 moves.ts."""
import argparse
import csv
import hashlib
import io
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE_URL = 'https://raw.githubusercontent.com/smogon/pokemon-showdown/master/data/moves.ts'
SCALARS = {'power': 'basePower', 'accuracy': 'accuracy', 'pp': 'pp',
           'priority': 'priority', 'type': 'type', 'category': 'category'}
FLAGS = {'FLAG_CONTACT': 'contact', 'FLAG_CAN_PROTECT': 'protect',
         'FLAG_CAN_MAGIC_COAT': 'reflectable', 'FLAG_CAN_SNATCH': 'snatch',
         'FLAG_CAN_MIRROR_MOVE': 'mirror', 'is_sound': 'sound',
         'is_punch': 'punch', 'is_bite': 'bite', 'is_pulse': 'pulse',
         'is_slicing': 'slicing'}
# These requests must be implemented/reviewed during import, not in this tool.
MECHANICS = {
    'MOVE_GROWTH': 'Raise Attack and Sp. Atk one stage each, or two each in active harsh sunlight.',
    'MOVE_TAIL_GLOW': 'Raise Sp. Atk three stages; existing native effect only raises two.',
    'MOVE_RAPID_SPIN': 'Also raise user Speed one stage after a successful hit.',
    'MOVE_KNOCK_OFF': 'Apply 1.5x damage when the target holds an item that this move can remove; preserve Mega Stone protection.',
    'MOVE_TELEPORT': 'Switch the user out in trainer battles with priority -6; retain wild-battle escape behavior.',
    'MOVE_CHATTER': 'Always confuse on a successful hit; remove microphone-recording dependence.',
    'MOVE_HIDDEN_POWER': 'Use fixed base power 60 instead of IV-dependent power; type remains IV-dependent.',
    'MOVE_BEAT_UP': 'Use modern per-participant base power (base Attack / 10 + 5) and modern damage/stat rules.',
    'MOVE_DEFOG': 'Use modern removal of hazards on both sides and terrain, plus applicable target-side screens; lower evasion one stage.',
    'MOVE_TAILWIND': 'Last four turns instead of three.',
    'MOVE_ENCORE': 'Use a fixed three-turn duration.',
    'MOVE_DISABLE': 'Use a fixed four-turn duration.',
    'MOVE_UPROAR': 'Use a fixed three-turn duration.',
    'MOVE_HOWL': 'Raise Attack for the user and adjacent allies.',
    'MOVE_FEINT': 'Can hit even without Protect; remove modern protection effects as applicable.',
    'MOVE_DARK_VOID': 'Only Darkrai can successfully use the move.',
    'MOVE_SHEER_COLD': 'Fail against Ice types; use 20% baseline accuracy for non-Ice users versus 30% for Ice users, plus level difference.',
    'MOVE_TOXIC': 'Bypass accuracy checks when used by a Poison-type Pokemon.',
    'MOVE_WILL_O_WISP': 'Modern burn residual damage is 1/16 max HP; this is a global status rule, not a CSV parameter.',
    'MOVE_GLARE': 'Modern paralysis immunity and speed reduction need global-rule review.',
    'MOVE_MINIMIZE': 'Raise evasion two stages and use modern anti-Minimize move interactions.',
    'MOVE_SKULL_BASH': 'Raise Defense during the charging turn.',
    'MOVE_FUTURE_SIGHT': 'Use modern delayed-damage calculation and type-effectiveness rules.',
    'MOVE_DOOM_DESIRE': 'Use modern delayed-damage calculation and type-effectiveness rules.',
    'MOVE_NATURAL_GIFT': 'Use modern berry-dependent power and type tables.',
    'MOVE_HEALING_WISH': 'Review Gen 9 delayed activation when the incoming Pokemon does not need healing.',
    'MOVE_LUNAR_DANCE': 'Review Gen 9 delayed activation when the incoming Pokemon does not need healing/PP recovery.',
    'MOVE_CURSE': 'Use Ghost typing and preserve the different Ghost/non-Ghost targeting and effects.',
}


def update(csv_path, source_path):
    text = source_path.read_text(encoding='utf-8')
    entries = {}
    for match in re.finditer(r'^\t("?\w+"?): \{\n(.*?)^\t\},', text, re.M | re.S):
        key, body = match[1].strip('"'), match[2]
        number = re.search(r'^\t\tnum: (\d+),', body, re.M)
        if number:
            entries.setdefault(int(number[1]), []).append((key, body))
    original = csv_path.read_text(encoding='utf-8')
    reader = csv.DictReader(io.StringIO(original))
    fields = reader.fieldnames
    rows = list(reader)
    changes = []
    matched = 0
    for row in rows:
        if row['move_key'] == 'MOVE_NONE':
            continue
        candidates = entries.get(int(row['move_id']), []) if row['move_id'] else []
        canonical = re.sub('[^a-z0-9]', '', row['move_key'][5:].lower())
        if len(candidates) > 1:
            candidates = [(k, b) for k, b in candidates if k == canonical]
        if len(candidates) != 1:
            raise ValueError(f'No unambiguous source for {row["move_key"]}; CSV left unchanged')
        source_key, body = candidates[0]
        matched += 1
        old = dict(row)
        for column, prop in SCALARS.items():
            value = re.search(r'^\t\t' + prop + r': (true|-?\d+|"[^"]+"),', body, re.M)
            if value is None:
                raise ValueError(f'Missing {prop} for {source_key}')
            value = value[1].strip('"')
            if column == 'accuracy' and value == 'true':
                value = '0'
            if column == 'type':
                value = 'TYPE_' + value.upper()
            if column == 'category':
                value = 'CLASS_' + value.upper()
            # Native Platinum uses 1 as a dynamic/fixed-damage sentinel. Showdown
            # uses 0 for these same moves; do not turn damage moves into status.
            if column == 'power' and value == '0' and old['power'] == '1':
                continue
            row[column] = value
        flag_match = re.search(r'^\t\tflags: \{(.*?)\},', body, re.M | re.S)
        if flag_match is None:
            raise ValueError(f'Missing flags for {source_key}')
        source_flags = set(re.findall(r'(\w+): 1', flag_match[1]))
        for column, flag in FLAGS.items():
            row[column] = str(int(flag in source_flags))
        secondary = re.search(r'^\t\tsecondar(?:y|ies): [\[{]\n(.*?)^\t\t[\]}],', body, re.M | re.S)
        if secondary:
            chances = re.findall(r'^\t\t\t\s*chance: (\d+),', secondary[1], re.M)
            # Zero means unused for many native scripts, even with guaranteed
            # effects. Do not invent chance semantics for those scripts.
            if chances and len(set(chances)) == 1 and (old['effect_chance'] != '0' or row['move_key'] == 'MOVE_CHATTER'):
                row['effect_chance'] = chances[0]
        if row['move_key'] == 'MOVE_STRING_SHOT':
            row['effect'] = 'BATTLE_EFFECT_SPEED_DOWN_2'
        if row['move_key'] == 'MOVE_SWEET_SCENT':
            row['effect'] = 'BATTLE_EFFECT_EVA_DOWN_2'
        if row['move_key'] in MECHANICS:
            note = 'GEN9 IMPORT REVIEW: ' + MECHANICS[row['move_key']]
            if note not in row['custom_effect_notes']:
                row['custom_effect_notes'] = (row['custom_effect_notes'] + ' ' + note).strip()
        for column in fields:
            if row[column] != old[column]:
                changes.append({'move_id': row['move_id'], 'move_key': row['move_key'],
                                'name': row['name'], 'field': column,
                                'before': old[column], 'after': row[column]})
    backup = csv_path.with_name('moves-pre-gen9.csv')
    if not backup.exists():
        backup.write_text(original, encoding='utf-8')
    with csv_path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    report_path = csv_path.with_name('moves-gen9-changes.csv')
    with report_path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=['move_id', 'move_key', 'name', 'field', 'before', 'after'], lineterminator='\n')
        writer.writeheader()
        writer.writerows(changes)
    metadata = {
        'source': SOURCE_URL,
        'source_sha256': hashlib.sha256(source_path.read_bytes()).hexdigest(),
        'generation': 9,
        'interpretation': 'Latest Gen 9 values including nerfs, not the highest historical values of each field.',
        'matched_moves': matched,
        'changed_moves': len({c['move_key'] for c in changes}),
        'changed_cells': len(changes),
        'scope': 'CSV only; no ROM, move resources, battle code or learnsets modified.',
        'policies': [
            'Moves unavailable in Gen 9 are retained using the latest main-series values stored in the Gen 9 reference.',
            'Native power=1 sentinel is retained for dynamic/fixed-damage effects when the reference uses power=0.',
            'Accuracy=true in the reference becomes native accuracy=0 (no normal accuracy check).',
            'Native animation flags and Kings Rock flag are retained; these are engine-specific.',
            'Contact, Protect, Magic Coat, Snatch, Mirror Move and the five ability classifications follow the source.',
            'Native targets and contest metadata are retained; modern triples/any targeting has no direct Platinum equivalent.',
            'Effect keys remain native except String Shot and Sweet Scent now use their existing two-stage effects.',
            'custom_effect_notes record selected mechanics requiring import review; this is not a complete implementation of Gen 9 battle rules.',
            'Descriptions retain original localized text and should be reviewed when mechanics are implemented.',
            'export_move_data.py exports ROM source data and would overwrite these CSV-only changes if run into the same directory.',
        ],
    }
    csv_path.with_name('moves-gen9-update.json').write_text(json.dumps(metadata, indent=2) + '\n')
    print(json.dumps({k: metadata[k] for k in ('matched_moves', 'changed_moves', 'changed_cells')}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--csv', type=Path, default=ROOT / 'exports/moves.csv')
    parser.add_argument('--source', type=Path, required=True, help='Downloaded Gen 9 Pokemon Showdown data/moves.ts')
    args = parser.parse_args()
    update(args.csv, args.source)
