"""SDL, GPU, mixer and disk integration check. All save data lives in a temporary directory."""
import argparse
import math
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pygame
from engine import game
from player import progression
from tests.campaign_checkpoint import save_checkpoint
from world import gardens
from world.objectives import objectives
from world.terrain import height


def play(g, captures):
    dt = 1/30
    if captures:
        captures.mkdir(parents=True,exist_ok=True)
        g.renderer.resize_output((1920,1080))

    def frame(name):
        pygame.event.pump()
        g.draw_frame(dt)
        g.renderer.ctx.finish()
        assert g.renderer.ctx.error == 'GL_NO_ERROR', name
        if captures:
            g.renderer.screenshot(captures/(name+'.png'))
        pygame.display.flip()

    def click(action):
        g.ui.draw(g,g.snapshot,g.current() if g.state=='play' else None)
        rect = next((r for r,a,on in g.ui.buttons if a==action and on),None)
        assert rect, (action,g.state,g.panel)
        pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=1,pos=rect.center))
        g.events()
        g.update(dt)

    def press(key):
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN,key=key,unicode='',mod=0))
        g.events()
        g.update(dt)

    def advance(frames, sprint=False):
        class Keys:
            def __getitem__(self, key):
                return key==pygame.K_w or (sprint and key==pygame.K_LCTRL)
        with patch.object(pygame.key,'get_pressed',return_value=Keys()), patch.object(pygame.key,'get_focused',return_value=True):
            for _ in range(frames):
                g.update(dt)

    def walk(point):
        for i in range(250):
            p = g.current()
            dx,dz = point[0]-p['x'],point[1]-p['z']
            if math.hypot(dx,dz)<1.8:
                g.update(dt)
                return
            g.camera.yaw = math.atan2(dx,dz)
            advance(1,True)
            if i%60==0:
                pygame.event.pump()
        raise AssertionError(('unreachable',point))

    assert not g.profile and g._moon_scene is None
    frame('title')
    click('settings')
    click('difficulty')
    assert progression.settings()['difficulty']=='expert'
    click('weather')
    assert not progression.settings()['weather']
    click('weather')
    click('difficulty')
    assert g.settings['difficulty']=='story'
    frame('settings')
    g.action('close')
    click('play')
    g.name_input = 'Ari'
    click('element:water')
    click('create')
    assert g.sim.difficulty=='story'
    uid = g.current()['character']['uid']
    assert g.settings['lessons'][uid]==0
    frame('tutorial')
    advance(3)
    advance(3,True)
    press(pygame.K_SPACE)
    assert g.settings['lessons'][uid]==3
    g.command('light')
    g.update(dt)
    assert g.settings['lessons'][uid]==4
    frame('intro_combo')
    press(pygame.K_q)
    press(pygame.K_j)
    assert g.settings['lessons'][uid]==6 and g.panel=='journal'
    g.action('close')
    press(pygame.K_ESCAPE)
    click('tutorial')
    assert g.settings['lessons'][uid]==0 and not g.panel
    press(pygame.K_F1)
    assert uid not in g.settings['lessons']
    press(pygame.K_ESCAPE)
    click('panel:settings')
    click('difficulty')
    assert g.sim.difficulty=='normal'
    save_checkpoint(g,'gardens')
    click('play')
    assert g.story_key=='gardens' and g.tracked_objective=='story'
    # Skip only the journey from Haven to the valley. Nima starts the chapter.
    player = g.current()
    x,z = gardens.arrival(player['character'],g.sim.day_time)
    player.update(x=x,z=z,y=height(x,z))
    g.reset_view(player)
    g.update(dt)
    if g.audio.enabled:
        assert g.audio.region=='gardens'
    frame('arrival')
    press(pygame.K_e)
    assert g.dialogue and g.shot_camera().speaker=='nima'
    frame('nima')
    press(pygame.K_RETURN)
    assert not g.dialogue
    press(pygame.K_ESCAPE)
    click('panel:journal')
    click('panel:gardens')
    frame('journal')
    click('track:gardens')
    assert not g.panel and g.tracked_objective=='gardens'
    c = g.current()['character']
    for i in range(8):
        point = objectives(g.snapshot,c)['gardens'].position
        walk(point)
        if i==4:
            g.sim.day_time = 80.
            g.update(dt)
            frame('rain')
            assert g.renderer.weather.rain>.7
            g.update(dt)
            if g.audio.enabled:
                assert g.audio.landscape.rain.get_busy()
            g.action('weather')
            g.update(dt)
            frame('clear')
            g.update(dt)
            assert not g.renderer.weather.rain
            if g.audio.enabled:
                assert not g.audio.landscape.rain.get_busy()
            g.action('weather')
            g.sim.day_time = 38.
        press(pygame.K_e)
        if i==7:
            assert g.shot_camera().speaker=='kingfisher'
        frame('stop'+str(i))
        if g.dialogue:
            press(pygame.K_RETURN)
    assert gardens.stage(c)==gardens.COMPLETE and c['level']==3 and c['xp']==5
    if g.audio.enabled:
        assert g.audio.landscape.falls.get_busy()
    walk(gardens.MARKET[0])
    press(pygame.K_e)
    walk((gardens.MARKET[1][0],gardens.MARKET[1][1]+1.6))
    press(pygame.K_e)
    assert c['inventory']=={'tonic':5,'relic':1,'essence':0}
    assert progression.load_profile()==c
    g.action('leave')
    assert g.state=='menu'
    if g.audio.enabled:
        assert not g.audio.landscape.falls.get_busy()
    click('play')
    assert g.story_key=='ember'
    assert gardens.stage(g.current()['character'])==gardens.COMPLETE
    assert g._moon_scene is None
    g.action('leave')
    # Simulate a torn write and ensure that an earlier valid save is used.
    world_file = progression.SAVE_DIR/'world.json'
    world_file.write_bytes(b'{')
    click('play')
    assert g.state=='play' and 'hersteld' in g.notice
    g.action('leave')
    assert list(progression.SAVE_DIR.glob('world.json.corrupt-*'))
    print('Passed tutorial, controls, garden walk, camera, weather, trade, reload, recovery. Mixer enabled:',g.audio.enabled)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--captures',type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp, patch.object(game,'DATA_ROOT',Path(tmp)), patch.object(progression,'SAVE_DIR',Path(tmp)/'saves'):
        g = game.Game(smoke=True,quality='high')
        try:
            g.window.hide()
            play(g,args.captures)
        finally:
            g.disconnect()
            g.audio.stop()
            pygame.quit()
