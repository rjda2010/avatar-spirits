"""Verify menu, settings, multiplayer errors, and windowed resolutions without touching saves."""
import os, sys, tempfile, time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pygame
import player.progression as progression
import engine.game as game_module
from player.progression import new_character
from multiplayer.networking import room_code

out = Path(sys.argv[1]) if len(sys.argv) > 1 else game_module.ROOT / 'screenshots' / 'display_qa'
out.mkdir(parents=True, exist_ok=True)

with tempfile.TemporaryDirectory(prefix='spirits-display-qa-') as folder:
    root = Path(folder); (root / 'saves').mkdir()
    with patch.object(progression, 'SAVE_DIR', root / 'saves'), patch.object(game_module, 'ROOT', root):
        g = game_module.Game(smoke=True)
        try:
            g.profile = new_character('Wayfarer', 'fire')
            g.roster = [g.profile]
            # 1. Main menu screenshot & check Play/Multiplayer/Chapters buttons exist.
            g.state = 'menu'; g.draw_frame(1/60); pygame.display.flip()
            actions = {a for _, a, ok in g.ui.buttons if ok}
            assert {'play', 'multiplayer', 'character', 'settings', 'exit', 'ferry_start', 'beacon_start', 'lantern_start', 'moon_start'} <= actions, actions
            g.renderer.screenshot(out / '01-menu.png')
            # 2. Settings screen: verify shake + resolution buttons.
            g.action('settings'); g.draw_frame(1/60); pygame.display.flip()
            assert any(a == 'shake' for _, a, _ in g.ui.buttons)
            assert any(a == 'resolution' for _, a, _ in g.ui.buttons)
            assert any(a == 'fullscreen' for _, a, _ in g.ui.buttons)
            g.renderer.screenshot(out / '02-settings.png')
            g.action('shake'); assert g.settings['shake'] == 'full'
            g.action('shake'); assert g.settings['shake'] == 'off'
            g.action('shake'); assert g.settings['shake'] == 'subtle'
            g.action('close')
            # 3. Multiplayer unreachable room error displayed clearly in UI.
            import socket
            probe = socket.socket(); probe.bind(('127.0.0.1', 0)); port = probe.getsockname()[1]; probe.close()
            dead_code, _ = room_code('127.0.0.1', port)
            g.action('multiplayer'); g.code_input = dead_code; g.action('join')
            deadline = time.monotonic() + 4
            while g.state == 'connecting' and time.monotonic() < deadline:
                pygame.event.pump(); g.update(1/60); time.sleep(.02)
            assert g.state == 'multiplayer' and 'niet bereikbaar' in g.net_error, (g.state, g.net_error)
            g.draw_frame(1/60); pygame.display.flip()
            g.renderer.screenshot(out / '03-multiplayer-error.png')
            g.action('back'); assert g.net_error == ''
            # 4. Multiple windowed resolutions & mouse coordinate mapping.
            g.start_solo()
            for w, h in ((1024, 640), (1440, 900), (1600, 900), (1280, 800)):
                g.settings['resolution'] = [w, h]; g.settings['fullscreen'] = False
                g.apply_display()
                assert (g.renderer.w, g.renderer.h) == (g.w, g.h)
                # Center of window maps to center of 1280x800 logical UI.
                cx, cy = g.ui_pos((g.w // 2, g.h // 2))
                assert abs(cx - 640) <= 2 and abs(cy - 400) <= 2, (w, h, cx, cy)
                for _ in range(4):
                    pygame.event.pump(); g.update(1/60); g.draw_frame(1/60); pygame.display.flip()
            g.renderer.screenshot(out / '04-haven-res-ok.png')
            print('display_qa passed across 1024x640, 1440x900, 1600x900, 1280x800.', flush=True)
        finally:
            g.disconnect(); g.audio.stop(); pygame.quit()
