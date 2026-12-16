"""Exercise the campaign finale, automatic victory save and rematch in isolation."""
import copy
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pygame
from engine import echo_mode
from engine.game import Game
from player import progression
from player.roster import remember
from world import beacon, flight, gardens, lanterns, starfall, story, tidesong
from world.archive import ARCHIVE_MEMORY
from world.campaign import Campaign
from world.echo import EchoTrial
from world.moonwake import MOONCALF
from world.simulation import distance
from world.terrain import ARCHIVE_BELLS, height


def finale():
    hero = progression.new_character('Linde', 'fire')
    hero.update(level=18, skills=dict.fromkeys(progression.BRANCHES, 3), haircut='plaits', trim=3,
                side_done=True, lantern_trail=lanterns.COMPLETE, crossing=dict(stage='done', ending='watch'),
                mistbaken=beacon.DONE, gardens=gardens.COMPLETE, star_post=starfall.DONE,
                sky_records={key: course.gold for key, course in flight.COURSES.items()},
                lore=[tidesong.INVITED, MOONCALF, tidesong.ANSWERED, tidesong.SONG, 'cave_secret',
                      flight.GLIDER, ARCHIVE_MEMORY], archive_mantle=True)
    world = dict(quest=dict(started=True, finished=True, seals=['grove','frost','ember']),
                 archive=dict(started=True, completed=True, bells=[b['id'] for b in ARCHIVE_BELLS]),
                 dead=['grove','frost','ember','rift'])
    progression.validate_profile(hero)
    progression.validate_world(world)
    assert story.current(world, hero) == 'echo'
    return hero, world


def play(out):
    hero, world = finale()
    saved = {}

    def in_memory(game, write, *args):
        if write is remember:
            remember(*args)
        elif write is progression.save_profile:
            saved['hero'] = copy.deepcopy(args[0])
        elif write is progression.save_world:
            saved['world'] = copy.deepcopy(args[0])
        return True

    with (tempfile.TemporaryDirectory() as tmp,
          patch.object(progression, 'SAVE_DIR', Path(tmp)),
          patch.object(echo_mode, 'RECORDS', Path(tmp)/'records.json'),
          patch('engine.game.load_profile', return_value=copy.deepcopy(hero)),
          patch('engine.game.load_world', side_effect=lambda *args: copy.deepcopy(world)),
          patch.object(Game, '_write', in_memory),
          patch('player.storage.write', side_effect=AssertionError('Unexpected disk write'))):
        run(out, hero, saved)


def run(out, hero, saved):
    out.mkdir(parents=True,exist_ok=True)
    g = Game(smoke=True,quality='high')
    def frame(name=None):
        pygame.event.pump()
        g.update(1/30)
        if name:
            g.draw_frame(1/30)
            pygame.display.flip()
            g.renderer.screenshot(out/(name+'.png'))
            error = g.renderer.ctx.error
            assert error == 'GL_NO_ERROR',(name,error)
            print(name,error,flush=True)
    def key(code):
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN,key=code,mod=0,unicode=''))
        g.events()
    try:
        g.audio.set_volume(0)
        frame('menu')
        assert not any(a=='echo_start' for _,a,_ in g.ui.buttons)
        button = next(r for r,a,active in g.ui.buttons if a=='play' and active)
        g.action(g.ui.click(button.center))
        campaign = g.sim
        assert isinstance(campaign, Campaign)
        x,z = story.FINALE
        g.current().update(x=x, z=z, y=height(x,z), message_time=0.)
        g.camera.reset(g.current())
        frame('observatory')
        assert story.current(g.snapshot, g.current()['character']) == 'echo'
        key(pygame.K_e)
        frame('intro')
        assert isinstance(g.sim,EchoTrial) and g.panel=='echo_intro'
        key(pygame.K_2)
        for field in ('uid','name','level','element','skills','trim','haircut','archive_mantle'):
            assert g.current()['character'][field] == hero[field], field
        key(pygame.K_RETURN)
        frame('battle')
        key(pygame.K_ESCAPE)
        paused = g.sim.time
        frame('pause')
        assert g.sim.time==paused
        key(pygame.K_RETURN)
        p = g.current()
        captured = set()
        for _ in range(2400):
            sim = g.sim
            if sim.phase in ('lost','won'):
                break
            if sim.phase=='choice':
                frame('choice'+str(sim.wave))
                key(pygame.K_1+sim.wave-1)
                frame('wave'+str(sim.wave))
            assert sim.phase=='fight' and not g.panel
            enemy = min(sim.enemies.values(),key=lambda e:distance(e,p))
            g.focus_id = enemy['id']
            if sim.eclipse:
                rune = sim.eclipse
                before = sim.score
                for _ in range(130):
                    if not sim.eclipse:
                        break
                    d = max(.01,distance(p,rune))
                    inp = g.movement_input()
                    inp.update(cancel_queued=False, mx=(rune['x']-p['x'])/d if d>1 else 0.,
                               mz=(rune['z']-p['z'])/d if d>1 else 0.)
                    with patch.object(g,'movement_input',return_value=inp):
                        frame('eclipse' if _==6 else None)
                assert sim.score == before+250
                frame('interrupted')
                continue
            if not sim.pending:
                cd = p['cooldowns']
                if not cd['ultimate'] and p['energy']>=45:
                    g.command('ultimate')
                elif not cd['heavy'] and p['energy']>=22 and distance(p,enemy)<8:
                    g.command('heavy')
                elif not cd['light']:
                    g.command('light')
            name = None
            if enemy['state']=='windup' and sim.wave not in captured:
                name='windup'+str(sim.wave)
                captured.add(sim.wave)
            frame(name)
        frame(g.sim.phase)
        assert g.sim.phase=='won' and g.echo_best
        assert 'echo_aren' in saved['hero']['lore']
        assert saved['hero']['inventory']==hero['inventory']
        assert story.current(saved['world'], saved['hero'])=='done'
        print('Win',g.sim.score,round(g.sim.elapsed,2),'seconds',flush=True)
        key(pygame.K_RETURN)
        frame('completed')
        assert g.sim is campaign and g.pid=='local' and g.state=='play'
        assert story.current(g.snapshot,g.current()['character'])=='done'
        assert g.current()['character']['lore'].count('echo_aren') == 1
        key(pygame.K_e)
        frame('rematch')
        assert g.panel=='echo_intro'
        key(pygame.K_RETURN)
        assert g.sim.phase=='fight'
        for _ in range(3000):
            frame()
            if g.sim.phase=='lost':
                break
        assert g.sim.phase=='lost'
        frame('lost')
        key(pygame.K_RETURN)
        assert g.sim.phase=='fight' and g.sim.wave==1
        key(pygame.K_ESCAPE)
        assert g.panel=='echo_pause'
        g.ui.draw(g,g.snapshot,g.current())
        back = next(r for r,a,active in g.ui.buttons if a=='echo_exit' and active)
        g.action(g.ui.click(back.center))
        frame('returned')
        assert g.sim is campaign and g.state=='play' and not g.panel
        assert (g.current()['x'], g.current()['z'])==story.FINALE
        assert 'echo_aren' in g.profile['lore'] and flight.has_glider(g.profile)
        assert g.current()['hp']>0 and g.current()['character']['inventory']==hero['inventory']
    finally:
        g.disconnect()
        g.audio.stop()
        pygame.quit()


if __name__ == '__main__':
    play(Path(sys.argv[1]) if len(sys.argv)>1 else Path(tempfile.mkdtemp(prefix='echo-')))
