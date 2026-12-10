"""Render real gameplay/UI frames; never touches the user's character save."""
import os,sys,time,copy
sys.path.insert(0,os.path.dirname(os.path.dirname(__file__)))
import pygame
from engine.game import Game
from player.progression import new_character
from world.simulation import Simulation
from world.terrain import height
from config import ROOT

g=Game(smoke=True);g.profile=new_character('Wayfarer','fire');g.notice_time=0

def render(name,frames=12):
    timings=[]
    for _ in range(frames):
        start=time.perf_counter();pygame.event.pump();g.update(1/60);p=g.current() if g.state=='play' else None
        ui=g.ui.draw(g,g.snapshot,p);g.renderer.render(g.snapshot,g.camera,g.effects,ui,g.elapsed,1/60);pygame.display.flip();timings.append(time.perf_counter()-start)
    g.renderer.screenshot(ROOT/'screenshots'/f'{name}.png');print(name,round(1/(sum(timings)/len(timings)),1),'render FPS',flush=True)

try:
    render('01-main-menu',45)
    g.state='create';render('02-character-creation')
    g.sim=Simulation();p=g.sim.add_player('local',g.profile);g.pid='local';g.state='play';g.panel_return='play';g.snapshot=g.sim.snapshot();g.reset_view(p)
    render('03-lantern-haven',45)
    g.panel='skills';p['character']['points']=4;render('04-skill-tree')
    g.panel='map';render('05-world-map')
    g.panel='settings';render('06-settings')
    g.panel=None;p.update(x=-61.,z=60.,y=height(-61,60));g.camera.yaw=3.0;g.camera.target[:]=[-61,height(-61,60)+1.35,60];g.sim.command('local',{'type':'input','mx':0,'mz':0,'yaw':3.0});g.sim.command('local',{'type':'heavy'});render('07-guardian-combat',15)
finally:g.disconnect();g.audio.stop();pygame.quit()
