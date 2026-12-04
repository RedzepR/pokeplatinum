#!/usr/bin/env python3
"""Verify spreadsheet round trips, shared forms and invalid input rejection."""
import csv
import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('movesets', ROOT / 'tools/scripts/level_up_movesets.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class MovesetTests(unittest.TestCase):
    def setUp(self):
        with m.SHEET.open(encoding='utf-8-sig', newline='') as stream:
            self.rows = list(csv.DictReader(stream))

    def check(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'edited.csv'
            with path.open('w', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=m.FIELDS)
                writer.writeheader()
                writer.writerows(self.rows)
            return m.validate(path)

    def test_round_trip_and_coverage(self):
        self.assertEqual(self.check(), [])
        self.assertEqual({int(r['species_id']) for r in self.rows}, set(range(1, 494)))
        manifest = m.read(m.MANIFEST)
        self.assertEqual(len(manifest['rotom']), 6)
        self.assertEqual(len(manifest['giratina']), 2)
        self.assertEqual(sum(k.startswith('wormadam') for k in manifest), 3)

    def test_shared_form_edit(self):
        row = next(r for r in self.rows if r['moveset_key'] == 'rotom')
        row['move_1'] = 'Tackle'
        changes = self.check()
        self.assertEqual(len(changes), 6)
        for _, updated in changes:
            self.assertEqual(m.json.loads(updated)['learnset']['by_level'][0], [1, 'MOVE_TACKLE'])

    def test_invalid_moves_and_missing_rows(self):
        self.rows[0]['move_1'] = 'imaginary move'
        with self.assertRaises(ValueError):
            self.check()
        self.setUp()
        self.rows.pop()
        with self.assertRaises(ValueError):
            self.check()

    def test_partial_pair(self):
        self.rows[0]['level_1'] = ''
        with self.assertRaises(ValueError):
            self.check()


if __name__ == '__main__':
    unittest.main()
