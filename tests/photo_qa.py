import os,sys
sys.path.insert(0,os.path.dirname(os.path.dirname(__file__)))
import pygame
from engine.game import Game
from player.progression import new_character
from world.simulation import Simulation
from config import ROOT

g=Game(smoke=True);g.profile=new_character('Wayfarer','fire');g.sim=Simulation();p=g.sim.add_player('local',g.profile);g.pid='local';g.state='play';g.panel_return='play';g.snapshot=g.sim.snapshot();g.reset_view(p)
try:
    for i in range(40):g.update(1/60)
    ui=g.ui.draw(g,g.snapshot,p)
    path=ROOT/'screenshots'/'Lantern-Haven-8K.png'
    size=g.renderer.capture_8k(g.snapshot,g.camera,g.effects,ui,g.elapsed,path)
    assert size==(7680,4800);print('Native tiled 3D photo:',size,path,flush=True)
finally:g.audio.stop();pygame.quit()
