"""Solo arena screens and input. Only completed scores can leave the trial."""
import math
import numpy as np
import pygame
from config import ELEMENTS, ROOT
from engine.camera import look_at, perspective
from player import storage
from world.echo import EchoTrial

LEVELS = ('story', 'normal', 'expert')
RECORDS = ROOT / 'saves' / 'echo_records.json'


def validate_records(scores):
    keys = {el + '_' + level for el in ELEMENTS for level in LEVELS}
    if not isinstance(scores, dict) or not scores.keys() <= keys:
        raise ValueError('Ongeldige recordlijst.')
    for record in scores.values():
        if not isinstance(record, list) or len(record) != 2 or any(
                type(n) is not int or not 0 <= n < 10**9 for n in record):
            raise ValueError('Ongeldig record.')


def record_key(trial):
    return trial.element + '_' + trial.difficulty


def finish(g):
    trial = g.sim
    key = record_key(trial)
    result = [trial.score, round(trial.elapsed * 1000)]
    previous = g.echo_scores.get(key)
    g.echo_best = not previous or (result[0], -result[1]) > (previous[0], -previous[1])
    if g.echo_best:
        g.echo_scores[key] = result
        if not g.smoke:
            g._write(storage.write, RECORDS, g.echo_scores, validate_records)


class Vista:
    """Frame the arena and the fighter to the right of the element picker."""
    def __init__(self, g):
        p = g.current()
        x, y, z = p['x'], p['y'], p['z']
        sway = .62 * math.sin(g.elapsed * .25) if g.settings['camera_motion'] else 0.
        self.eye = np.array([x + 1.4 + sway, y + 3.25, z - 7.9])
        self.target = np.array([x + 5.2 + sway, y + 2.4, z + 6.])
        self.distance = float(np.linalg.norm(self.eye - self.target))
        self.vp = perspective(math.radians(52.), g.renderer.aspect) @ look_at(self.eye, self.target)


def start(g, element=None, difficulty=None):
    if g.state == 'menu':
        g.notice_time = 0.
        try:
            g.echo_scores = storage.load(RECORDS, validate_records, 'Echorecords', g.notify) or {}
        except (ValueError, OSError):
            g.echo_scores = {}
            g.notify('De Echokring kon de records niet laden.', 5.)
    g.echo_best = False
    g.sim = EchoTrial(element or (g.profile or {}).get('element','fire'),
                      difficulty or g.settings['difficulty'])
    g.pid = 'local'
    g.state = g.panel_return = 'play'
    g.panel = 'echo_intro'
    g.snapshot = g.sim.snapshot()
    g.reset_view(g.current())
    g.set_orbit(False)
    g.ui.buttons.clear()


def activate(g):
    g.panel = None
    g.hide_hud = False
    g.snapshot = g.sim.snapshot()
    g.focus_id = g.previous_position = None
    g.accumulator = g.hit_marker = 0.
    g.visual_angles.clear()
    g.camera.reset(g.current())
    g.camera.pitch = .33
    g.camera.distance = g.camera.boom_distance = g.camera.clear_distance = 10.3
    g.effects.particles.clear()
    g.effects.numbers.clear()
    g.effects.spells.clear()
    g.warned.clear()
    g.ui.buttons.clear()


def sync(g):
    """Stop input as soon as the fixed step has reached a decision or result."""
    phase = g.sim.phase
    if phase == 'fight' or g.panel == 'echo_' + phase:
        return
    g.set_orbit(False)
    g.panel = 'echo_' + phase
    g.focus_id = None
    g.ui.buttons.clear()
    if phase == 'won':
        finish(g)
    if phase in ('choice','won'):
        g.audio.play('ui', .1)


def action(g, name):
    trial = g.sim
    if name == 'echo_start' and g.state == 'menu':
        start(g)
    elif not isinstance(trial, EchoTrial):
        return
    elif name == 'echo_exit':
        g.set_orbit(False)
        g.disconnect()
        g.state = 'menu'
        g.panel = None
        g.hide_hud = False
        g.snapshot = g.preview.snapshot()
        g.ui.buttons.clear()
    elif name == 'echo_select':
        start(g, trial.element, trial.difficulty)
    elif name == 'echo_retry':
        start(g, trial.element, trial.difficulty)
        if g.sim.begin():
            activate(g)
    elif name == 'echo_resume' and g.panel == 'echo_pause':
        g.panel = None
        g.ui.buttons.clear()
    elif name == 'echo_begin' and trial.phase == 'intro' and trial.begin():
        activate(g)
    elif name == 'echo_difficulty' and trial.phase == 'intro':
        start(g, trial.element, LEVELS[(LEVELS.index(trial.difficulty)+1) % len(LEVELS)])
    elif name.startswith('echo_element:') and trial.phase == 'intro':
        start(g, name.split(':')[1], trial.difficulty)
    elif name.startswith('echo_pick:') and trial.phase == 'choice':
        if trial.choose(int(name.split(':')[1])):
            activate(g)


def pause(g):
    if not g.panel:
        g.panel = 'echo_pause'
        g.command('input', mx=0, mz=0, yaw=g.camera.yaw, block=False, cancel_queued=True)
        g.set_orbit(False)
        g.ui.buttons.clear()


def key(g, code, controls):
    if code == pygame.K_F12:
        g.capture()
    elif code == pygame.K_F3:
        g.debug = not g.debug
    elif g.panel == 'echo_pause':
        if code in (pygame.K_ESCAPE, pygame.K_RETURN):
            g.action('echo_resume')
    elif code == pygame.K_ESCAPE:
        if g.panel:
            g.action('echo_exit')
        else:
            pause(g)
    elif g.panel == 'echo_intro':
        if code == pygame.K_RETURN:
            g.action('echo_begin')
        elif pygame.K_1 <= code <= pygame.K_4:
            g.action('echo_element:' + tuple(ELEMENTS)[code-pygame.K_1])
        elif code in (pygame.K_RIGHT, pygame.K_LEFT):
            order = tuple(ELEMENTS)
            index = order.index(g.sim.element) + (1 if code == pygame.K_RIGHT else -1)
            g.action('echo_element:' + order[index % len(order)])
    elif g.panel == 'echo_choice':
        if pygame.K_1 <= code <= pygame.K_3:
            g.action('echo_pick:' + str(code - pygame.K_1))
    elif g.panel:
        if code == pygame.K_RETURN:
            g.action('echo_retry')
    elif code == pygame.K_F4:
        g.hide_hud = not g.hide_hud
    elif code == controls['focus']:
        g.toggle_focus()
    else:
        for move in ('jump','dodge','heavy','ability','ultimate'):
            if code == controls[move]:
                g.command(move)
                break
