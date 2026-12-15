"""Repeatable render benchmark from fixed cameras; never writes the user's saves.

Usage: python tests/bench_scenes.py [quality ...] [--out DIR] [--frames N]
Prints average CPU (Python scene build + GL submit) and full frame time
(including glFinish) for each scene, and saves one PNG per scene/preset.
"""
import os, sys, time, math, json, statistics
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from unittest.mock import patch
import pygame
from config import ROOT
from engine.game import Game
from player.progression import new_character
from world.simulation import Simulation
from world.terrain import height

# Same spot, same lens, same clock for every run (before and after).
SCENES = (
    ('haven', (2., 1.), math.radians(200), .30, 10.5),
    ('village', (0., 2.), .14, .24, 9.8),
    ('grove', (-58., 62.), math.radians(225), .26, 11.5),
)


def main():
    args = sys.argv[1:]
    out = ROOT / 'screenshots' / 'bench'
    frames = 90
    if '--out' in args:
        i = args.index('--out'); out = ROOT / args[i + 1] if not os.path.isabs(args[i + 1]) else type(ROOT)(args[i + 1]); del args[i:i + 2]
    if '--frames' in args:
        i = args.index('--frames'); frames = int(args[i + 1]); del args[i:i + 2]
    qualities = args or ['high', 'low']
    out.mkdir(parents=True, exist_ok=True)
    results = {}
    with patch.object(Game, 'save', lambda self: None):
        g = Game(smoke=True, quality=qualities[0])
        try:
            g.audio.set_volume(0) if hasattr(g.audio, 'set_volume') else None
            g.profile = new_character('Bench', 'fire')
            g.sim = Simulation(); p = g.sim.add_player('local', g.profile)
            g.pid = 'local'; g.state = 'play'; g.panel = None; g.panel_return = 'play'
            # Keep the scene static: no spirits drifting through the frame.
            for e in g.sim.enemies.values():
                e['hp'] = 0; e['respawn'] = 1e9
            p['message_time'] = 0.
            g.snapshot = g.sim.snapshot()
            g.renderer.prepare_world(); g.renderer.ctx.finish()
            for quality in qualities:
                g.settings['quality'] = quality; g.apply_quality()
                for name, (x, z), yaw, pitch, dist in SCENES:
                    p.update(x=x, z=z, y=height(x, z), yaw=yaw + math.pi)
                    g.snapshot = g.sim.snapshot()
                    g.camera.reset(p); g.camera.yaw = yaw; g.camera.pitch = pitch; g.camera.distance = dist
                    g.camera.boom_distance = g.camera.clear_distance = dist
                    cpu, full, gpu = [], [], []
                    query = g.renderer.ctx.query(time=True)
                    for i in range(frames + 20):
                        pygame.event.pump()
                        t = 12.0 + i / 60
                        g.camera.update(p, 1 / 60, g.w / g.h, t)
                        ui = g.ui.draw(g, g.snapshot, p)
                        draw = {**g.snapshot, 'players': [dict(p)]}
                        start = time.perf_counter()
                        with query:
                            g.renderer.render(draw, g.camera, g.effects, ui, t, 1 / 60, viewer_id='local')
                        mid = time.perf_counter()
                        g.renderer.ctx.finish()
                        end = time.perf_counter()
                        pygame.display.flip()
                        if i >= 20:
                            cpu.append(mid - start); full.append(end - start); gpu.append(query.elapsed / 1e6)
                    # Fixed-clock still for before/after comparison.
                    g.camera.update(p, 1 / 60, g.w / g.h, 12.0)
                    ui = g.ui.draw(g, g.snapshot, p)
                    g.renderer.render({**g.snapshot, 'players': [dict(p)]}, g.camera, g.effects, ui, 12.0, 1 / 60, viewer_id='local')
                    g.renderer.screenshot(out / f'{name}-{quality}.png')
                    key = f'{name}/{quality}'
                    results[key] = {'cpu_ms': round(statistics.median(cpu) * 1000, 2),
                                    'gpu_ms': round(statistics.median(gpu), 2),
                                    'frame_ms': round(statistics.median(full) * 1000, 2),
                                    'p95_ms': round(sorted(full)[int(len(full) * .95)] * 1000, 2)}
                    print(key, results[key], flush=True)
        finally:
            g.disconnect(); g.audio.stop(); pygame.quit()
    (out / 'results.json').write_text(json.dumps(results, indent=2))


if __name__ == '__main__':
    main()
