"""Walk the chapter using normal SDL actions, a real GL window and isolated saves."""
import argparse
import contextlib
import math
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0,os.path.dirname(os.path.dirname(__file__)))
import pygame
import engine.game as game
import player.progression as profiles
from world import crossing


def play(captures,ending,legacy):
    if captures:captures.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp, contextlib.ExitStack() as stack:
        root=Path(tmp);saves=root/'saves';saves.mkdir()
        stack.enter_context(patch.object(game,'ROOT',root))
        stack.enter_context(patch.object(profiles,'SAVE_DIR',saves))
        if legacy:
            import shutil
            from config import ROOT as project
            for filename in ('character.json','characters.json','world.json'):
                shutil.copyfile(project/'saves'/filename,saves/filename)
        g=game.Game(smoke=True)
        stack.callback(pygame.quit);stack.callback(g.audio.stop)
        dt=1/30
        def frame(label):
            pygame.event.pump();g.draw_frame(dt);g.renderer.ctx.finish()
            if captures:g.renderer.screenshot(captures/(label+'.png'))
            pygame.display.flip()
        def click(action):
            g.ui.draw(g,g.snapshot,g.current() if g.state=='play' else None)
            rect=next(rect for rect,name,active in g.ui.buttons if active and name==action)
            pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN,pos=rect.center,button=1))
            g.events();g.update(dt)
        def press(key):
            pygame.event.post(pygame.event.Event(pygame.KEYDOWN,key=key,unicode='',mod=0))
            g.events();g.update(dt)
        def lines():
            while g.dialogue:press(pygame.K_RETURN)
        def walk(x,z,r=1.):
            for _ in range(350):
                p=g.current();dx,dz=x-p['x'],z-p['z'];dist=math.hypot(dx,dz)
                if dist<=r:return
                g.camera.yaw=math.atan2(dx,dz)
                with patch.object(g,'movement_input',return_value={'mx':dx/dist,'mz':dz/dist,'yaw':g.camera.yaw,'block':False}):
                    g.update(dt)
            raise AssertionError(('Walk obstructed',(x,z),(g.current()['x'],g.current()['z'])))
        def enter(label):
            press(g.controls()['interact'])
            assert g.dialogue and g.dialogue.get('scene')==label,(label,g.dialogue,g.current()['message'])

        g.update(dt);frame('titel')
        click('ferry_start')
        if not legacy:
            assert g.state=='create'
            click('element:water');click('haircut');frame('personage')
            chosen=g.creation_hair;click('create');assert g.current()['character']['haircut']==chosen
        else:
            assert g.dialogue['scene']=='sena' and g.snapshot['quest']['finished']
            assert 'Nahl' in g.dialogue['pages'][0][1]
        frame('sena');press(pygame.K_ESCAPE)
        assert crossing.stage(g.current()['character'])=='sena'
        enter('sena');lines()
        assert profiles.load_profile()['crossing']['stage']=='taro'
        walk(5.,12.7);enter('taro');frame('taro');lines()
        walk(17.,15.);walk(29.,21.);enter('wreck')
        press(pygame.K_1)
        for _ in range(30):g.update(dt)
        if ending=='names':
            press(pygame.K_2);press(pygame.K_ESCAPE);enter('wreck');press(pygame.K_1)
        else:
            press(pygame.K_1);frame('roeibank');press(pygame.K_2)
        assert len(profiles.load_profile()['crossing']['clues'])==3
        press(pygame.K_RETURN)
        walk(29.,26.);walk(20.,28.);walk(18.,29.5);enter('orin');frame('orin');lines()
        walk(21.,27.7);walk(29.,23.);walk(30.,13.9);enter('signal')
        press(pygame.K_2);assert g.dialogue.get('miss')
        click('ferry_hint');press(pygame.K_1);frame('veerbel')
        press(pygame.K_1);press(pygame.K_2)
        assert 'memory' in g.dialogue
        for _ in range(83):g.update(dt)
        frame('herinnering')
        if ending=='watch':press(pygame.K_RETURN)
        else:
            for _ in range(165):g.update(dt)
        assert not g.dialogue and crossing.stage(g.current()['character'])=='choice'
        enter('choice')
        for _ in range(3):press(pygame.K_RETURN)
        frame('keuze');click('ferry_answer:'+ending)
        walk(16.,13.);walk(8.,14.);enter('home_'+ending);lines()
        assert profiles.load_profile()['crossing']=={'stage':'done','ending':ending}
        press(g.controls()['interact']);click('ferry_recall')
        assert g.dialogue['recalled'];press(pygame.K_RETURN)
        press(g.controls()['journal']);click('panel:crossing');frame('veerboek')
        click('track:crossing')
        walk(19.,12.);walk(29.,11.)
        press(g.controls()['interact'])
        for _ in range(82):g.update(dt)
        if ending=='watch':
            frame('nachtveer')
            for _ in range(90):g.update(dt)
            assert crossing.nearby(g.current(),crossing.FAR_BANK,.3)
        else:
            assert g.current()['ferry_lights']>=0.
            frame('naamlichtjes')
        g.action('leave');click('ferry_start')
        assert crossing.stage(g.current()['character'])=='done'
        g.action('panel:character');frame('garderobe')
        print(f'Verified {ending} via SDL input, seven checkpoints on foot, dialogue cancellation, bell feedback, memory, epilogue, waterfront, journal and reload. Legacy world: {legacy}.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--captures',type=Path)
    parser.add_argument('--ending',choices=crossing.ENDINGS,default='watch')
    parser.add_argument('--legacy',action='store_true',help='Use a temporary copy of an existing completed-campaign save')
    args=parser.parse_args()
    play(args.captures,args.ending,args.legacy)
