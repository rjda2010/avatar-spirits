"""Fly the actual SDL chapter using an isolated character and held flight keys."""
import argparse
import copy
import math
from pathlib import Path
import sys
import tempfile
import time
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
import pygame
import engine.game as game_module
import player.progression as progression
from tests.campaign_checkpoint import save_checkpoint
from world.moonwake import MOONCALF, PEARLS
from world import tidesong


def play(captures=None,legacy=False):
    if captures:captures.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='moonwake-') as tmp:
        root=Path(tmp)
        (root/'saves').mkdir()
        with patch.object(game_module,'DATA_ROOT',root),patch.object(progression,'SAVE_DIR',root/'saves'):
            g=game_module.Game(smoke=True)
            g.window.hide()
            timings=[]
            dt=1/30
            def frame(still=None):
                pygame.event.pump()
                begin=time.perf_counter()
                g.draw_frame(dt)
                g.renderer.ctx.finish()
                timings.append(time.perf_counter()-begin)
                if still and captures:g.renderer.screenshot(captures/(still+'.png'))
                pygame.display.flip()
            def key(code):
                pygame.event.post(pygame.event.Event(pygame.KEYDOWN,key=code,unicode='',mod=0))
                g.events()
            def click(action):
                g.ui.draw(g,g.snapshot,g.current() if g.state=='play' else None)
                rect=next(rect for rect,a,enabled in g.ui.buttons if a==action and enabled)
                pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN,pos=rect.center,button=1))
                g.events()
            def walk(target):
                for _ in range(650):
                    p=g.current();dx,dz=target[0]-p['x'],target[1]-p['z'];dist=math.hypot(dx,dz)
                    if dist<3.2:return
                    yaw=math.atan2(dx,dz)
                    with patch.object(g,'movement_input',return_value=dict(mx=dx/dist,mz=dz/dist,yaw=yaw,block=False)):
                        g.update(dt)
                raise AssertionError(('Obstructed route',target,p['x'],p['z']))
            def finish(node):
                assert g.dialogue and g.dialogue.get('tide')==node,(node,g.dialogue)
                for _ in range(len(g.dialogue['lines'])):
                    key(pygame.K_RETURN);g.update(dt)
            def interact():
                key(g.controls()['interact']);g.update(dt)
            def reunion():
                finish('answer')
                assert g.dialogue and 'river' in g.dialogue
                for _ in range(109):g.update(dt)
                frame('moonwake-haven')
                for _ in range(140):g.update(dt)
                assert not g.dialogue
                walk(tidesong.sena_position(g.current()['character']))
                interact();finish('report')
                assert tidesong.SONG in progression.load_profile()['lore']
            try:
                g.update(dt)
                frame('moonwake-title')
                click('play')
                assert g.state=='create'
                g.name_input='Wayfarer'
                click('element:air')
                click('create')
                assert g.state=='play' and g.profile['element']=='air'
                save_checkpoint(g,'moonwake',legacy)
                click('play')
                g.update(dt)
                assert g.story_key=='moonwake'
                walk(tidesong.sena_position(g.current()['character']))
                interact()
                if legacy:
                    assert MOONCALF in g.current()['character']['lore']
                    record=g.current()['character']['moonwake_best']
                    finish('invite');walk(tidesong.SHELL);interact();reunion()
                    assert progression.load_profile()['moonwake_best']==record
                    print('Verified legacy checkpoint, direct homecoming, in-world return to Reijer, original score',record,flush=True)
                    return
                frame('moonwake-sena');finish('invite')
                walk(tidesong.SHELL);interact()
                frame('moonwake-shell');finish('sail')
                assert g.state=='moonwake'
                g.update(dt)
                frame('moonwake-intro')
                key(pygame.K_RETURN)
                key(pygame.K_ESCAPE)
                distance=g.moon.distance
                g.update(.05)
                assert g.moon_paused and g.moon.distance==distance
                key(pygame.K_ESCAPE)
                class Keys(dict):
                    def __missing__(self,code):return False
                keys=Keys()
                bindings=g.controls()
                shot=set()
                with patch.object(pygame.key,'get_pressed',return_value=keys),patch.object(pygame.key,'get_focused',return_value=True):
                    for tick in range(30*110):
                        pygame.event.pump()
                        f=g.moon
                        if f.phase=='complete':break
                        keys.clear()
                        if f.target:
                            point=next(((x,y) for i,(x,y,d) in enumerate(PEARLS)
                                        if i not in f.pearls and f.distance+2.<d<f.target.distance-50),None)
                            x,y=point or (f.target.x,f.target.y)
                            if abs(f.x-x)>1:keys[bindings['right' if f.x<x else 'left']]=True
                            if abs(f.y-y)>1:keys[bindings['forward' if f.y<y else 'backward']]=True
                            keys[bindings['jump']]=140<f.distance<178 or 570<f.distance<622
                        g.update(dt)
                        still=None
                        if f.phase=='flight' and f.aligned and f.listening and f.cooldown<=0:
                            if f.freed==1 and 'moonwake-lock' not in shot:
                                frame('moonwake-lock');shot.add('moonwake-lock')
                            key(bindings['interact'])
                        if .5<f.time-20<.57:still='moonwake-flight'
                        if f.last_cast and f.last_cast[-1] and .39<f.time-f.last_cast[0]<.44 and f.freed==2:
                            still='moonwake-pulse'
                        if f.phase=='breach' and 4.<f.age<4.09:still='moonwake-breach'
                        if still and still not in shot:
                            frame(still);shot.add(still)
                        elif tick%13==0:frame()
                assert g.moon.phase=='complete'
                assert MOONCALF in progression.load_profile()['lore']
                assert len(g.moon.pearls)>4
                assert g.audio.enabled and g.audio.moon_music.active
                frame('moonwake-result')
                print(f'Flight {g.moon.time:.1f}s, {g.moon.freed}/3 tethers, {len(g.moon.pearls)}/9 pearls, score {g.moon.score}.')
                print('OpenGL',g.renderer.ctx.info['GL_RENDERER'],'frame ms p50/p95',np.round(np.percentile(timings[4:],(50,95))*1000,1))
                click('moon_return')
                g.update(dt)
                assert g.state=='play' and MOONCALF in g.current()['character']['lore']
                g.update(dt)
                reunion()
                frame('moonwake-companion')
                g.draw_frame(0.)
                culled=np.frombuffer(g.renderer.ctx.screen.read(components=3),dtype='u1')
                def draw_unculled(layer, *_):
                    layer['vao'].render()
                with patch.object(g.renderer,'draw_layer',side_effect=draw_unculled):
                    g.draw_frame(0.)
                    full=np.frombuffer(g.renderer.ctx.screen.read(components=3),dtype='u1')
                diff=np.abs(culled.astype('i2')-full)
                assert diff.mean()<.12, f'Culling changed the scene by {diff.mean():.3f} per channel'
                p=g.current()
                g.camera.yaw=0.
                g.sim.spawn_enemy('focus-check',p['x'],p['z']+6.,'brute')
                g.snapshot=g.sim.snapshot()
                key(g.controls()['focus'])
                g.update(dt)
                assert g.focus_id=='focus-check'
                threat=g.sim.enemies['focus-check']
                p=g.current()
                threat.update(state='windup',timer=.15,attack_x=p['x'],attack_z=p['z'])
                key(g.controls()['dodge'])
                g.update(dt)
                assert p['counter']>0.
                frame('campaign-counter')
                key(g.controls()['heavy'])
                for _ in range(12):g.update(dt)
                assert any(e['kind']=='counterstrike' for e in g.snapshot['events'])
                before=copy.deepcopy(g.sim.persistent())
                departure_time = g.sim.time
                key(g.controls()['journal'])
                click('panel:moonwake')
                click('track:moonwake')
                # Follow the lane around the well and the riverside tree.
                walk((15.,14.))
                walk((31.,7.))
                walk(tidesong.SHELL);interact()
                click('tide_sail');g.update(dt)
                assert g.state=='moonwake'
                key(pygame.K_ESCAPE)
                click('moon_exit');g.update(dt)
                after = g.sim.persistent()
                # Walking back to the shell advances daylight. Check elapsed time
                # independently and compare every other saved world field exactly.
                elapsed = g.sim.time - departure_time
                expected_day = (before.pop('day_time') + elapsed) % 540.
                assert math.isclose(after.pop('day_time'), expected_day, abs_tol=1e-8)
                assert g.state=='play' and after==before
                g.action('leave')
                click('play')
                assert g.story_key=='gardens'
                assert MOONCALF in g.current()['character']['lore']
                print('Verified menu, creation, SDL input, pause, ending, return, persistent reward, focus and counterstrike.')
                print('Culled and full campaign frame, mean channel difference',round(float(diff.mean()),4),flush=True)
            finally:
                g.disconnect();g.audio.stop();pygame.quit()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--capture',type=Path)
    parser.add_argument('--legacy',action='store_true')
    args=parser.parse_args()
    play(args.capture,args.legacy)
