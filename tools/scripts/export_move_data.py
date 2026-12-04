#!/usr/bin/env python3
"""Export editable moves and implementation references; never modify ROM data."""
import argparse
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FLAG_COLUMNS = {
    'FLAG_CONTACT': 'MOVE_FLAG_MAKES_CONTACT',
    'FLAG_CAN_PROTECT': 'MOVE_FLAG_CAN_PROTECT',
    'FLAG_CAN_MAGIC_COAT': 'MOVE_FLAG_CAN_MAGIC_COAT',
    'FLAG_CAN_SNATCH': 'MOVE_FLAG_CAN_SNATCH',
    'FLAG_CAN_MIRROR_MOVE': 'MOVE_FLAG_CAN_MIRROR_MOVE',
    'FLAG_TRIGGERS_KINGS_ROCK': 'MOVE_FLAG_TRIGGERS_KINGS_ROCK',
    'FLAG_HIDES_HP_GAUGES': 'MOVE_FLAG_HIDES_HP_GAUGES',
    'FLAG_HIDES_SHADOWS': 'MOVE_FLAG_HIDES_SHADOWS',
}
FIELDS = [
    'move_id', 'move_key', 'name', 'type', 'category', 'power', 'accuracy',
    'pp', 'priority', 'effect', 'effect_chance', 'target', *FLAG_COLUMNS,
    'is_sound', 'is_punch', 'is_bite', 'is_pulse', 'is_slicing',
    'description', 'contest_effect', 'contest_type', 'battle_script_template',
    'animation_template', 'custom_effect_notes',
]


def keys(filename, prefix):
    return [s.strip().split(' = ', 1)[0] for s in (ROOT / 'generated' / filename).read_text().splitlines()
            if s.strip().startswith(prefix)]


