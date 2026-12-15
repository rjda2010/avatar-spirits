"""The Whispering Grove guardian: the first boss, with readable shaped attacks.

Every attack follows the same rhythm the player can learn:
  windup  - the danger area is drawn on the ground and fills up; the last
            PERFECT_WINDOW seconds turn white-hot (dodge now for a counter)
  impact  - damage inside the shape only
  recover - the guardian sags and is VULNERABLE (+25% damage taken)
A counterstrike during a windup staggers the guardian and cancels the attack.
Shapes reuse the Archive's hazard geometry, so damage, perfect-dodge checks
and the ground decals agree exactly.
"""
import math

from world.archive import inside_hazard

GUARDIAN_ID = 'grove'
TITLE = 'Hoeder van het Fluisterbos'
PHASES = ('De gevallen hoeder', 'Het woud ontwaakt')
LEASH = 34.
VULNERABLE_BONUS = 1.25
STAGGER_SECONDS = 1.3
# Attack name, windup seconds, damage. Phase two speeds up and hits a little harder.
PATTERNS = {
    1: (('Wortelslag', 1.20, 22), ('Doornenrij', 1.30, 22)),
    2: (('Bladstorm', 1.35, 26), ('Wortelveld', 1.15, 24), ('Doornenrij', 1.05, 26)),
}
RECOVER = {1: 1.25, 2: .95}


def prepare(enemy):
    enemy.update(shaped=True, attack_name='', attack_index=0, windup=1., vulnerable=False, title=TITLE,
                 phase_names=list(PHASES), damage=22)


def reset(enemy):
    enemy.update(hp=enemy['max_hp'], x=enemy['home_x'], z=enemy['home_z'], state='idle', timer=1.2, phase=1,
                 hazards=[], attack_name='', attack_index=0, vulnerable=False)


def shapes(name, enemy, target):
    gx, gz = enemy['x'], enemy['z']
    tx, tz = target['x'], target['z']
    heading = math.atan2(tx - gx, tz - gz)
    if name == 'Wortelslag':
        return [{'shape': 'circle', 'x': tx, 'z': tz, 'r': 4.2}]
    if name == 'Wortelveld':
        side = heading + math.pi / 2
        return [{'shape': 'circle', 'x': tx + math.sin(side) * k * 5.4, 'z': tz + math.cos(side) * k * 5.4, 'r': 3.3}
                for k in (0, -1, 1)]
    if name == 'Bladstorm':
        return [{'shape': 'ring', 'x': gx, 'z': gz, 'r': 11.5, 'inner': 4.6}]
    # Doornenrij: thorn lanes from the guardian through the target (a V in phase two).
    angles = (heading,) if enemy['phase'] == 1 else (heading - .32, heading + .32)
    lanes = []
    for angle in angles:
        # Lane 'angle' follows the Archive convention: (cos, -sin) is across, (sin, cos) along.
        lanes.append({'shape': 'lane', 'x': gx + math.sin(angle) * 9.5, 'z': gz + math.cos(angle) * 9.5,
                      'width': 1.75, 'length': 9.5, 'angle': angle})
    return lanes


def update(sim, enemy, dt):
    """Advance the guardian. Returns True when this module handled the enemy this tick."""
    targets = [p for p in sim.players.values() if p['hp'] > 0 and not p.get('moon_flying')
               and math.hypot(p['x'] - enemy['home_x'], p['z'] - enemy['home_z']) < LEASH]
    enemy['flash'] = max(0., enemy['flash'] - dt)
    enemy['slow'] = max(0., enemy['slow'] - dt)
    if not targets:
        enemy['quiet'] = enemy.get('quiet', 0.) + dt
        if enemy['quiet'] > 4. and (enemy['hp'] < enemy['max_hp'] or enemy['state'] != 'idle'):
            reset(enemy)
        elif enemy['state'] == 'idle':
            home = math.hypot(enemy['home_x'] - enemy['x'], enemy['home_z'] - enemy['z'])
            if home > 1.:
                angle = math.atan2(enemy['home_x'] - enemy['x'], enemy['home_z'] - enemy['z'])
                enemy['x'] += math.sin(angle) * dt * 2.5;enemy['z'] += math.cos(angle) * dt * 2.5
        return True
    enemy['quiet'] = 0.
    enemy['timer'] -= dt
    target = min(targets, key=lambda p: math.hypot(p['x'] - enemy['x'], p['z'] - enemy['z']))
    state = enemy['state']
    if state == 'windup':
        if enemy['timer'] <= 0:
            for hazard in enemy['hazards']:
                sim.emit('enemy_attack', x=hazard['x'], z=hazard['z'], element='shadow',
                         radius=hazard.get('r', hazard.get('length', 4.)), shape=hazard['shape'], enemy=enemy['id'])
            for p in targets:
                if any(inside_hazard(p['x'], p['z'], h) for h in enemy['hazards']):
                    sim.damage_player(p, enemy['damage'], enemy)
            enemy.update(state='recover', timer=RECOVER[enemy['phase']], hazards=[], vulnerable=True)
        return True
    if state in ('recover', 'stagger', 'phase_change'):
        if enemy['timer'] <= 0:
            enemy.update(state='idle', timer=.35, vulnerable=False, attack_name='')
        return True
    dx, dz = target['x'] - enemy['x'], target['z'] - enemy['z']
    enemy['yaw'] = math.atan2(dx, dz)
    distance = math.hypot(dx, dz)
    if distance > 6.5:
        speed = 2.3 * (.45 if enemy['slow'] > 0 else 1.)
        nx, nz = enemy['x'] + math.sin(enemy['yaw']) * speed * dt, enemy['z'] + math.cos(enemy['yaw']) * speed * dt
        if math.hypot(nx - enemy['home_x'], nz - enemy['home_z']) < 16.:
            enemy['x'], enemy['z'] = nx, nz
    if enemy['timer'] <= 0 and distance < 26.:
        pattern = PATTERNS[enemy['phase']]
        name, windup, damage = pattern[enemy['attack_index'] % len(pattern)]
        enemy.update(state='windup', timer=windup, windup=windup, attack_name=name, damage=damage,
                     attack_index=enemy['attack_index'] + 1, hazards=shapes(name, enemy, target),
                     attack_x=target['x'], attack_z=target['z'], vulnerable=False)
        sim.emit('windup', x=enemy['x'], z=enemy['z'], enemy=enemy['id'], duration=windup, name=name)
    return True


def damage_taken(sim, enemy, amount):
    """Phase change at half health; the recovery window takes extra damage."""
    if enemy['state'] == 'phase_change':
        return 0.
    if enemy.get('vulnerable'):
        amount *= VULNERABLE_BONUS
    half = enemy['max_hp'] * .5
    if enemy['phase'] == 1 and 0 < enemy['hp'] - amount <= half:
        enemy.update(phase=2, state='phase_change', timer=1.4, hazards=[], attack_name='', attack_index=0,
                     vulnerable=False)
        sim.emit('banner', x=enemy['x'], z=enemy['z'], title=PHASES[1], subtitle=TITLE + ' · fase 2')
        sim.emit('nova', x=enemy['x'], z=enemy['z'], element='shadow', radius=9.)
        return max(0., enemy['hp'] - half)
    return amount


def stagger(sim, enemy):
    if enemy['state'] != 'windup':
        return False
    enemy.update(state='stagger', timer=STAGGER_SECONDS, hazards=[], vulnerable=True, attack_name='Gestruikeld')
    sim.emit('stagger', x=enemy['x'], z=enemy['z'], enemy=enemy['id'], element='shadow')
    return True
