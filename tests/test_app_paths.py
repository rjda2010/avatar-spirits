"""Assets stay in the app, while progress survives moving or replacing it."""
import os
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import config
from engine import game


class AppPathsTests(unittest.TestCase):
    def test_source_keeps_the_existing_save_location(self):
        self.assertEqual(config.ROOT, Path(config.__file__).resolve().parent)
        self.assertEqual(config.DATA_ROOT, config.ROOT)

    def bundled(self, platform, local_app_data=''):
        bundle = Path('temporary bundle') / '_internal'
        with (patch.object(sys, 'platform', platform),
              patch.object(sys, 'frozen', True, create=True),
              patch.object(sys, '_MEIPASS', str(bundle), create=True),
              patch.object(Path, 'home', return_value=Path('home')),
              patch.dict(os.environ, LOCALAPPDATA=local_app_data)):
            paths = runpy.run_path(config.__file__)
        self.assertEqual(paths['ROOT'], bundle)
        return paths['DATA_ROOT']

    def test_mac_uses_application_support(self):
        self.assertEqual(self.bundled('darwin'), Path('home/Library/Application Support/Avatar Spirits'))

    def test_windows_uses_local_app_data(self):
        self.assertEqual(self.bundled('win32', 'Local Data'), Path('Local Data/Avatar Spirits'))
        self.assertEqual(self.bundled('win32'), Path('home/AppData/Local/Avatar Spirits'))

    def test_first_settings_and_screenshots_use_writable_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / 'Avatar Spirits'
            app = game.Game.__new__(game.Game)
            app.settings = {'volume': .5}
            app.renderer = Mock()
            app.snapshot = app.camera = app.effects = app.ui = Mock()
            app.pid, app.elapsed = 'local', 0.
            with patch.object(game, 'DATA_ROOT', data):
                app.capture()
                app.capture_photo()
                self.assertTrue(app.save_settings())
            self.assertTrue((data / 'saves/settings.json').is_file())
            self.assertTrue((data / 'screenshots').is_dir())
            self.assertEqual(app.renderer.screenshot.call_args.args[0].parent, data / 'screenshots')
            self.assertEqual(app.renderer.capture_8k.call_args.args[-1].parent, data / 'screenshots')
