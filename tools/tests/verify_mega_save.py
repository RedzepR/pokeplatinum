#!/usr/bin/env python3
"""Validate native pre-rival Mega fixtures (raw .sav or DeSmuME .dsv)."""
import argparse
import binascii
import json
from pathlib import Path
import struct

parser = argparse.ArgumentParser()
parser.add_argument('save', type=Path)
parser.add_argument('--all-stones', action='store_true', help='Require every supported Mega stone')
parser.add_argument('--starter', choices=('charizard', 'altaria', 'staraptor'), default='charizard')
args = parser.parse_args()
profiles = {
    'charizard': (6, 116, 66, 135, (337, 53, 403, 355), (24, 24, 14, 14, 16, 17, 15)),
    'altaria': (334, 486, 30, 237, (304, 34, 406, 355), (24, 24, 13, 15, 14, 13, 17)),
    'staraptor': (398, 504, 22, 135, (276, 45, 17, 355), (25, 25, 18, 13, 16, 11, 12)),
}
species, stone, ability, experience, moves, stats = profiles[args.starter]
data = args.save.read_bytes()[:524288]
assert len(data) == 524288, 'Expected a 512 KiB Platinum save'
valid = {}
needle = struct.pack('<I', 0x20060623)
start = 0
while (offset := data.find(needle, start)) >= 0:
    start = offset + 4
    if offset < 12 or offset + 8 > len(data):
        continue
    footer = offset - 12
    counter, block_counter, size, _, block, checksum = struct.unpack_from('<IIIIBxH', data, footer)
    body = footer + 20 - size
    if body < 0 or size < 20 or block > 1:
        continue
    if binascii.crc_hqx(data[body:footer], 0xFFFF) == checksum:
        if block not in valid or counter > valid[block][0]:
            valid[block] = (counter, body)
assert set(valid) == {0, 1}, 'Missing valid game/PC save blocks'
body = valid[0][1]
# Save layout is unchanged. Party at 0x98; Bag at 0x630, key pocket at +660.
assert struct.unpack_from('<II', data, body + 0x98) == (6, 1), 'Expected one starter'
mon = data[body + 0xA0:body + 0xA0 + 236]
pid, flags, checksum = struct.unpack_from('<IHH', mon)
assert pid == 0, 'This fixture uses fixed neutral-nature PID 0'
def decrypt(payload, seed):
    result = bytearray(payload)
    for i in range(0, len(result), 2):
        seed = (seed * 0x41C64E6D + 0x6073) & 0xFFFFFFFF
        value = struct.unpack_from('<H', result, i)[0] ^ (seed >> 16)
        struct.pack_into('<H', result, i, value)
    return result
box = mon[8:136] if flags & 2 else decrypt(mon[8:136], checksum)
assert sum(struct.unpack('<64H', box)) & 0xFFFF == checksum, 'Pokemon checksum mismatch'
assert struct.unpack_from('<I', box, 4)[0] == 0x12345678, 'Starter must belong to the test trainer'
assert any(c not in (0, 255) for c in box[96:104]), 'Missing original trainer name'
assert struct.unpack_from('<HH', box) == (species, stone), 'Unexpected starter or held Mega stone'
assert struct.unpack_from('<I', box, 8)[0] == experience, 'Wrong level-5 species growth experience'
assert box[13] == ability and box[56] >> 3 == 0, 'Mega ability/form must never enter the saved party'
assert struct.unpack_from('<4H', box, 32) == moves, 'Unexpected test moves'
party = mon[136:] if flags & 1 else decrypt(mon[136:], pid)
assert party[4] == 5, 'Starter should be level 5'
assert struct.unpack_from('<7H', party, 6) == stats, 'Expected healthy ordinary starter stats'
items = [struct.unpack_from('<HH', data, body + 0x630 + i * 4) for i in range(165)]
assert (117, 1) in items, 'Missing Charizardite Y in the Items pocket'
if args.all_stones:
    catalog = json.loads((Path(__file__).resolve().parents[2] / 'res/pokemon/mega_forms.json').read_text())
    held = struct.unpack_from('<H', box, 2)[0]
    for row in catalog['forms']:
        assert row['item_id'] == held or (row['item_id'], 1) in items, f"Missing {row['stone']}"
    print(f"Verified all {len(catalog['forms'])} supported Mega stones (one held, others in bag).")
key_items = [struct.unpack_from('<HH', data, body + 0x630 + 660 + i * 4) for i in range(50)]
assert all(item != 114 or count == 0 for item, count in key_items), 'Test save must work without a Mega Ring'
print(f'Verified native game/PC save CRCs, {args.starter} checksum, level 5, equipped Mega stone, bagged Charizardite Y, four moves, base form/stats/ability and no Mega Ring.')
