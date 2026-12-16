"""Uncapped off-screen rendering throughput. Measure frame presentation separately."""
import argparse
import math
from pathlib import Path
import sys
import tempfile
import time
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pygame
from engine import game
from player import progression
from world.terrain import height


def run(g, frames):
    g.window.hide()
    g.profile = progression.new_character('Benchmark','water')
    g.start_solo()
    g.renderer.resize_output((2560,1440))
    p = g.current()
    print(g.renderer.ctx.info['GL_RENDERER'],g.renderer.quality,g.renderer.rw,g.renderer.rh)

    def render():
        pygame.event.pump()
        g.update(1/60)
        g.draw_frame(1/60)

    for name,x,z,day in [('Lantern Haven',0,2,0),('Soravallei',117,134,78),('Mirrorwater',-76,-90,359)]:
        p.update(x=x,z=z,y=height(x,z))
        g.sim.day_time = day
        g.camera.reset(p)
        for _ in range(24):
            render()
        g.renderer.ctx.finish()
        start = time.perf_counter()
        for i in range(frames):
            if name!='Lantern Haven':
                g.camera.yaw=.36*math.sin(i/43.)
                if i==12:
                    g.command('ability')
                if i==39:
                    g.command('heavy')
            render()
            if i%10==9:
                g.renderer.ctx.finish()
        g.renderer.ctx.finish()
        elapsed = time.perf_counter()-start
        assert g.renderer.ctx.error=='GL_NO_ERROR'
        print(f'{name}   {g.renderer.weather.label}   {frames/elapsed:.1f} fps',flush=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--frames',type=int,default=150)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp, patch.object(game,'DATA_ROOT',Path(tmp)), patch.object(progression,'SAVE_DIR',Path(tmp)/'saves'):
        g = game.Game(smoke=True,quality='high')
        try:
            run(g,max(1,args.frames))
        finally:
            g.disconnect()
            g.audio.stop()
            pygame.quit()
