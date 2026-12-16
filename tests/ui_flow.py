"""Integration: real SDL events, character creation, skills, save/load and joining."""
import os,sys,tempfile,time,copy
from pathlib import Path
sys.path.insert(0,os.path.dirname(os.path.dirname(__file__)))
import pygame
import player.progression as progression
import engine.game as game_module
from multiplayer.server import RoomServer
from multiplayer.networking import room_code
from player.progression import new_character

with tempfile.TemporaryDirectory(prefix='spirits-ui-qa-') as folder:
    test_root=Path(folder);(test_root/'saves').mkdir();progression.SAVE_DIR=test_root/'saves';game_module.DATA_ROOT=test_root
    g=game_module.Game(smoke=True)
    def draw():g.ui.draw(g,g.snapshot,g.current() if g.state=='play' else None)
    def click(x,y):
        draw();pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=1,pos=(x,y)));g.events()
    def click_action(name):
        draw()
        button=next(rect for rect,action,active in g.ui.buttons if action==name and active)
        click(*button.center)
    try:
        g.action('multiplayer')
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_RETURN,unicode='\r',mod=0))
        g.events()
        assert g.state=='multiplayer' and g.client is None
        g.action('back')
        # Opening Settings must not create the preview character as a real save.
        click(200,620);assert g.panel=='settings';g.action('quality');g.action('quality');g.update(.016);draw();g.renderer.render(g.snapshot,g.camera,g.effects,g.ui.surface,g.elapsed,.016);g.save();assert not (test_root/'saves'/'character.json').exists();g.action('close')
        click(200,456);assert g.state=='create';g.name_input='Ruben';click(480,650);assert g.selected_element=='water';click(1050,733);assert g.state=='play' and g.profile['element']=='water'
        p=g.current();assert p['character']['element']=='water';p['character']['points']=1
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_k,unicode='k',mod=0));g.events();assert g.panel=='skills'
        click_action('skill:offense');assert p['character']['skills']['offense']==1 and p['character']['points']==0
        g.action('close');g.save();saved=progression.load_profile();assert saved['element']=='water' and saved['skills']['offense']==1
        g.action('leave');assert g.state=='menu';g.start_solo();assert g.current()['character']['skills']['offense']==1
        g.action('leave')
        # Join through the game's connection state, using a non-persistent real server.
        g.server=RoomServer(host='127.0.0.1',port=0,advertise='127.0.0.1',persist=False).start();g.room_code=g.server.code;g.join(g.server.code)
        deadline=time.monotonic()+4
        while g.state!='play' and time.monotonic()<deadline:pygame.event.pump();g.update(.016);time.sleep(.02)
        assert g.state=='play' and g.current()['character']['element']=='water'
        click(1040,740);assert g.panel=='room'
        draw();assert any(action=='copy_code' and enabled for rect,action,enabled in g.ui.buttons)
        g.action('leave');assert g.state=='menu' and g.client is None and g.server is None
        print('UI integration passed: create, permanent element, learn skill, save/load, join room, leave.',flush=True)
    finally:g.disconnect();g.audio.stop();pygame.quit()
