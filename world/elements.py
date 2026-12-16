"""Transient elemental magic. Fields belong to a caster, not to the world save."""
import math

from world.terrain import blocked

# Base duration and the character skill that extends it.
DURATIONS = {'fire': (2.8, 'offense'), 'water': (1.2, 'defense'),
             'earth': (4., 'defense'), 'air': (2., 'mobility')}
WALL_HALF_LENGTH = 3.4
WALL_HALF_DEPTH = .52
FIRE_RADIUS = 4.2
TIDE_RADIUS = 9.
WIND_RADIUS = 8.


def wall_intercepts(wall, start, end):
    """Test a line of sight against the face of the finite wall."""
    dx, dz = math.sin(wall['yaw']), math.cos(wall['yaw'])
    sx, sz = start['x']-wall['x'], start['z']-wall['z']
    ex, ez = end['x']-wall['x'], end['z']-wall['z']
    a, b = sx*dx+sz*dz, ex*dx+ez*dz
    if a*b >= 0:
        return False
    fraction = a/(a-b)
    side = (sx+(ex-sx)*fraction)*dz - (sz+(ez-sz)*fraction)*dx
    return abs(side) <= WALL_HALF_LENGTH


def inside_wall(wall, x, z, radius):
    dx, dz = math.sin(wall['yaw']), math.cos(wall['yaw'])
    x, z = x-wall['x'], z-wall['z']
    return (abs(x*dx+z*dz) < WALL_HALF_DEPTH+radius and
            abs(x*dz-z*dx) < WALL_HALF_LENGTH+radius)


def combo(sim, player, effect, point):
    sim.emit('element_combo', player=player['id'], element=player['character']['element'],
             x=point['x'], z=point['z'], art=effect)


def add_field(sim, player, yaw, distance, damage):
    character = player['character']
    element = character['element']
    duration, skill = DURATIONS[element]
    duration += .3 * character['skills'][skill]
    field = dict(owner=player['id'], element=element, start=sim.time, end=sim.time+duration,
                 x=player['x']+math.sin(yaw)*distance, z=player['z']+math.cos(yaw)*distance,
                 yaw=yaw, damage=damage)
    if element == 'fire':
        field['pulse'] = sim.time+.65
    sim.fields[player['id']] = field
    return field


def shatter(sim, player):
    wall = sim.fields.get(player['id'])
    if not wall or wall['element'] != 'earth' or math.hypot(wall['x']-player['x'], wall['z']-player['z']) > 12.:
        return
    del sim.fields[player['id']]
    combo(sim, player, 'shatter', wall)
    sim.area(player, wall['x'], wall['z'], 5.4, wall['damage']*1.25, 'earth', art='heavy')


def wind_step(sim, player):
    # A running vault can be chained into the Silkwing, or used to escape a vortex.
    player['vy'] = max(player['vy'], 8.4)
    vortex = sim.fields.get(player['id'])
    if vortex and vortex['element'] == 'air':
        if math.hypot(vortex['x']-player['x'], vortex['z']-player['z']) < WIND_RADIUS:
            combo(sim, player, 'lift', player)
            player['vy'] = 12.
            player['energy'] = min(100., player['energy']+12.)


def projectile_damage(sim, shot, enemy, owner):
    if shot['element'] == 'water' and shot['pierce'] and enemy['slow'] > 0:
        combo(sim, owner, 'freeze', enemy)
        if enemy['kind'] not in ('boss','final'):
            enemy['frozen'] = 1.65
        return shot['damage'] * 1.35
    if shot['element'] == 'fire':
        field = sim.fields.get(owner['id'])
        if field and math.hypot(field['x']-enemy['x'], field['z']-enemy['z']) <= FIRE_RADIUS:
            combo(sim, owner, 'ignite', enemy)
            return shot['damage'] * 1.55
    return shot['damage']


def step(sim, dt):
    for owner_id, field in tuple(sim.fields.items()):
        owner = sim.players.get(owner_id)
        if not owner or owner['hp'] <= 0 or owner.get('moon_flying') or sim.time >= field['end']:
            del sim.fields[owner_id]
            continue
        element = field['element']
        if element == 'earth':
            continue
        if element == 'fire':
            if sim.time < field['pulse']:
                continue
            field['pulse'] += .65
        if element == 'water':
            wave = TIDE_RADIUS*(sim.time-field['start'])/(field['end']-field['start'])
        for enemy in sim.enemies.values():
            if enemy['hp'] <= 0 or (enemy['id'] == 'rift' and len(sim.quest['seals']) < 3):
                continue
            dx, dz = field['x']-enemy['x'], field['z']-enemy['z']
            distance = math.hypot(dx, dz)
            if element == 'fire' and distance <= FIRE_RADIUS:
                sim.hurt_enemy(enemy, field['damage']*.16, owner, 'fire')
            elif element == 'water' and abs(wave-distance) < .86:
                enemy['slow'] = max(enemy['slow'], 2.45)
            elif element == 'air' and .85 < distance < WIND_RADIUS and enemy['kind'] not in ('boss','final'):
                # Tangential motion makes spirits spiral inward rather than stack at one point.
                pull = min(1., dt*6.8/distance)
                x = enemy['x']+(dx-.42*dz)*pull
                z = enemy['z']+(dz+.42*dx)*pull
                if not blocked(x,z,.65) and not sim.wall_at(x,z):
                    enemy.update(x=x, z=z)
