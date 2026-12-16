"""Pause the campaign for Aren's trial and return to the same hero and world."""
from dataclasses import dataclass
import math
import numpy as np
import pygame
from config import ELEMENTS, DATA_ROOT
from engine.camera import look_at, perspective
from player import storage
from world.echo import EchoTrial
from world.simulation import Simulation

LEVELS = ('story', 'normal', 'expert')
RECORDS = DATA_ROOT / 'saves' / 'echo_records.json'


@dataclass
class CampaignReturn:
    sim: Simulation | None
    pid: str
    snapshot: dict
    objective: str
    intros: set
    camera: tuple
    completed: bool = False
    save_attempted: bool = False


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
    """Frame the arena and fighter beside Aren's opening words."""
    def __init__(self, g):
        p = g.current()
        x, y, z = p['x'], p['y'], p['z']
        sway = .62 * math.sin(g.elapsed * .25) if g.settings['camera_motion'] else 0.
        self.eye = np.array([x + 1.4 + sway, y + 3.25, z - 7.9])
        self.target = np.array([x + 5.2 + sway, y + 2.4, z + 6.])
        self.distance = float(np.linalg.norm(self.eye - self.target))
        self.vp = perspective(math.radians(52.), g.renderer.aspect) @ look_at(self.eye, self.target)


def enter(g):
    """Called after the campaign has admitted the player at the observatory."""
    if g.state != 'play' or isinstance(g.sim, EchoTrial) or not (g.sim or g.client):
        return False
    player = g.current()
    if not player or not player.get('echo_active'):
        return False
    g.notice_time = 0.
    try:
        g.echo_scores = storage.load(RECORDS, validate_records, 'Echorecords', g.notify) or {}
    except (ValueError, OSError):
        g.echo_scores = {}
        g.notify('De Echokring kon de records niet laden.', 5.)
    g.echo_return = CampaignReturn(g.sim, g.pid, g.snapshot, g.tracked_objective, g.intros,
                                   (g.camera.yaw, g.camera.pitch, g.camera.distance))
    _attempt(g, player['character'], g.snapshot.get('difficulty', g.settings['difficulty']))
    return True


def _attempt(g, character, difficulty):
    g.echo_best = False
    g.sim = EchoTrial(character['element'], difficulty, character=character)
    g.pid = 'local'
    g.state = g.panel_return = 'play'
    g.panel = 'echo_intro'
    g.snapshot = g.sim.snapshot()
    g.reset_view(g.current())
    g.set_orbit(False)
    g.ui.buttons.clear()


def _complete(g):
    """Commit once, waiting for the host's character update before a room save."""
    campaign = g.echo_return
    if campaign.save_attempted:
        return
    trial, snapshot = g.sim, g.snapshot
    try:
        g.sim, g.pid, g.snapshot = campaign.sim, campaign.pid, campaign.snapshot
        if not campaign.completed:
            g.command('echo_finish')
            campaign.completed = True
        if g.client:
            g.snapshot = g.client.snapshot or campaign.snapshot
            player = g.current()
            if not player or 'echo_aren' not in player['character']['lore']:
                return
        else:
            campaign.snapshot = g.snapshot = g.sim.snapshot(g.pid)
        campaign.save_attempted = True
        g.save()
    finally:
        g.sim, g.pid, g.snapshot = trial, 'local', snapshot


def leave(g):
    """Restore the live room snapshot or the paused single-player simulation."""
    if not isinstance(g.sim, EchoTrial):
        return
    campaign = g.echo_return
    if g.sim.phase == 'won':
        _complete(g)
    g.set_orbit(False)
    g.sim, g.pid = campaign.sim, campaign.pid
    g.snapshot = (g.client.snapshot if g.client else None) or campaign.snapshot
    if not campaign.completed:
        g.command('echo_leave')
    if g.sim:
        g.snapshot = g.sim.snapshot(g.pid)
    g.panel = None
    g.reset_view(g.current())
    g.tracked_objective, g.intros = campaign.objective, campaign.intros
    g.camera.yaw, g.camera.pitch, g.camera.distance = campaign.camera
    g.camera.boom_distance = g.camera.clear_distance = g.camera.distance
    g.seen_event = g.snapshot['events'][-1]['id'] if g.snapshot['events'] else 0
    g.story_key = 'echo'
    g.echo_return = None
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
    if phase == 'won':
        _complete(g)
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
    if not isinstance(trial, EchoTrial):
        return
    if name == 'echo_exit':
        leave(g)
    elif name == 'echo_retry' and trial.phase == 'lost':
        _attempt(g, trial.player['character'], trial.difficulty)
        if g.sim.begin():
            activate(g)
    elif name == 'echo_resume' and g.panel == 'echo_pause':
        g.panel = None
        g.ui.buttons.clear()
    elif name == 'echo_begin' and trial.phase == 'intro' and trial.begin():
        activate(g)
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
    elif g.panel == 'echo_choice':
        if pygame.K_1 <= code <= pygame.K_3:
            g.action('echo_pick:' + str(code - pygame.K_1))
    elif g.panel:
        if code == pygame.K_RETURN:
            g.action('echo_exit' if g.panel == 'echo_won' else 'echo_retry')
    elif code == pygame.K_F4:
        g.hide_hud = not g.hide_hud
    elif code == controls['focus']:
        g.toggle_focus()
    else:
        for move in ('jump','dodge','heavy','ability','ultimate'):
            if code == controls[move]:
                g.command(move)
                break