def write_csv(path, fields, rows):
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def export(destination):
    destination.mkdir(parents=True, exist_ok=True)
    source = (ROOT / 'src/battle/battle_lib.c').read_text()
    def array(name):
        match = re.search(r'\b' + name + r'\[\]\s*=\s*\{(.*?)\};', source, re.S)
        if match is None:
            raise ValueError(f'Cannot locate {name}')
        return set(re.findall(r'\bMOVE_[A-Z0-9_]+', match[1]))
    def cases(start, end):
        section = source.split(start, 1)[1].split(end, 1)[0]
        return set(re.findall(r'case (MOVE_[A-Z0-9_]+):', section))
    groups = {
        'is_sound': array('sSoundMoves'),
        'is_punch': array('sPunchingMoves'),
        'is_bite': cases('ability == ABILITY_STRONG_JAW', 'ability == ABILITY_SHEER_FORCE'),
        'is_pulse': cases('ability == ABILITY_MEGA_LAUNCHER', 'ability == ABILITY_STRONG_JAW'),
        'is_slicing': cases('static u16 BoostSharpnessMovePower', 'static u16 BoostSandForceMovePower'),
    }
    rows = []
    for move_id, key in enumerate(keys('moves.txt', 'MOVE_')):
        directory = ROOT / 'res/moves' / key.removeprefix('MOVE_').lower()
        data = json.loads((directory / 'data.json').read_text())
        row = dict(zip(FIELDS, [''] * len(FIELDS)))
        row.update(move_id=move_id, move_key=key, name=data['name'],
                   type=data['type'], category=data['class'], power=data['power'],
                   accuracy=data['accuracy'], pp=data['pp'], priority=data['priority'],
                   effect=data['effect']['type'], effect_chance=data['effect']['chance'],
                   target=data['range'],
                   description=''.join(data['description']).replace('\n', '\\n'),
                   contest_effect=data['contest']['effect'], contest_type=data['contest']['type'],
                   battle_script_template=key, animation_template=key)
        row.update({column: int(flag in data['flags']) for column, flag in FLAG_COLUMNS.items()})
        row.update({field: int(key in members) for field, members in groups.items()})
        rows.append(row)
    write_csv(destination / 'moves.csv', FIELDS, rows)

    effects = []
    for index, key in enumerate(keys('move_battle_effects.txt', 'BATTLE_EFFECT_')):
        effects.append(dict(effect_id=index, effect=key,
                            summary=key.removeprefix('BATTLE_EFFECT_').replace('_', ' ').capitalize(),
                            example_moves='|'.join(r['name'] for r in rows if r['effect'] == key),
                            script=f'res/battle/scripts/effects/effect_script_{index:04d}.s'))
    write_csv(destination / 'move-effects.csv', list(effects[0]), effects)
    meanings = [
        'Makes contact; used by contact abilities including Tough Claws.',
        'Can be blocked by Protect and Detect.',
        'Can be reflected by Magic Coat and Magic Bounce.',
        'Can be stolen by Snatch.',
        'Can be copied by Mirror Move.',
        "Eligible for the held-item King's Rock flinch effect.",
        'Hides HP gauges during the move animation.',
        'Hides shadows during the move animation.',
    ]
    flag_names = {flag: column for column, flag in FLAG_COLUMNS.items()}
    flags = [dict(column=flag_names[key], flag=key, meaning=meaning) for key, meaning in
             zip(keys('move_flags.txt', 'MOVE_FLAG_'), meanings, strict=True)]
    write_csv(destination / 'move-flags.csv', ['column', 'flag', 'meaning'], flags)

    by_key = {r['move_key']: r for r in rows}
    templates = []
    def example(base, **changes):
        row = dict(by_key[base])
        row.update(move_id='', **changes)
        templates.append(row)
    example('MOVE_U_TURN', move_key='MOVE_VOLT_SWITCH', name='Volt Switch',
            type='TYPE_ELECTRIC', category='CLASS_SPECIAL',
            FLAG_CONTACT=0,
            animation_template='MOVE_THUNDERBOLT',
            description='After attacking, the user switches out.',
            custom_effect_notes='Reuse U-turn switching behavior, with Electric special damage.')
    example('MOVE_PSYCHIC', move_key='MOVE_MOONBLAST', name='Moonblast',
            type='TYPE_FAIRY', power=95, pp=15, effect='BATTLE_EFFECT_LOWER_SP_ATK_HIT',
            effect_chance=30, animation_template='MOVE_AURA_SPHERE',
            description="May lower the target's Sp. Atk.",
            custom_effect_notes='Existing effect; 30% chance to lower target Sp. Atk one stage.')
    example('MOVE_AIR_SLASH', move_key='MOVE_HURRICANE', name='Hurricane',
            power=110, accuracy=70, pp=10, effect='BATTLE_EFFECT_HURRICANE',
            effect_chance=30, is_slicing=0, battle_script_template='MOVE_THUNDER',
            animation_template='MOVE_GUST', description='May confuse the target.',
            custom_effect_notes='NEW EFFECT REQUIRED: 30% confusion; bypass accuracy checks in active rain; '
            '50% accuracy in active harsh sunlight; can hit Fly/Bounce targets. '
            'Respect weather suppression. Do not reuse Thunder paralysis. No implementation yet.')
    write_csv(destination / 'moves-new-template.csv', FIELDS, templates)
    reference = {
        'instructions': [
            'Edit moves.csv; it contains all existing move slots, including protected placeholder MOVE_NONE (0).',
            'Keep existing move_id and move_key unchanged. Do not remove existing rows.',
            'Append new moves with a unique MOVE_ key and blank move_id. IDs will be assigned during import.',
            'moves-new-template.csv contains three EXAMPLES ONLY. Copy wanted rows into moves.csv.',
            'Nothing exported here changes the game. Return the edited CSV for review, implementation and import.',
            'Use canonical keys from the allowed_values lists and reference CSVs. Preserve UTF-8 encoding.',
            'Effect reference summaries are names, not exhaustive specifications. Some effects also use move-specific code.',
            'New effects are allowed: describe exact behavior in custom_effect_notes; an unknown effect key requires new battle code/scripts.',
            'New move integration also needs IDs, text, battle scripts, animation and relevant engine tables updated.',
            'Animations in the template are temporary existing animations, not custom artwork.',
            'Learnsets are separate and will not change automatically.',
        ],
        'columns': {
            'effect': 'Canonical effect key. See move-effects.csv; describe new mechanics in custom_effect_notes.',
            'effect_chance': 'Secondary effect percentage, 0-100; effect-specific. Zero often means unused, not guaranteed.',
            **{column: f'0 = disabled, 1 = enabled. Maps to {flag}; see move-flags.csv.'
               for column, flag in FLAG_COLUMNS.items()},
            'is_sound': '0 or 1; Soundproof classification.',
            'is_punch': '0 or 1; Iron Fist classification.',
            'is_bite': '0 or 1; Strong Jaw classification.',
            'is_pulse': '0 or 1; Mega Launcher classification.',
            'is_slicing': '0 or 1; Sharpness classification.',
            'classification_note': 'These five classifications live in engine move lists, not the native flags byte; import must update those lists.',
            'accuracy': 'Percentage; 0 is used for moves without a normal accuracy check. Effects can override accuracy.',
            'power': 'Base power; 0 is also used by status and special-damage effects. Effect determines behavior.',
            'priority': 'Signed move priority; keep within -128 to 127.',
            'description': 'Literal \\n sequences represent line breaks; text will need checking for in-game fit.',
            'battle_script_template': 'Existing move whose battle script is copied; existing rows use their own scripts.',
            'animation_template': 'Existing move whose animation is copied; existing rows use their own animations.',
            'custom_effect_notes': 'Plain-language implementation requests, including exceptions and interactions.',
        },
        'allowed_values': {
            'type': keys('pokemon_types.txt', 'TYPE_'),
            'category': keys('move_classes.txt', 'CLASS_'),
            'target': keys('move_ranges.txt', 'RANGE_'),
            'contest_effect': keys('move_contest_effects.txt', 'CONTEST_EFFECT_'),
            'contest_type': keys('pokemon_contest_types.txt', 'CONTEST_TYPE_'),
        },
        'counts': {'existing_move_slots': len(rows), 'effects': len(effects), 'native_flags': len(flags)},
    }
    (destination / 'move-editing-reference.json').write_text(
        json.dumps(reference, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(reference['counts']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, default=ROOT / 'exports')
    export(parser.parse_args().output_dir)
