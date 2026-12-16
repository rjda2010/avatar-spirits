"""Real SDL roster/create/switch flow with isolated saves and a rendered capture."""
import os,sys,tempfile,copy,time
from pathlib import Path
sys.path.insert(0,os.path.dirname(os.path.dirname(__file__)))
import pygame
import player.progression as progression
import engine.game as game_module
from player.roster import load_roster
from multiplayer.server import RoomServer

with tempfile.TemporaryDirectory() as folder:
    root=Path(folder);(root/'saves').mkdir();progression.SAVE_DIR=root/'saves';game_module.DATA_ROOT=root
    g=game_module.Game(smoke=True)
    def click(x,y):
        g.ui.draw(g,g.snapshot,g.current() if g.state=='play' else None)
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=1,pos=(x,y)));g.events()
    try:
        g.action('play');g.name_input='Original';g.action('create');old_uid=g.profile['uid']
        p=g.current();g.sim.xp(p,300);p['character']['inventory']['relic']=2;p['hp']=50
        old=copy.deepcopy(p['character']);location=(p['x'],p['z']);g.sim.quest['started']=True
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_c,unicode='c',mod=0));g.events();assert g.panel=='roster'
        click(480,557);assert g.state=='create' and g.creation_return
        g.name_input='River';click(480,650);click(1050,733)
        assert g.state=='play' and g.panel=='character' and g.current()['character']['element']=='water'
        assert (g.current()['x'],g.current()['z'])==location and g.sim.quest['started']
        g.current()['character']['inventory']['essence']=3
        g.ui.draw(g,g.snapshot,g.current())
        switch=next(rect for rect,action,enabled in g.ui.buttons if action=='panel:roster' and enabled)
        click(*switch.center);assert g.panel=='roster'
        for _ in range(15):
            pygame.event.pump();g.update(1/60);ui=g.ui.draw(g,g.snapshot,g.current());g.renderer.render(g.snapshot,g.camera,g.effects,ui,g.elapsed,1/60);pygame.display.flip()
        g.renderer.screenshot(root/'character-roster.png')
        assert (root/'character-roster.png').stat().st_size>10000
        click(200,557)
        # XP and the two relics were earned since creation, then saved exactly once.
        assert g.current()['character']==dict(old,revision=1), (g.current()['character'],old)
        g.save();roster=load_roster(progression.load_profile());assert len(roster)==2
        water=next(c for c in roster if c['element']=='water');assert water['inventory']['essence']==3
        g.action('panel:roster');g.action('new_character');assert g.state=='create';g.action('back')
        assert g.state=='play' and g.panel=='roster' and len(g.roster)==2
        g.action('leave');g.action('character');g.action('panel:roster');g.action('switch:'+water['uid'])
        assert g.profile['uid']==water['uid'] and g.panel_return=='menu'
        assert progression.load_profile()['uid']==water['uid']
        g.action('close')
        g.server=RoomServer(host='127.0.0.1',port=0,advertise='127.0.0.1',persist=False).start();g.room_code=g.server.code;g.join(g.server.code)
        deadline=time.monotonic()+4
        while g.state!='play' and time.monotonic()<deadline:pygame.event.pump();g.update(.016);time.sleep(.02)
        assert g.state=='play'
        g.action('panel:roster');g.action('switch:'+old_uid)
        deadline=time.monotonic()+4
        while g.pending_switch and time.monotonic()<deadline:pygame.event.pump();g.update(.016);time.sleep(.02)
        assert not g.pending_switch and g.profile['uid']==old_uid and g.current()['character']['uid']==old_uid
        g.action('leave')
        print('Roster UI passed: multiplayer acknowledgement,  C, create, switch both ways, separate progress, same world, cancel, main-menu selection, disk reload.',flush=True)
    finally:g.set_orbit(False);g.disconnect();g.audio.stop();pygame.quit()
