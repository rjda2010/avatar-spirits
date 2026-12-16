"""Rendered check of the Whispering Grove encounter; never writes the user's saves.

Usage: python tests/grove_qa.py [output_dir]
Captures: approach banner, a telegraphed attack, the white-hot dodge window,
a perfect dodge + counterstrike stagger, element hit feedback and the boss bar.
"""
import math,os,sys
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pathlib import Path
from unittest.mock import patch
import pygame
from config import ROOT
from engine.game import Game
from player.progression import new_character
from world.simulation import Simulation
from world.terrain import height
from world.combat import in_perfect_window, imminent_hit

out=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'screenshots'/'grove_qa'
out.mkdir(parents=True,exist_ok=True)
shots=[]

with patch.object(Game,'save',lambda self:None):
    g=Game(smoke=True)
    try:
        g.profile=new_character('Grove check','fire');g.profile['level']=3;g.profile['skills']['offense']=2
        g.sim=Simulation();p=g.sim.add_player('local',g.profile);g.pid='local';g.state='play';g.panel=None;g.panel_return='play'
        guardian=g.sim.enemies['grove']
        for e in g.sim.enemies.values():
            if e['id']!='grove':e['hp']=0;e['respawn']=1e9
        p.update(x=guardian['x']+1.,z=guardian['z']+14.,y=height(guardian['x']+1,guardian['z']+14))
        g.snapshot=g.sim.snapshot();g.reset_view(p);g.camera.yaw=math.pi;g.camera.pitch=.42;g.camera.distance=13.
        def frame(n=1,aim=True):
            for _ in range(n):
                pygame.event.pump()
                if aim:
                    yaw=math.atan2(guardian['x']-p['x'],guardian['z']-p['z'])
                    g.camera.yaw=yaw
                g.update(1/60);g.draw_frame(1/60);pygame.display.flip()
        def shot(name):
            g.renderer.screenshot(out/f'{name}.png');shots.append(name);print('captured',name,flush=True)
        frame(20);shot('01-grove-approach')
        # Walk until the first telegraph is half charged.
        for _ in range(400):
            frame()
            if guardian['state']=='windup' and guardian['timer']<guardian['windup']*.55:break
        assert guardian['state']=='windup',guardian['state']
        shot('02-telegraph-'+guardian['attack_name'].lower())
        for _ in range(120):
            if in_perfect_window(guardian):break
            frame()
        shot('03-dodge-window')
        threatened=imminent_hit(guardian,p)
        g.command('dodge');frame(2)
        print('perfect dodge available:',threatened,'counter:',round(p['counter'],2),flush=True)
        g.command('heavy');frame(14)
        shot('04-counterstrike')
        print('guardian state after counter:',guardian['state'],'hp',round(guardian['hp']),flush=True)
        for _ in range(4):
            g.command('light');frame(12)
        shot('05-fire-hits')
        guardian['hp']=guardian['max_hp']*.52
        g.command('light');frame(40)
        shot('06-phase-two')
    finally:
        g.disconnect();g.audio.stop();pygame.quit()
print('shots:',', '.join(shots))
