#!/usr/bin/env python3
"""Headless DeSmuME frontend for manual follower smoke checks (external core required).

Run with --core /path/to/desmume_libretro.so. JSON commands on stdin accept
run (frames), buttons (libretro joypad IDs), screen (PNG path), memory (RAM
dump path), and crop (x, y, width, height; prints a raw-pixel hash).
All emulator save files stay in the temporary output directory.
"""
import argparse
import ctypes as C
import hashlib
import json
from pathlib import Path
import shutil
import struct
import zlib

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--core', type=Path, required=True)
parser.add_argument('--rom', type=Path, default=ROOT / 'build/pokeplatinum.us.nds')
parser.add_argument('--save', type=Path, default=ROOT / 'build/mega-gen1-4/pokeplatinum-mega-gen1-4.dsv')
parser.add_argument('--output', type=Path, default=Path('/tmp/pokeplatinum-follower-smoke'))
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=True)
rom = args.output / 'follower-smoke.nds'
if not rom.exists():
    rom.symlink_to(args.rom.resolve())
save_target = args.output / 'follower-smoke.dsv'
assert save_target.resolve() != args.save.resolve(), 'Use a separate temporary output directory'
shutil.copyfile(args.save, save_target)
lib = C.CDLL(str(args.core.resolve()))
state = {'buttons': set(), 'pixels': b'', 'fmt': 0, 'width': 0, 'height': 0, 'pitch': 0}
directory = str(args.output.resolve()).encode()
options = {'desmume_opengl_mode': b'disabled', 'desmume_num_cores': b'1',
           'desmume_screens_layout': b'top/bottom', 'desmume_firmware_language': b'English',
           'desmume_internal_resolution': b'256x192', 'desmume_load_to_memory': b'enabled'}


class Variable(C.Structure):
    _fields_ = [('key', C.c_char_p), ('value', C.c_char_p)]


@C.CFUNCTYPE(None, C.c_int, C.c_char_p)
def logger(level, message):
    pass


@C.CFUNCTYPE(C.c_bool, C.c_uint, C.c_void_p)
def environment(command, data):
    if command in (9, 30, 31):
        C.cast(data, C.POINTER(C.c_char_p))[0] = directory
        return True
    if command == 27:
        C.cast(data, C.POINTER(C.c_void_p))[0] = C.cast(logger, C.c_void_p).value
        return True
    if command == 10:
        state['fmt'] = C.cast(data, C.POINTER(C.c_int))[0]
        return True
    if command == 3:
        C.cast(data, C.POINTER(C.c_bool))[0] = True
        return True
    if command == 15:
        variable = C.cast(data, C.POINTER(Variable))
        key = variable.contents.key.decode()
        if key in options:
            variable.contents.value = options[key]
            return True
        return False
    if command == 16:
        variables = C.cast(data, C.POINTER(Variable))
        index = 0
        while variables[index].key:
            options.setdefault(variables[index].key.decode(), variables[index].value.split(b'; ', 1)[-1].split(b'|')[0])
            index += 1
        return True
    if command == 17:
        C.cast(data, C.POINTER(C.c_bool))[0] = False
        return True
    if command == 47:
        C.cast(data, C.POINTER(C.c_int))[0] = 1
        return True
    return command in (11, 18, 36)


@C.CFUNCTYPE(None, C.c_void_p, C.c_uint, C.c_uint, C.c_size_t)
def video(data, width, height, pitch):
    if data and data != C.c_void_p(-1).value:
        state.update(pixels=C.string_at(data, pitch * height), width=width, height=height, pitch=pitch)


@C.CFUNCTYPE(None, C.c_int16, C.c_int16)
def audio(left, right):
    pass


@C.CFUNCTYPE(C.c_size_t, C.c_void_p, C.c_size_t)
def batch(data, count):
    return count


@C.CFUNCTYPE(None)
def poll():
    pass


@C.CFUNCTYPE(C.c_int16, C.c_uint, C.c_uint, C.c_uint, C.c_uint)
def inputs(port, device, index, key):
    return int(port == 0 and device == 1 and key in state['buttons'])


for name, callback in [('environment', environment), ('video_refresh', video),
                       ('audio_sample', audio), ('audio_sample_batch', batch),
                       ('input_poll', poll), ('input_state', inputs)]:
    setter = getattr(lib, 'retro_set_' + name)
    setter.argtypes = [type(callback)]
    setter(callback)
lib.retro_init()


class Game(C.Structure):
    _fields_ = [('path', C.c_char_p), ('data', C.c_void_p), ('size', C.c_size_t), ('meta', C.c_char_p)]


payload = C.create_string_buffer(args.rom.read_bytes())
lib.retro_load_game.argtypes = [C.POINTER(Game)]
lib.retro_load_game.restype = C.c_bool
assert lib.retro_load_game(C.byref(Game(str(rom.absolute()).encode(),
                                       C.cast(payload, C.c_void_p), len(payload) - 1, None)))
lib.retro_get_memory_data.argtypes = [C.c_uint]
lib.retro_get_memory_data.restype = C.c_void_p
lib.retro_get_memory_size.argtypes = [C.c_uint]
lib.retro_get_memory_size.restype = C.c_size_t


def run(frames, buttons=()):
    state['buttons'] = set(buttons)
    for _ in range(frames):
        lib.retro_run()
    state['buttons'] = set()


def screenshot(path):
    width, height, pitch = state['width'], state['height'], state['pitch']
    pixels = state['pixels']
    rows = bytearray()
    for y in range(height):
        rows.append(0)
        for x in range(width):
            if state['fmt'] == 1:
                blue, green, red, _ = pixels[y * pitch + x * 4:y * pitch + x * 4 + 4]
                rows.extend((red, green, blue))
            else:
                value = struct.unpack_from('<H', pixels, y * pitch + x * 2)[0]
                if state['fmt'] == 2:
                    rows.extend((((value >> 11) & 31) * 255 // 31, ((value >> 5) & 63) * 255 // 63, (value & 31) * 255 // 31))
                else:
                    rows.extend((((value >> 10) & 31) * 255 // 31, ((value >> 5) & 31) * 255 // 31, (value & 31) * 255 // 31))
    def chunk(key, data):
        return struct.pack('>I', len(data)) + key + data + struct.pack('>I', zlib.crc32(key + data))
    Path(path).write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0))
                           + chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b''))


for frames, buttons in [(400, []), (120, [8]), (1000, []), (180, [8]),
                        (600, []), (8, [3]), (180, []), (8, [8]), (240, [])]:
    run(frames, buttons)
screenshot(args.output / 'field.png')
print('READY', flush=True)
while True:
    try:
        command = json.loads(input())
    except EOFError:
        break
    if 'run' in command:
        run(command['run'], command.get('buttons', []))
    if 'screen' in command:
        screenshot(command['screen'])
    if 'memory' in command:
        size = lib.retro_get_memory_size(2)
        Path(command['memory']).write_bytes(C.string_at(lib.retro_get_memory_data(2), size))
    if 'crop' in command:
        x, y, width, height = command['crop']
        step = 4 if state['fmt'] == 1 else 2
        pixels = b''.join(state['pixels'][row * state['pitch'] + x * step:row * state['pitch'] + (x + width) * step]
                          for row in range(y, y + height))
        print('CROP', hashlib.sha256(pixels).hexdigest(), flush=True)
    print('DONE', flush=True)
