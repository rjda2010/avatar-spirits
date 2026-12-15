"""Profile the render loop at the benchmark's Haven camera (CPU side), never saving.

Usage: python tests/profile_scene.py [quality]
"""
import cProfile,math,os,pstats,sys
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from unittest.mock import patch
import pygame
from engine.game import Game
from player.progression import new_character
from world.simulation import Simulation
from world.terrain import height

quality=sys.argv[1] if len(sys.argv)>1 else 'high'
with patch.object(Game,'save',lambda self:None):
    g=Game(smoke=True,quality=quality)
    try:
        g.profile=new_character('Bench','fire');g.sim=Simulation();p=g.sim.add_player('local',g.profile)
        for e in g.sim.enemies.values():e['hp']=0;e['respawn']=1e9
        p.update(x=2.,z=1.,y=height(2,1),message_time=0.);g.pid='local';g.state='play';g.panel_return='play'
        g.snapshot=g.sim.snapshot();g.camera.reset(p);g.camera.yaw=math.radians(200);g.camera.pitch=.3
        g.renderer.prepare_world()
        def frames():
            for i in range(90):
                pygame.event.pump();g.camera.update(p,1/60,1.6,12+i/60)
                ui=g.ui.draw(g,g.snapshot,p)
                g.renderer.render({**g.snapshot,'players':[dict(p)]},g.camera,g.effects,ui,12+i/60,1/60,viewer_id='local')
                g.renderer.ctx.finish();pygame.display.flip()
        frames()
        prof=cProfile.Profile();prof.runcall(frames)
        pstats.Stats(prof).sort_stats('tottime').print_stats(18)
    finally:
        g.disconnect();g.audio.stop();pygame.quit()
