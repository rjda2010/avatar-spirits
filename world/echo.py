"""De Echokring. An isolated final duel fought with the campaign hero."""
import math

from player.progression import BRANCHES, max_hp, new_character
from world import pursuit
from world.flight import GLIDER
from world.simulation import Simulation, distance
from world.terrain import height
from world.story import FINALE as CENTER

RADIUS = 12.
POOL_RADIUS = 2.
HOLD_TIME = 1.5
ECLIPSE_HOLD = .75
ECLIPSE_RADIUS = 2.45
BOSS_ID = 'echo_warden'
BOSS_NAME = 'Aren, de Echowachter'
WAVE_NAMES = ('De voorhoede', 'Schaduwvlucht', 'Tegenstroom', BOSS_NAME)
# Each encounter has a blessing and a formation of (kind, dx, dz, health).
WAVES = (
    ((0, -2), (('stalker', -4, 3, 425), ('wisp', 5, 6, 335))),
    ((-6, 1), (('wing', -8, 0, 330), ('wing', 8, 0, 330), ('brute', 0, 7, 730))),
    ((5, 3), (('wisp', -6, 6, 325), ('wisp', 6, 6, 325),
              ('stalker', 1, 1, 450), ('brute', -3, 9, 770))),
    ((0, 5), (('boss', 0, 7, 2550),)),
)
BOONS = (
    ('Slagkracht', 'Je aanvallen doen 20% meer schade.'),
    ('Getij', 'Je vaardigheden laden 25% sneller op.'),
    ('Beschutting', 'Je ontvangt 20% minder schade.'),
)


def _confine(actor):
    dx, dz = actor['x'] - CENTER[0], actor['z'] - CENTER[1]
    length = math.hypot(dx, dz)
    if length > RADIUS:
        actor.update(x=CENTER[0] + dx * RADIUS / length, z=CENTER[1] + dz * RADIUS / length)


