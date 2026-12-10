import os,sys,cProfile,pstats,time
sys.path.insert(0,os.path.dirname(os.path.dirname(__file__)))
import pygame
from engine.game import Game
g=Game(smoke=True)
g.state='create'
try:
 g.renderer.prepare_world();g.renderer.ctx.finish();print('static vertices',g.renderer.static_vbo.size//40,'grass',len(g.renderer.grass_instances),flush=True)
 def frames():
  for _ in range(30):
   pygame.event.pump();g.update(1/60);ui=g.ui.draw(g,g.snapshot,None);g.renderer.render(g.snapshot,g.camera,g.effects,ui,g.elapsed,1/60);pygame.display.flip()
 p=cProfile.Profile();p.runcall(frames);pstats.Stats(p).sort_stats('cumulative').print_stats(16)
finally:pygame.quit()
