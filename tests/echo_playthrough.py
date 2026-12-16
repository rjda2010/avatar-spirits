"""Exercise the menu, key controls, all four encounters and exit without saving."""
import copy
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pygame
from engine.game import Game
from world.simulation import distance


def play(out):
    out.mkdir(parents=True,exist_ok=True)
    g = Game(smoke=True,quality='high')
    original = copy.deepcopy((g.profile, g.roster))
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
        button = next(r for r,a,active in g.ui.buttons if a=='echo_start' and active)
        g.action(g.ui.click(button.center))
        frame('intro')
        key(pygame.K_2)
        assert g.sim.element=='water'
        key(pygame.K_1)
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
                    inp.update(mx=(rune['x']-p['x'])/d if d>1 else 0.,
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
        assert g.save()
        print('Win',g.sim.score,round(g.sim.elapsed,2),'seconds',flush=True)
        key(pygame.K_RETURN)
        assert g.sim.phase=='fight'
        for _ in range(3000):
            frame()
            if g.sim.phase=='lost':
                break
        assert g.sim.phase=='lost'
        frame('lost')
        key(pygame.K_ESCAPE)
        frame('returned')
        assert g.sim is None and g.state=='menu'
        assert (g.profile,g.roster)==original
    finally:
        g.disconnect()
        g.audio.stop()
        pygame.quit()


if __name__ == '__main__':
    with patch('player.storage.write',side_effect=AssertionError('Unexpected write during smoke run')):
        play(Path(sys.argv[1]) if len(sys.argv)>1 else Path(tempfile.mkdtemp(prefix='echo-')))
