"""Exercise SDL mouse capture and render orbit/collision without writing saves."""
import os,sys,math
from pathlib import Path
from tempfile import TemporaryDirectory
sys.path.insert(0,os.path.dirname(os.path.dirname(__file__)))
from unittest.mock import patch
import pygame
from engine.game import Game
from config import DEFAULT_CONTROLS
from player.progression import new_character,settings
from world.simulation import Simulation
from world.terrain import height
from config import ROOT

capture_dir=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'screenshots'
capture_dir.mkdir(parents=True,exist_ok=True)
g=Game(smoke=True)

def hold(names,frames,focused=True):
    pressed={pygame.key.key_code(name) for name in names}
    class Keys:
        def __getitem__(self,key):return key in pressed
    with patch.object(pygame.key,'get_pressed',return_value=Keys()),patch.object(pygame.key,'get_focused',return_value=focused):
        for _ in range(frames):g.update(1/60)

try:
    g.profile=new_character('Camera check','fire');g.sim=Simulation();p=g.sim.add_player('local',g.profile);g.snapshot=g.sim.snapshot();g.pid='local';g.state='play';g.panel=None;g.reset_view(p)
    g.settings['controls']=DEFAULT_CONTROLS.copy()
    for _ in range(4):pygame.event.pump()
    g.set_orbit(True)
    assert pygame.mouse.get_relative_mode()
    g.camera.yaw=0
    with patch('pygame.event.get',return_value=[]),patch('pygame.mouse.get_rel',return_value=(100,25)):
        g.events()
    assert math.sin(g.camera.yaw)<0 and g.camera.pitch>.24
    lost=pygame.event.Event(pygame.WINDOWFOCUSLOST)
    with patch('pygame.event.get',return_value=[lost]):g.events()
    assert not g.mouse_orbit and not pygame.mouse.get_relative_mode() and pygame.mouse.get_visible()
    g.set_orbit(True);g.panel='pause'
    with patch('pygame.event.get',return_value=[]):g.events()
    assert not g.mouse_orbit
    g.panel=None
    g.camera.reset(p)
    x,z,heading=p['x'],p['z'],p['yaw']
    hold(('right',),45)
    assert (p['x'],p['z'],p['yaw'])==(x,z,heading) and not p['moving']
    assert math.isclose(math.sin(g.camera.yaw),-1.)
    hold(('w',),24)
    assert p['x']<x-2 and math.isclose(p['z'],z,abs_tol=1.e-6)
    assert math.isclose(math.sin(p['yaw']),-1.)
    x,z=p['x'],p['z']
    hold(('d',),18)
    assert p['z']<z-1.6 and math.isclose(p['x'],x,abs_tol=1.e-6)
    x,z=p['x'],p['z']
    hold(('w','d'),18)
    assert math.isclose(math.hypot(p['x']-x,p['z']-z),6.2*.3,abs_tol=1.e-6)
    view=g.camera.yaw
    x,z=p['x'],p['z']
    hold(('w','left'),12)
    assert p['x']<x and p['z']>z and g.camera.yaw!=view
    pitch=g.camera.pitch
    hold(('up',),18)
    assert g.camera.pitch<pitch
    hold(('down',),18)
    assert math.isclose(g.camera.pitch,pitch)
    g.panel='map';view=g.camera.yaw;x,z=p['x'],p['z']
    hold(('left','w'),6)
    g.panel=None
    hold(('left','w'),6,focused=False)
    assert (g.camera.yaw,p['x'],p['z'])==(view,x,z)
    with TemporaryDirectory() as tmp,patch('engine.game.DATA_ROOT',Path(tmp)),patch('player.progression.SAVE_DIR',Path(tmp)/'saves'):
        g.panel='settings'
        g.ui.draw(g,g.snapshot,p)
        rect=next(rect for rect,action,_ in g.ui.buttons if action=='bind:look_left')
        click=pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=1,pos=rect.center)
        remap=pygame.event.Event(pygame.KEYDOWN,key=pygame.K_a,unicode='a',mod=0)
        with patch.object(pygame.event,'get',return_value=[click,remap]):g.events()
        assert settings()['controls']['look_left']=='a' and settings()['controls']['left']=='left'
        g.panel=None;view=g.camera.yaw
        hold(('a',),12)
        assert g.camera.yaw!=view and (p['x'],p['z'])==(x,z)
        view=g.camera.yaw
        hold(('left',),12)
        assert g.camera.yaw==view and math.hypot(p['x']-x,p['z']-z)>1.
        g.settings['controls']=DEFAULT_CONTROLS.copy()
    with patch.object(g,'save'):
        g.sim.start_moon_flight(p);g.update(1/60);g.command('moon_skip');g.update(1/60)
        pilot=g.moon;chase=g.moon_scene.camera;x,y=pilot.x,pilot.y
        hold(('right','up'),18)
        assert pilot.x==x and pilot.y==y and chase.yaw<0 and chase.pitch<0
        forward=chase.target-chase.eye
        assert forward[0]>0 and forward[1]>0 and forward[2]<0
        g.draw_frame(1/60);pygame.display.flip()
        hold(('w','d'),18)
        assert pilot.x>x+1 and pilot.y>y+1
        g.command('moon_leave');g.update(1/60)
        assert g.state=='play'
    for name,x,z,yaw in [('camera-haven',0,2,0),('camera-wall',-6,15,math.pi/2)]:
        p.update(x=x,z=z,y=height(x,z));g.camera.reset(p);g.camera.yaw=yaw;g.snapshot=g.sim.snapshot()
        for i in range(15):
            pygame.event.pump();g.camera.update(p,1/60,1.6,i/60);ui=g.ui.draw(g,g.snapshot,p);g.renderer.render(g.snapshot,g.camera,g.effects,ui,i/60,1/60);pygame.display.flip()
        g.renderer.screenshot(capture_dir/(name+'.png'))
    print('SDL camera checks passed for WASD, simultaneous walking and turning, free look in flight, mouse capture, menus and wall collision.',flush=True)
finally:g.set_orbit(False);g.disconnect();g.audio.stop();pygame.quit()
