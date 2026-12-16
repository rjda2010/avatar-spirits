"""Persistence checks only touch temporary saves, never the player's journey."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from player import progression as saves
from player.roster import load_roster_state, save_roster
from world.simulation import Simulation


class StorageTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        directory = patch.object(saves, 'SAVE_DIR', self.root)
        directory.start()
        self.addCleanup(directory.stop)
        self.world = self.root/'world.json'
        self.backup = self.root/'world.json.bak'
        self.character = self.root/'character.json'
        self.profile = saves.new_character('Éva', 'earth')

    def test_only_changes_rotate_and_previous_bytes_are_exact(self):
        self.assertIsNone(saves.load_world())
        first = {'quest': {'seals': ['grove']}, 'opened': [], 'dead': ['grove']}
        original = json.dumps(first).encode('utf-8')
        self.world.write_bytes(original)
        saves.save_world(dict(reversed(list(first.items()))))
        self.assertFalse(self.backup.exists())
        self.assertEqual(self.world.read_bytes(), original)
        second = Simulation(saves.load_world()).persistent()
        saves.save_world(second)
        saves.save_world(second)
        self.assertEqual(self.backup.read_bytes(), original)
        self.assertEqual(saves.load_world(), second)
        saves.save_world(dict(second, day_time=37.5))
        self.assertEqual(json.loads(self.backup.read_bytes()), second)

    def test_corruption_recovery_preserves_primary_and_last_valid_backup(self):
        first = {'quest': {'started': True}, 'opened': ['chest1']}
        saves.save_world(first)
        saves.save_world(dict(first, day_time=3.0))
        good = self.backup.read_bytes()
        for damaged in (b'\xff', b'{', b'[]', b'{}', b'{"opened": [false]}',
                        b'{"quest":{"seals":["grove","grove"]}}', b'{"archive":{"bells":7}}',
                        b'{"quest":{"finished":"yes"}}', b'{"quest":{}, "day_time":1e999}'):
            with self.subTest(damaged=damaged):
                self.world.write_bytes(damaged)
                notices = []
                recovered = saves.load_world(notices.append)
                self.assertEqual(recovered, first)
                self.assertEqual(len(notices), 1)
                self.assertEqual(self.world.read_bytes(), damaged)
                self.assertEqual(self.backup.read_bytes(), good)
        saves.save_world(recovered)
        self.assertEqual(self.backup.read_bytes(), good)
        self.assertEqual(saves.load_world(), first)
        self.assertEqual([p.read_bytes() for p in self.root.glob('world.json.corrupt-*')], [damaged])

    def test_no_usable_backup_cannot_silently_reset_progress(self):
        self.world.write_bytes(b'["broken"]')
        self.backup.write_bytes(b'{"quest":null}')
        self.character.write_bytes(b'{"uid":[]}')
        with self.assertRaisesRegex(ValueError, 'world.json'):
            saves.load_world()
        with self.assertRaisesRegex(ValueError, 'character.json'):
            saves.load_profile()
        self.assertEqual(self.world.read_bytes(), b'["broken"]')
        self.assertEqual(self.backup.read_bytes(), b'{"quest":null}')
        self.assertEqual(self.character.read_bytes(), b'{"uid":[]}')

    def test_failed_install_keeps_a_complete_primary_and_cleans_temps(self):
        saves.save_world({'opened': ['chest1']})
        previous = self.world.read_bytes()
        replace = os.replace
        def fail_primary(source, target):
            if target == self.world:
                raise PermissionError('file locked')
            replace(source, target)
        with patch('player.storage.os.replace', side_effect=fail_primary), self.assertRaises(PermissionError):
            saves.save_world({'opened': ['chest2']})
        self.assertEqual(self.world.read_bytes(), previous)
        self.assertEqual(self.backup.read_bytes(), previous)
        self.assertFalse(list(self.root.glob('*.tmp')))

    def test_damaged_source_is_untouched_if_preservation_fails(self):
        self.world.write_bytes(b'bad bytes')
        self.backup.write_bytes(b'{"opened":[]}')
        recovered = saves.load_world()
        with patch('player.storage.os.fsync', side_effect=OSError('disk full')), self.assertRaises(OSError):
            saves.save_world(recovered)
        self.assertEqual(self.world.read_bytes(), b'bad bytes')
        self.assertEqual(self.backup.read_bytes(), b'{"opened":[]}')
        self.assertFalse(list(self.root.glob('*.tmp')))

    def test_invalid_new_data_cannot_displace_a_valid_save(self):
        saves.save_world({'opened': []})
        saves.save_profile(self.profile)
        with self.assertRaises(ValueError):
            saves.save_world({'opened': 'chest1'})
        with self.assertRaises(ValueError):
            saves.save_world({'opened': [], 'day_time': float('nan')})
        with self.assertRaises(ValueError):
            saves.save_profile(dict(self.profile, level=True))
        self.assertFalse(list(self.root.glob('*.bak')))
        self.assertEqual(saves.load_world(), {'opened': []})
        self.assertEqual(saves.load_profile(), self.profile)

    def test_profile_recovery_prefers_current_roster_to_old_backup(self):
        saves.save_profile(self.profile)
        newer = dict(self.profile, xp=100)
        saves.save_profile(newer)
        self.character.write_bytes(b'{"uid":false}')
        notices = []
        self.assertEqual(saves.load_profile(notices.append), self.profile)
        save_roster([newer], newer)
        self.assertEqual(saves.load_profile(notices.append), newer)
        self.assertEqual(len(notices), 2)
        self.assertEqual(self.character.read_bytes(), b'{"uid":false}')
        saves.save_profile(newer)
        self.assertEqual(json.loads((self.root/'character.json.bak').read_bytes()), self.profile)
        self.assertEqual(saves.load_profile(), newer)

    def test_roster_backup_preserves_other_slots_and_reports_recovery(self):
        other = saves.new_character('Kai', 'water')
        roster = [self.profile, other]
        save_roster(roster, other)
        save_roster(roster, self.profile)
        path = self.root/'characters.json'
        path.write_bytes(b'null')
        notices = []
        restored, active = load_roster_state(self.profile, notices.append)
        self.assertEqual((restored, active), (roster, self.profile))
        self.assertEqual(len(notices), 1)
        self.assertEqual(path.read_bytes(), b'null')

    def test_legacy_profile_receives_safe_defaults(self):
        legacy = self.profile.copy()
        for key in ('side_done', 'side_active', 'trim'):
            del legacy[key]
        self.character.write_text(json.dumps(legacy, ensure_ascii=False), encoding='utf-8-sig')
        self.assertEqual(saves.load_profile(), self.profile)

    def test_intentionally_removed_world_does_not_reload_backup(self):
        self.backup.write_bytes(b'{"opened":["chest1"]}')
        self.assertIsNone(saves.load_world())