class EchoTrial(Simulation):
    boons = BOONS

    def __init__(self, element, difficulty='normal', *, character=None):
        super().__init__(difficulty=difficulty)
        self.enemies.clear()
        self.items.clear()
        self.element = element
        if character is None:
            profile = new_character('Echo', element)
            profile.update(level=6, skills=dict.fromkeys(BRANCHES, 3))
        else:
            # Keep earned skills and cosmetics. Traversal and supplies stay outside.
            if element != character['element']:
                raise ValueError('Gebruik het element van je personage.')
            profile = dict(character, lore=[item for item in character['lore'] if item != GLIDER])
        profile['inventory'] = dict(tonic=0, essence=0, relic=0)
        self.player = self.add_player('local', profile)
        # Scale a little more slowly than the hero's attack and health so that
        # levels still help. Heroes without the ultimate need smaller formations.
        offense = profile['skills']['offense']
        power = (13 + profile['level'] * 2) * (1 + offense * .18)
        self.enemy_health = (power / 38.5) ** .88 * (.78 if offense < 2 else 1.)
        self.enemy_damage = (max_hp(profile) / 189.) ** .8
        self.phase = 'intro'
        self.wave = 1
        self.kills = self.score = 0
        self.taken = []
        self.pool = self.eclipse = None
        self.eclipse_used = False
        self._position_player()

    @property
    def elapsed(self):
        return self.time

    @property
    def wave_name(self):
        return WAVE_NAMES[self.wave - 1]

    def _position_player(self):
        x, z = CENTER[0], CENTER[1] - 7.
        self.player.update(x=x, z=z, y=height(x, z), vy=0., yaw=0., energy=100.)
        for kind in self.player['cooldowns']:
            if kind != 'ultimate':
                self.player['cooldowns'][kind] = 0.

    def begin(self):
        if self.phase != 'intro':
            return False
        self._start_wave()
        return True

    def choose(self, index):
        if self.phase != 'choice' or type(index) is not int or index not in range(len(BOONS)):
            return False
        self.taken.append(BOONS[index][0])
        self.wave += 1
        self._start_wave()
        return True

    def _start_wave(self):
        self.phase = 'fight'
        self.wave_start = self.time
        self._position_player()
        self.events.clear()
        (dx, dz), formation = WAVES[self.wave - 1]
        self.pool = (CENTER[0] + dx, CENTER[1] + dz, 0.)
        for i, (kind, dx, dz, hp) in enumerate(formation):
            hp = round(hp * self.enemy_health)
            eid = BOSS_ID if kind == 'boss' else f'echo_{self.wave}_{i}'
            self.spawn_enemy(eid, CENTER[0] + dx, CENTER[1] + dz, kind)
            enemy = self.enemies[eid]
            yaw = math.atan2(self.player['x'] - enemy['x'], self.player['z'] - enemy['z'])
            enemy.update(hp=hp, max_hp=hp, yaw=yaw, timer=.65 + .35 * i)

    def _end_wave(self, phase):
        self.phase = phase
        self.pool = self.eclipse = None
        self.pending.clear()
        self.fields.clear()
        self.projectiles.clear()
        self.routes.clear()
        self.inputs['local'] = {}
        self.stop_motion(self.player)
        self.player.update(anim=0., action='idle', moving=False, counter=0., hit_react=0.,
                           block=False, dash=0., invuln=0., shield=0., resonance=0, combo=0,
                           light_queued=False, dodge_queued=False, message='', message_time=0.)

    def command(self, pid, cmd):
        if (self.phase == 'fight' and pid == 'local' and isinstance(cmd, dict) and
                cmd.get('type') in ('input', 'jump', 'light', 'heavy', 'ability', 'ultimate', 'dodge')):
            super().command(pid, cmd)

    def xp(self, p, value):
        # The trial uses a fixed level and scores defeats instead.
        pass

    def release_art(self, p, kind, dmg, el, yaw, counter=False):
        power = 1. + .2 * self.taken.count(BOONS[0][0])
        super().release_art(p, kind, dmg * power, el, yaw, counter)

    def hurt_enemy(self, e, damage, p, element, finisher=False, stagger=False, burn=False):
        if e['id'] == BOSS_ID and self.eclipse:
            return
        if e['id'] == BOSS_ID and not self.eclipse_used:
            damage = min(damage, max(0, e['hp'] - e['max_hp']*.5))
        super().hurt_enemy(e, damage, p, element, finisher, stagger, burn)

    def _eclipse_step(self, boss, dt):
        # A single interruption at half health. A delay on the ordinary recovery
        # state keeps Aren still while the shared player controls keep working.
        if not self.eclipse_used and boss['hp'] <= boss['max_hp']*.5:
            self.eclipse_used = True
            if self.pool:
                self.pool = (*self.pool[:2], 0.)
            limit = 5.5 * self.challenge.warning
            side = 1 if self.player['x'] <= CENTER[0] else -1
            self.eclipse = dict(x=CENTER[0]+side*7., z=CENTER[1], time=limit, limit=limit, hold=0.)
            boss.update(state='recover', timer=limit+.5, hazards=[], burn=0., flash=0.)
            self.emit('windup', x=boss['x'], z=boss['z'], enemy=BOSS_ID, duration=limit, boss=True)
            return
        rune = self.eclipse
        if not rune:
            return
        rune['time'] = max(0.,rune['time']-dt)
        inside = distance(self.player,rune) <= ECLIPSE_RADIUS
        rune['hold'] = rune['hold']+dt/ECLIPSE_HOLD if inside else 0.
        if rune['hold'] >= 1.-1e-8:
            self.eclipse = None
            self.score += 250
            boss['timer'] = 2.5
            self.emit('stagger', x=boss['x'], z=boss['z'], enemy=BOSS_ID, element=self.element)
            self.tell(self.player,'Eclips doorbroken   ·   +250 pt   ·   Val nu aan!')
            self.player['message_time'] = 2.
        elif rune['time'] < 1e-8:
            self.eclipse = None
            self.emit('nova',x=CENTER[0],z=CENTER[1],element='shadow',radius=RADIUS)
            self.damage_player(self.player, 72, boss)

    def damage_player(self, p, damage, source):
        resistance = .2 * self.taken.count(BOONS[2][0])
        super().damage_player(p, damage * self.enemy_damage * (1. - resistance), source)

    def walk(self, p, inp, dt):
        super().walk(p, inp, dt)
        _confine(p)

    def _charge_pool(self, dt):
        if self.pool is None:
            return
        x, z, progress = self.pool
        p = self.player
        inside = math.hypot(p['x'] - x, p['z'] - z) <= POOL_RADIUS
        progress = progress + dt / HOLD_TIME if inside else 0.
        if progress < 1. - 1e-9:
            self.pool = (x, z, progress)
            return
        self.pool = None
        self.heal(p, 30)
        p.update(energy=100., shield=max(p['shield'], 2.))
        self.score += 150
        self.emit('resonance', x=x, z=z, player=p['id'], element=self.element)

    def step(self, dt):
        if self.phase != 'fight' or dt <= 0.:
            return
        p = self.player
        if self.is_down(p):
            self._end_wave('lost')
            return
        dt = min(dt, .06)
        bonus = .25 * self.taken.count(BOONS[1][0]) * dt
        if bonus:
            for kind in p['cooldowns']:
                p['cooldowns'][kind] = max(0., p['cooldowns'][kind] - bonus)
        super().step(dt)
        for eid, enemy in list(self.enemies.items()):
            if enemy['hp'] <= 0:
                del self.enemies[eid]
                self.kills += 1
                self.score += 500 if eid == BOSS_ID else 100
                self.motes.clear()
                p['character']['inventory']['essence'] = 0
                continue
            # At opposite edges ordinary spirits exceed their 23 m pursuit range.
            d = distance(p, enemy)
            if d >= 23. and enemy['kind'] != 'boss' and enemy['state'] == 'idle' and not enemy.get('frozen'):
                pursuit.approach(self, enemy, p, d, 2.5 * dt)
            _confine(enemy)
        if self.is_down(p):
            self._end_wave('lost')
            return
        if BOSS_ID in self.enemies:
            self._eclipse_step(self.enemies[BOSS_ID], dt)
            if self.is_down(p):
                self._end_wave('lost')
                return
        if not self.eclipse:
            self._charge_pool(dt)
        if not self.enemies:
            seconds = self.time - self.wave_start
            self.score += 300 + max(0, 300 - round(seconds * 10))
            self._end_wave('won' if self.wave == len(WAVES) else 'choice')

    def snapshot(self, viewer=None):
        data = super().snapshot(viewer)
        data['echo'] = dict(phase=self.phase, wave=self.wave, element=self.element, pool=self.pool,
                            wave_name=self.wave_name, score=self.score, elapsed=self.elapsed,
                            kills=self.kills, boons=self.boons, taken=self.taken.copy(),
                            eclipse=self.eclipse.copy() if self.eclipse else None)
        return data
