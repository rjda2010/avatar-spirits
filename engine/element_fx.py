"""Element-specific visuals for projectiles, arts and particles.

Every element has its own language:
  fire  - flames, embers and smoke; the advanced art is jagged lightning
  water - a whipping water orb, ice lances, splashes, tidal swirls and rain
  earth - real tumbling boulders, rock spikes that burst from the ground, dust,
          stone armour plates and a storm of metal shards
  air   - spiralling wind streaks, turning wind rings, vortices and tornadoes
Sprite modes: 0 flame, 1 smoke, 2 droplet, 3 wind streak, 4 spark, 5 dust, 6 wind ring, 7 electric.
"""
import math
from world.terrain import height
from world.elements import FIRE_RADIUS, TIDE_RADIUS, WALL_HALF_LENGTH

FLAME, SMOKE, DROP, STREAK, SPARK, DUST, SWIRL, ELECTRIC = range(8)
ROCK = (.74, .66, .54)
DARK_ROCK = (.55, .49, .40)
METAL = (.70, .72, .74)
ICE = (.78, .95, 1.)
WATER = (.36, .72, 1.)
WIND = (.90, 1., .96)
GOLDEN = 2.39996


def _hash(n):
    """Deterministic 0..1 noise so effects do not shimmer between frames."""
    v = math.sin(n * 12.9898 + 78.233) * 43758.5453
    return v - math.floor(v)


def beam(r, a, b, width, color, glow=1.):
    """A cylinder from point a to point b."""
    dx, dy, dz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    length = math.sqrt(dx * dx + dy * dy + dz * dz)
    if length < 1e-4:
        return
    dx, dy, dz = dx / length, dy / length, dz / length
    pitch = math.asin(max(-1., min(1., dz)))
    roll = math.atan2(-dx, dy)
    r.add('cylinder', ((a[0] + b[0]) * .5, (a[1] + b[1]) * .5, (a[2] + b[2]) * .5),
          (width, length * .5, width), color, glow=glow, pitch=pitch, roll=roll)


def _count(r, n):
    return max(1, int(n * r.preset['effects']))


def fields(r, snapshot, t, near, lights):
    """Render the same field bounds, lifespan and wavefront as the host."""
    now = snapshot['time']
    for field in snapshot.get('fields', ()):
        x, z = field['x'], field['z']
        if not near(x, z, 90):
            continue
        age = max(0., now-field['start'])
        left = field['end']-now
        if left <= 0:
            continue
        progress = age/(field['end']-field['start'])
        strength = min(1., age*5.+.05, left*3.5)
        element = field['element']
        if element == 'earth':
            _wall(r, x, z, field['yaw'], strength, t)
            color = (.92, .57, .15)
        elif element == 'water':
            _wave(r, x, z, progress*TIDE_RADIUS, strength, t)
            color = (.18, .58, 1.15)
        elif element == 'fire':
            _embers(r, x, z, strength, t)
            color = (1.55, .28, .04)
            strength *= .94 + .06*math.sin(13*t)
        else:
            _funnel(r, x, height(x,z), z, t, 1.-strength, 5., 5., _count(r, 48), 8.)
            color = (.33, .85, .72)
        lights.append((x, height(x,z)+1.2, z, 8., tuple(c*strength for c in color)))

    for enemy in snapshot['enemies']:
        if not enemy.get('frozen') or enemy['hp'] <= 0:
            continue
        x, z = enemy['x'], enemy['z']
        if not near(x, z, 65):
            continue
        strength = min(1., enemy['frozen']*4)
        for i in range(7):
            angle = i*math.tau/7
            h = (.64+.52*_hash(i))*strength
            point = (x+.77*math.sin(angle), height(x,z)+h*.83, z+.77*math.cos(angle))
            r.add('shard', point, (.38,h,.32), ICE, angle, glow=.32, pitch=.2)
        r.add('flat_ring',(x,height(x,z)+.16,z),(1.2,.09,1.2),WATER,glow=.52)


def _wall(r, x, z, yaw, strength, t):
    # Broad, staggered hexagonal slabs. The descending center leaves the target visible.
    cs, sn = math.cos(yaw), math.sin(yaw)
    for i in range(-4, 5):
        side = i*WALL_HALF_LENGTH/4.5
        px, pz = x+side*cs, z-side*sn
        ground = height(px,pz)
        size = (.67+.38*abs(i)/4+.12*_hash(i+3))*strength
        r.add('basalt',(px,ground+size-.19,pz),(.53,size+.22,.52),DARK_ROCK,yaw,glow=-14)
        r.add('basalt',(px,ground+size*2,pz),(.545,.052,.54),(.99,.62,.18),yaw,glow=.48)
        r.add('boulder',(px,ground+size*2+.12,pz),(.55,.29*strength,.51),ROCK,yaw+i*.17)
        if i%2 == 0:
            rise = (t*.58+i*.36)%1.
            point = (px-.57*sn,ground+size*2+.21+rise*.68,pz-.57*cs)
            r.sprites.add(point,(.11,.16),(.94,.66,.28),SPARK,.68*(1.-rise))


def _wave(r, x, z, radius, strength, t):
    if radius < .05:
        return
    count = max(20, _count(r, 44))
    last = None
    for i in range(count+1):
        angle = i*math.tau/count
        px, pz = x+math.sin(angle)*radius, z+math.cos(angle)*radius
        crest = strength*(.55+.18*math.sin(angle*5-t*5)+.1*math.cos(angle*8+t*4))
        point = (px,height(px,pz)+crest,pz)
        if last:
            beam(r,last,point,.13*strength,WATER,.46*strength)
            r.sprites.add((px,point[1]+.17*_hash(i),pz),(.18,.32),ICE,DROP,strength)
        last = point


def _embers(r, x, z, strength, t):
    count = _count(r, 27)
    for i in range(count):
        radius = FIRE_RADIUS*(1. if i%2 else math.sqrt(_hash(i+2)))
        px, pz = x+math.sin(i*GOLDEN)*radius, z+math.cos(i*GOLDEN)*radius
        y = height(px,pz)
        size = (.29+.44*_hash(i))*strength
        flicker = 1.+.27*math.sin(t*7.+i*8)
        size *= .9+.23*math.sin(t*4.5+i*2.7)
        r.sprites.add((px,y+.42*size,pz),(size*1.13,size*flicker),(1.,.36,.06),FLAME,strength*.76)
        age = (t*.64+_hash(i))%1.
        r.sprites.add((px+.44*age,y+.3+age*1.6,pz),(.08,.14),(1.,.72,.23),SPARK,strength*(1.-age))


# --------------------------------------------------------------------- projectiles

def projectiles(r, items, t):
    for s in items:
        el = s['element']
        x, y, z, dx, dz = s['x'], s['y'], s['z'], s['dx'], s['dz']
        yaw = math.atan2(dx, dz)
        seed = s.get('id', 0) * 1.618
        if el == 'earth':
            _boulder(r, x, y, z, dx, dz, yaw, s, t, seed)
        elif el == 'fire':
            _fireball(r, x, y, z, dx, dz, t, seed)
        elif el == 'water':
            if s.get('pierce'):
                _ice_lance(r, x, y, z, dx, dz, yaw, t, seed)
            else:
                _water_orb(r, x, y, z, dx, dz, yaw, t, seed)
        else:
            _air_ball(r, x, y, z, dx, dz, t, seed)


def _boulder(r, x, y, z, dx, dz, yaw, s, t, seed):
    # A real rock: thrown in a shallow arc and tumbling end over end.
    age = 1.2 - s.get('life', 1.2)
    y += math.sin(min(1., age / 1.2) * math.pi) * .75 - .25
    spin = t * 11. + seed
    size = .52
    r.add('boulder', (x, y, z), (size, size * .82, size * .9), ROCK, yaw + seed, pitch=spin, roll=spin * .55)
    # Amber mineral splinters peel away from the rolling core.
    for i in range(_count(r, 7)):
        angle = spin + i * GOLDEN
        radius = .43 + .26 * _hash(i + seed)
        side = radius * math.cos(angle)
        trail = .15 + .18*i
        point = (x - dx*trail + dz*side, y + radius*math.sin(angle), z - dz*trail - dx*side)
        r.add('shard', point, (.04,.12,.04), (1.,.61,.16), yaw, pitch=angle, glow=.65)
    for i in range(_count(r, 4)):
        k = .55 + i * .5
        jitter = (_hash(seed + i) - .5) * .5
        px, pz = x - dx * k + dz * jitter, z - dz * k - dx * jitter
        pebble = .13 - i * .02
        r.add('boulder', (px, y - .15 - i * .12, pz), (pebble, pebble * .8, pebble), DARK_ROCK, seed + i, pitch=spin * 1.3 + i, roll=spin)
        r.sprites.add((px, y - .25, pz), (.55 + i * .22, .5 + i * .2), (.56, .48, .36), DUST, .55 - i * .1)


def _fireball(r, x, y, z, dx, dz, t, seed):
    r.add('sphere', (x, y, z), (.17, .17, .17), (1., .82, .45), glow=1.)
    r.sprites.add((x+dx*.22,y,z+dz*.22), (.63,.49), (1.,.77,.35), SPARK, .96)
    # The whorl expands and cools away from the hot inner jet.
    for i in range(_count(r, 12)):
        angle = t*10. + seed - i*1.14
        trail = i*.19
        radius = .18 + trail*.13
        side = math.sin(angle)*radius
        point = (x-dx*trail+dz*side, y+radius*math.cos(angle), z-dz*trail-dx*side)
        r.sprites.add(point, (.11,.13), (1.,.60-.16*trail,.065), SPARK, .94-.29*trail)
    for i in range(_count(r, 7)):
        k = i * .26
        wob = math.sin(t * 23 + i * 1.9 + seed) * .07
        size = .62 - i * .07
        r.sprites.add((x - dx * k + dz * wob, y + .05 * i, z - dz * k - dx * wob), (size * .85, size * 1.25), (1., .45, .05), FLAME, 1. - i * .1)
    r.sprites.add((x - dx * 2.1, y + .35, z - dz * 2.1), (.75, .75), (.2, .2, .2), SMOKE, .7)


def _water_orb(r, x, y, z, dx, dz, yaw, t, seed):
    wobble = math.sin(t * 19 + seed) * .06
    r.add('sphere', (x, y, z), (.30 + wobble, .30 - wobble, .52), WATER, yaw, glow=.35)
    r.add('ring', (x, y, z), (.42, .42, .55), (.62, .90, 1.), yaw, glow=.45, roll=t * 9.)
    r.add('ring', (x-dx*.29,y,z-dz*.29), (.46,.46,.39), ICE, yaw, pitch=.68, roll=-t*8., glow=.66)
    r.sprites.add((x-dx*.95,y,z-dz*.95), (.84,.63), WATER, DUST, .39)
    for i in range(_count(r, 7)):
        k = .35 + i * .22
        a = t * 14 + i * 2.1 + seed
        px = x - dx * k + dz * math.cos(a) * .22
        pz = z - dz * k - dx * math.cos(a) * .22
        r.sprites.add((px, y + math.sin(a) * .22, pz), (.11, .17), (.55, .85, 1.), DROP, .9 - i * .1)


def _ice_lance(r, x, y, z, dx, dz, yaw, t, seed):
    # Pitch pi/2 turns the cone's tip along the direction of flight.
    r.add('shard', (x, y, z), (.17, 1.05, .17), ICE, yaw, glow=.55, pitch=math.pi / 2, roll=t * 5.)
    r.add('shard', (x - dx * .6, y, z - dz * .6), (.26, .45, .26), (.62, .86, 1.), yaw, glow=.4, pitch=-math.pi / 2, roll=-t * 5.)
    for i in range(_count(r, 4)):
        offset = 1. + i*.49
        r.sprites.add((x-dx*offset,y,z-dz*offset), (.41+i*.14,.38+i*.12), ICE, DUST, .43-i*.09)
    for i in range(_count(r, 6)):
        k = .8 + i * .35
        side = (_hash(seed + i * 3) - .5) * .5
        lift = (_hash(seed + i * 7) - .5) * .4
        r.sprites.add((x - dx * k + dz * side, y + lift, z - dz * k - dx * side), (.08, .08), (.9, .98, 1.), SPARK, .8 - i * .12)


def _air_ball(r, x, y, z, dx, dz, t, seed):
    yaw = math.atan2(dx, dz)
    for i in range(_count(r, 3)):
        offset = .52*i
        radius = .30 + .18*i
        r.add('ring', (x-dx*offset,y,z-dz*offset), (radius,radius*.76,.24),
              (.58,1.,.84), yaw, pitch=.28, roll=t*8.+i*1.4, glow=.57-i*.14)
    r.sprites.add((x, y, z), (.8, .8), WIND, SWIRL, .8)
    r.sprites.add((x - dx * .5, y, z - dz * .5), (1.05, 1.05), WIND, SWIRL, .35)
    perp = (dz, -dx)
    for i in range(_count(r, 8)):
        a = t * 16 + i * math.tau / 8 + seed
        k = i * .13
        px = x - dx * k + perp[0] * math.cos(a) * .48
        pz = z - dz * k + perp[1] * math.cos(a) * .48
        r.sprites.add((px, y + math.sin(a) * .48, pz), (.45, .09), WIND, STREAK, .75 - i * .07)


# --------------------------------------------------------------------- arts

def spells(r, items, t):
    for spell in items:
        x, z = spell['x'], spell['z']
        y = height(x, z)
        age = spell['duration'] - spell['life']
        progress = min(1., age / spell['duration'])
        el = spell.get('element', 'air')
        kind = spell['kind']
        if kind == 'nova':
            art = spell.get('art')
            handler = {
                ('fire', 'heavy'): _flame_wave, ('fire', 'ability'): _flame_dash, ('fire', 'ultimate'): _lightning,
                ('water', 'lance'): _ice_burst, ('water', 'ability'): _tidal_guard, ('water', 'ultimate'): _healing_rain,
                ('earth', 'heavy'): _ground_slam, ('earth', 'ability'): _stone_armor, ('earth', 'ultimate'): _metal_storm,
                ('air', 'heavy'): _vortex, ('air', 'ability'): _wind_step, ('air', 'ultimate'): _tempest,
            }.get((el, art))
            if handler:
                handler(r, spell, x, y, z, age, progress, t)
            else:
                _legacy_nova(r, spell, x, y, z, age, progress, el)
        elif kind == 'dash':
            _dodge(r, spell, x, y, z, age, progress, el, t)
        elif kind == 'cast':
            _cast(r, spell, x, y, z, progress, el)
        elif kind in ('perfect_dodge', 'counterstrike'):
            col = spell['color']
            scale = (.75 + progress * 4.4) if kind == 'counterstrike' else (.35 + progress * 2.2)
            r.add('flat_ring', (x, y + .20, z), (scale, .16, scale), col, glow=1. - progress * .67)
            r.add('flat_ring', (x, y + .29, z), (scale * .83, .08, scale * .83), (.96, .80, .47), glow=.67)
        elif kind in ('archive_bell', 'archive_impact'):
            from world.terrain import ARCHIVE_LEVEL
            radius = spell.get('radius', 2) * (.18 + .82 * progress)
            r.add('flat_ring', (x, max(y, ARCHIVE_LEVEL) + .18, z), (radius, .22, radius),
                  (.47, .93, .83) if kind == 'archive_bell' else (1., .63, .24), glow=1. - progress * .45)
        elif kind == 'element_combo':
            burst = max(0., 1.-age/.23)
            if burst:
                r.sprites.add((x,y+1.6,z), (2.8, .36), spell['color'], STREAK, burst)
                r.sprites.add((x,y+1.6,z), (.54, 1.22), spell['color'], SPARK, burst)
        elif kind == 'hit':
            _impact(r, spell, x, y, z, progress, el, t)
        elif kind == 'block':
            _guard_flash(r, spell, x, y, z, progress, el, t)
        elif kind == 'whiff':
            _fizzle(r, spell, x, y, z, progress, el)
        elif kind == 'stagger':
            for i in range(6):
                a = t * 4 + i * math.tau / 6
                r.add('cone', (x + math.sin(a) * 1.1, y + 3.6 + .2 * math.sin(t * 9 + i), z + math.cos(a) * 1.1),
                      (.09, .22, .09), (1., .88, .45), a, glow=1. - progress * .5)
            r.add('flat_ring', (x, y + .2, z), (1.4 + progress, .14, 1.4 + progress), (1., .86, .45), glow=.9 * (1 - progress))


def _impact(r, spell, x, y, z, progress, el, t):
    """A hit reads instantly by shape: a fire starburst, a water crown, stone shards, a wind spiral."""
    fade = 1. - progress
    big = spell.get('finisher') or spell.get('value', 0) >= 60
    k = 1.35 if big else 1.
    h = y + 1.6
    seed = spell.get('id', 0) * .731
    if el == 'fire':
        r.add('flat_ring', (x, y + .15, z), ((.6 + progress * 2.2) * k,) * 3, (1., .55, .12), glow=fade)
        for i in range(_count(r, 8)):
            a = seed + i * math.tau / 8
            d = (.3 + progress * 1.6) * k
            r.sprites.add((x + math.sin(a) * d, h + math.cos(a * 1.7) * .4 * progress, z + math.cos(a) * d),
                          (.32 * fade + .05, .55 * fade + .05), (1., .45, .06), FLAME, fade)
        r.sprites.add((x, h, z), (1.3 * k * fade + .1, 1.3 * k * fade + .1), (1., .7, .3), SPARK, fade)
    elif el == 'water':
        for j, delay in enumerate((0., .25)):
            q = max(0., progress - delay) / (1. - delay)
            if q <= 0:
                continue
            ring = (.4 + q * 2.4) * k
            r.add('thin_ripple', (x, y + .12 + j * .02, z), (ring, 1., ring), (.62, .90, 1.), glow=.8 * (1 - q), alpha=1.)
        for i in range(_count(r, 10)):
            a = seed + i * math.tau / 10
            d = .5 + progress * .9
            r.sprites.add((x + math.sin(a) * d, h - .6 + math.sin(progress * math.pi) * 1.3, z + math.cos(a) * d),
                          (.10, .17), (.55, .86, 1.), DROP, fade)
    elif el == 'earth':
        for i in range(_count(r, 6)):
            a = seed + i * GOLDEN
            d = .3 + progress * 1.8 * k
            lift = math.sin(progress * math.pi) * 1.2
            size = (.10 + .06 * _hash(seed + i)) * k
            r.add('boulder', (x + math.sin(a) * d, h - .8 + lift, z + math.cos(a) * d), (size, size * .8, size), DARK_ROCK,
                  a, pitch=progress * 7 + i, roll=progress * 5)
        r.add('flat_ring', (x, y + .1, z), ((.5 + progress * 1.4) * k,) * 3, (.62, .52, .36), glow=.3 * fade)
        r.sprites.add((x, y + .5, z), (1.6 * k, 1.1 * k), (.55, .47, .34), DUST, fade * .7)
    else:
        spin = t * 9.
        r.sprites.add((x, h, z), ((.5 + progress * 2.) * k,) * 2, WIND, SWIRL, fade * .8)
        for i in range(_count(r, 6)):
            a = spin + i * math.tau / 6
            d = .4 + progress * 1.5
            r.sprites.add((x + math.sin(a) * d, h + (i - 3) * .12, z + math.cos(a) * d), (.55, .08), WIND, STREAK, fade * .8)


def _guard_flash(r, spell, x, y, z, progress, el, t):
    """Blocking flashes the defender's own element between them and the blow."""
    fade = 1. - progress
    h = y + 1.4
    if el == 'earth':
        for i in range(5):
            a = i * math.tau / 5 + progress
            r.add('boulder', (x + math.sin(a) * .9, h + (i % 2) * .4, z + math.cos(a) * .9), (.32, .26, .12),
                  (.80, .72, .58), a, glow=.25 * fade)
    elif el == 'water':
        for k in range(3):
            r.add('ring', (x, h, z), (1.2 + progress * .4, 1.4 + progress * .4, 1.2 + progress * .4), (.55, .88, 1.),
                  t * 3. + k * 1.05, glow=.7 * fade, roll=k * .9)
    elif el == 'fire':
        for i in range(_count(r, 7)):
            a = i * math.tau / 7
            r.sprites.add((x + math.sin(a) * 1.0, h - .5, z + math.cos(a) * 1.0), (.35, 1.1 * fade + .1), (1., .4, .05), FLAME, fade)
    else:
        r.sprites.add((x, h, z), (2.2 + progress, 2.2 + progress), WIND, SWIRL, fade * .7)
    r.add('ring', (x, h, z), (1.3, 1.3, 1.3), (1., .97, .85), t * 2., glow=fade, pitch=math.pi / 2)


def _fizzle(r, spell, x, y, z, progress, el):
    """A miss is quiet: a small grey-tinted puff where the art gave out."""
    fade = (1. - progress) * .6
    tint = {'fire': (.45, .40, .38), 'water': (.50, .62, .70), 'earth': (.55, .50, .42)}.get(el, (.78, .84, .82))
    r.sprites.add((x, y + 1.9 + progress * .6, z), (.6 + progress, .6 + progress), tint,
                  SMOKE if el == 'fire' else (DUST if el in ('earth', 'water') else SWIRL), fade)


def _caster(spell, x, z):
    yaw = spell.get('yaw')
    cx, cz = spell.get('cx', x), spell.get('cz', z)
    if yaw is None:
        yaw = math.atan2(x - cx, z - cz) if (x - cx) ** 2 + (z - cz) ** 2 > .01 else 0.
    return cx, cz, yaw


# Fire ---------------------------------------------------------------

def _flame_wave(r, spell, x, y, z, age, progress, t):
    # A fan of fire rolling forward from the caster.
    cx, cz, yaw = _caster(spell, x, z)
    reach = spell.get('radius', 7.5) * 1.25
    front = 1. + reach * min(1., progress * 1.7)
    rows = _count(r, 8)
    for row in range(rows):
        dist = 1.1 + row * (reach / rows)
        if dist > front:
            break
        fade = (1. - progress) * (1. - max(0., dist - front + 2.) / 2.5)
        width = 1 + row // 2
        for col in range(-width, width + 1):
            a = yaw + col * (.55 / max(1, width))
            px, pz = cx + math.sin(a) * dist, cz + math.cos(a) * dist
            size = .55 + row * .09
            flick = .85 + .3 * _hash(row * 13 + col + int(age * 20))
            r.sprites.add((px, height(px, pz) + size * .9, pz), (size * .8, size * 1.8 * flick), (1., .4, .04), FLAME, max(.1, fade))
    r.add('flat_ring', (cx + math.sin(yaw) * 2, y + .12, cz + math.cos(yaw) * 2), (1.2 + progress * 2.5, .1, 1.2 + progress * 2.5),
          (1., .45, .12), glow=.9 * (1 - progress))


def _flame_dash(r, spell, x, y, z, age, progress, t):
    cx, cz, yaw = _caster(spell, x, z)
    steps = _count(r, 12)
    for i in range(steps):
        f = i / steps
        px, pz = cx + (x - cx) * f, cz + (z - cz) * f
        size = .5 + .25 * _hash(i * 7.1)
        r.sprites.add((px, height(px, pz) + .55, pz), (size, size * 2.1), (1., .38, .04), FLAME, (1 - progress) * (.5 + .5 * f))
    ring = 1. + progress * spell.get('radius', 5)
    r.add('flat_ring', (x, y + .15, z), (ring, .12, ring), (1., .5, .15), glow=1. - progress)


def _lightning(r, spell, x, y, z, age, progress, t):
    # Jagged bolts that re-strike a few times, with a blue glow where they land.
    rad = spell.get('radius', 13) * .55
    bolts = max(3, _count(r, 6))
    flicker = int(age * 14)
    for b in range(bolts):
        if (flicker + b) % 3 == 2 or progress > .9:
            continue
        seed = b * 31.7 + flicker * 3.3
        tx = x + (_hash(seed) - .5) * rad * 2
        tz = z + (_hash(seed + 1) - .5) * rad * 2
        ground = height(tx, tz)
        top = (tx + (_hash(seed + 2) - .5) * 3, ground + 15., tz + (_hash(seed + 3) - .5) * 3)
        prev = top
        segments = 9
        for s in range(1, segments + 1):
            f = s / segments
            jag = (1 - f) * 1.1 + .25
            point = (top[0] + (tx - top[0]) * f + (_hash(seed + s * 5) - .5) * jag,
                     top[1] + (ground - top[1]) * f,
                     top[2] + (tz - top[2]) * f + (_hash(seed + s * 9) - .5) * jag)
            if s == segments:
                point = (tx, ground + .05, tz)
            beam(r, prev, point, .07, (.30, .46, 1.), .85)
            if s % 3 == 0:
                r.sprites.add(point, (.9, .9), (.6, .8, 1.), ELECTRIC, .8)
                # A short fork off the main bolt.
                fork = (point[0] + (_hash(seed + s) - .5) * 2.4, point[1] - 1.6, point[2] + (_hash(seed + s + .5) - .5) * 2.4)
                beam(r, point, fork, .04, (.28, .42, 1.), .85)
            prev = point
        r.sprites.add((tx, ground + .4, tz), (2.4, 2.4), (.6, .8, 1.), ELECTRIC, 1.)
        r.add('flat_ring', (tx, ground + .1, tz), (1.4, .1, 1.4), (.55, .75, 1.), glow=1.)
    scorch = rad * (.4 + .6 * progress)
    r.add('flat_ring', (x, y + .1, z), (scorch, .12, scorch), (.6, .8, 1.), glow=.8 * (1 - progress))


# Water --------------------------------------------------------------

def _ice_burst(r, spell, x, y, z, age, progress, t):
    # Frost crystals grow around the caster as the ice lance leaves.
    grow = math.sin(min(1., progress * 1.4) * math.pi)
    spikes = _count(r, 9)
    for i in range(spikes):
        a = i * math.tau / spikes + .3
        dist = 1.4 + .3 * _hash(i)
        px, pz = x + math.sin(a) * dist, z + math.cos(a) * dist
        tall = (.45 + .4 * _hash(i + 4)) * grow
        r.add('shard', (px, height(px, pz) + tall * .6, pz), (.14, tall + .01, .14), ICE, a, glow=.35,
              pitch=math.sin(a) * .35, roll=-math.cos(a) * .35)
    ring = .8 + progress * 2.6
    r.add('flat_ring', (x, y + .12, z), (ring, .1, ring), (.62, .92, 1.), glow=.7 * (1 - progress))


def _tidal_guard(r, spell, x, y, z, age, progress, t):
    # A rising spiral of water that wraps around the caster.
    drops = _count(r, 36)
    for i in range(drops):
        f = i / drops
        a = f * math.tau * 3 + age * 7
        radius = 1.25 + .25 * math.sin(f * 9 + age * 4)
        h = f * 3.2 * min(1., progress * 2.5)
        r.sprites.add((x + math.sin(a) * radius, y + .2 + h, z + math.cos(a) * radius), (.16, .24), (.5, .85, 1.), DROP, (1 - progress) * .95)
    for k in range(2):
        ring = 1.3 + k * .35
        r.add('ring', (x, y + .9 + k * .8, z), (ring, ring, .8), WATER, age * 3 + k, glow=.45 * (1 - progress), pitch=math.pi / 2)


def _healing_rain(r, spell, x, y, z, age, progress, t):
    rad = spell.get('radius', 13) * .75
    fade = min(1., (1 - progress) * 3.)
    clouds = _count(r, 9)
    for i in range(clouds):
        a = i * GOLDEN
        d = rad * math.sqrt((i + .5) / clouds)
        r.sprites.add((x + math.sin(a) * d, y + 9.5 + _hash(i) * 1.2, z + math.cos(a) * d), (4.5, 2.6), (.3, .35, .4), SMOKE, fade)
    drops = _count(r, 110)
    for i in range(drops):
        a = i * GOLDEN
        d = rad * math.sqrt(_hash(i * 1.37))
        px, pz = x + math.sin(a) * d, z + math.cos(a) * d
        phase = (age * 1.9 + _hash(i * 2.11)) % 1.
        ground = height(px, pz)
        r.sprites.add((px, ground + 9. - phase * 9., pz), (.045, .45), (.6, .85, 1.), DROP, .85 * fade)
        if phase > .9 and i % 3 == 0:
            ripple = .15 + (phase - .9) * 6
            r.add('flat_ring', (px, ground + .08, pz), (ripple, .06, ripple), (.6, .9, 1.), glow=.6 * fade)
    for i in range(_count(r, 14)):
        a = i * GOLDEN + age
        d = rad * .6 * _hash(i * 3.3)
        rise = (age * .8 + _hash(i)) % 1.
        r.sprites.add((x + math.sin(a) * d, y + .3 + rise * 2.5, z + math.cos(a) * d), (.12, .12), (.6, 1., .75), SPARK, (1 - rise) * fade)


# Earth --------------------------------------------------------------

def _ground_slam(r, spell, x, y, z, age, progress, t):
    # Rings of rock spikes tear out of the ground and sink back.
    rad = spell.get('radius', 7.5)
    for ring in range(3):
        start = ring * .14
        local = (progress - start) / .6
        if local <= 0 or local >= 1:
            continue
        rise = math.sin(local * math.pi)
        spikes = _count(r, 8 + ring * 5)
        dist = rad * (.28 + ring * .3)
        for i in range(spikes):
            a = i * math.tau / spikes + ring * .7 + _hash(i + ring * 10) * .3
            px, pz = x + math.sin(a) * dist, z + math.cos(a) * dist
            tall = (1.5 - ring * .3) * (.75 + .5 * _hash(i * 3 + ring)) * rise
            lean = .35 * (_hash(i + ring * 5) - .5)
            r.add('rock_spike', (px, height(px, pz) + tall * .5 - .15, pz), (.42, tall * .65 + .05, .42), ROCK, a,
                  pitch=math.cos(a) * .3 + lean, roll=-math.sin(a) * .3)
    crack = rad * (.3 + .7 * min(1., progress * 1.6))
    r.add('flat_ring', (x, y + .1, z), (crack, .14, crack), (.45, .36, .24), glow=.0)
    r.add('flat_ring', (x, y + .12, z), (crack * .6, .1, crack * .6), (.85, .62, .30), glow=.5 * (1 - progress))


def _stone_armor(r, spell, x, y, z, age, progress, t):
    # Slabs rip out of the ground and fly in to cover the caster.
    slabs = _count(r, 8)
    pull = min(1., progress * 2.2)
    ease = pull * pull * (3 - 2 * pull)
    for i in range(slabs):
        a = i * math.tau / slabs + ease * 1.2
        dist = 3.2 - 2.45 * ease
        px, pz = x + math.sin(a) * dist, z + math.cos(a) * dist
        h = height(px, pz) + .1 + ease * (.9 + (i % 3) * .45)
        if progress > .7:
            continue  # The plates now sit on the body (drawn with the character).
        r.add('boulder', (px, h, pz), (.38, .16, .32), ROCK, a, pitch=1.2 * (1 - ease), roll=.4)
    ring = 3.2 * (1 - ease) + .6
    r.add('flat_ring', (x, y + .1, z), (ring, .12, ring), (.55, .45, .30), glow=.0)


def _metal_storm(r, spell, x, y, z, age, progress, t):
    # Spinning metal shards circle the target and then rain down.
    rad = spell.get('radius', 13) * .62
    shards = _count(r, 46)
    for i in range(shards):
        f = (i + .5) / shards
        a = i * GOLDEN + age * (3.2 + f * 2)
        d = rad * (.25 + .75 * math.sqrt(f))
        fall = max(0., min(1., (progress - .35 - _hash(i) * .3) / .35))
        h = (2.2 + 4. * _hash(i * 1.9)) * (1 - fall) + .25
        px, pz = x + math.sin(a) * d, z + math.cos(a) * d
        spin = age * 13 + i
        # Negative glow -5 selects the metallic shading.
        r.add('cube', (px, height(px, pz) + h, pz), (.06, .38, .13), METAL, a + spin, glow=-5, pitch=spin * .7, roll=spin * .4)
    _ground_slam(r, {**spell, 'radius': rad * 1.15}, x, y, z, age, min(1., progress * 1.2), t)


# Air ----------------------------------------------------------------

def wind_ribbon():
    """A tapered strip winding around a widening column of air."""
    import numpy as np
    from engine.geometry import triangle
    rows = []
    def point(u,edge):
        a = u*math.tau*1.35
        width = .010*math.sin(math.pi*u)**.7
        radius = .22+.78*u**1.4+width*edge
        return (radius*math.sin(a), u+width*edge, radius*math.cos(a))
    for i in range(72):
        a,b = i/72.,(i+1)/72.
        left,right = point(a,-1),point(a,1)
        tip,base = point(b,-1),point(b,1)
        color = (.59+.41*a,.85+.15*a,.95)
        triangle(rows,left,right,base,color)
        triangle(rows,left,base,tip,color)
    return np.array(rows,dtype='f4')


def _funnel(r, x, y, z, age, progress, rad, tall, count, spin):
    strength = max(0.,1.-progress)
    if strength<.025:
        return
    for i in range(2):
        extent = (.56+rad*.44)*(1.-i*.13)
        r.add('wind_ribbon',(x,y+.12,z),(extent,tall*strength**.35,extent),WIND,
              age*spin*.42+i*math.pi,glow=.52*strength)
    count = max(8,count//2)
    for i in range(count):
        f = i / count
        h = f * tall
        radius = (.5 + f * rad * .45) * (1 - progress * .25)
        a = f * math.tau * 5 + age * spin
        size = .29 + f * .49
        r.sprites.add((x + math.sin(a) * radius, y + .2 + h, z + math.cos(a) * radius), (size, size * .14), WIND, STREAK,
                      (1 - progress) * (.25 + .35 * (1 - f)))


def _vortex(r, spell, x, y, z, age, progress, t):
    rad = spell.get('radius', 9)
    _funnel(r, x, y, z, age, progress, rad, 6.5, _count(r, 55), 9.)
    for k in range(3):
        ring = rad * (.12 + .1 * k) * (1 - progress * .4)
        r.sprites.add((x, y + .4 + k * 1.1, z), (ring * 2, ring * .8), WIND, SWIRL, (1 - progress) * .35)
    for i in range(_count(r, 12)):
        a = i * GOLDEN + age * 6
        d = rad * .5 * _hash(i)
        r.add('cone', (x + math.sin(a) * d, y + .3 + _hash(i * 2) * 3 * (1 - progress), z + math.cos(a) * d),
              (.12, .03, .09), (.45, .62, .30), a * 3, pitch=age * 8 + i)  # Leaves caught in the wind.


def _wind_step(r, spell, x, y, z, age, progress, t):
    cx, cz, yaw = _caster(spell, x, z)
    steps = _count(r, 14)
    for i in range(steps):
        f = i / steps
        px, pz = cx + (x - cx) * f, cz + (z - cz) * f
        offset = (_hash(i * 2.7) - .5) * 1.4
        r.sprites.add((px + math.cos(yaw) * offset, height(px, pz) + .5 + _hash(i) * 1.8, pz - math.sin(yaw) * offset),
                      (1.3, .14), WIND, STREAK, (1 - progress) * .6)
    ring = .8 + progress * 3
    r.sprites.add((x, y + 1.1, z), (ring, ring), WIND, SWIRL, (1 - progress) * .45)


def _tempest(r, spell, x, y, z, age, progress, t):
    rad = spell.get('radius', 13)
    _funnel(r, x, y, z, age, progress * .8, rad * .8, 11., _count(r, 80), 6.)
    for k in range(4):
        ring = rad * (.14 + .08 * k)
        r.sprites.add((x, y + .5 + k * 2.6, z), (ring * 2, ring * .6), WIND, SWIRL, (1 - progress) * .3)
    for i in range(_count(r, 10)):
        a = i * math.tau / 10 + age * 1.2
        r.sprites.add((x + math.sin(a) * rad * .55, y + 11.5, z + math.cos(a) * rad * .55), (5., 2.6), (.55, .6, .62), SMOKE, 1 - progress)


def _legacy_nova(r, spell, x, y, z, age, progress, el):
    """Enemy (shadow) shockwaves and anything without a dedicated art."""
    col = spell['color']
    rad = spell.get('radius', 2)
    if el == 'shadow':
        for j in range(_count(r, 95)):
            f = j / 95
            angle = f * math.tau * 3 + age * 9
            radius = rad * (.35 + .55 * f) * (1 - progress * .4)
            r.add('sphere', (x + math.sin(angle) * radius, y + .2 + f * 4, z + math.cos(angle) * radius), (.09, .055, .09), col, glow=.6)
        r.add('flat_ring', (x, y + .3, z), (rad * progress, .2, rad * progress), col, glow=.6)
        return
    ring = rad * (.4 + .6 * progress)
    r.add('flat_ring', (x, y + .15, z), (ring, .15, ring), col, glow=.8 * (1 - progress))


# Dodge and cast -------------------------------------------------------

def _dodge(r, spell, x, y, z, age, progress, el, t):
    yaw = spell.get('yaw', 0.)
    if el == 'fire':
        for i in range(_count(r, 7)):
            d = i * .45
            px, pz = x + math.sin(yaw) * d, z + math.cos(yaw) * d
            r.sprites.add((px, height(px, pz) + .4, pz), (.45, .9), (1., .4, .05), FLAME, (1 - progress) * (1 - i / 8))
    elif el == 'water':
        ring = .5 + progress * 2.2
        r.add('flat_ring', (x, y + .1, z), (ring, .08, ring), (.55, .85, 1.), glow=.7 * (1 - progress))
        for i in range(_count(r, 14)):
            a = i * math.tau / 14
            r.sprites.add((x + math.sin(a) * ring, y + .3 + math.sin(progress * math.pi) * .8, z + math.cos(a) * ring),
                          (.12, .18), (.55, .85, 1.), DROP, 1 - progress)
    elif el == 'earth':
        for i in range(_count(r, 6)):
            a = i * GOLDEN
            d = .6 + _hash(i) * .8
            r.sprites.add((x + math.sin(a) * d, y + .35, z + math.cos(a) * d), (1.1, .9), (.55, .47, .34), DUST, (1 - progress) * .8)
    else:
        for i in range(_count(r, 10)):
            a = i * math.tau / 10 + age * 10
            radius = .8 + progress * 1.6
            r.sprites.add((x + math.sin(a) * radius, y + .5 + progress * 1.5, z + math.cos(a) * radius), (.7, .1), WIND, STREAK, (1 - progress) * .7)


def _cast(r, spell, x, y, z, progress, el):
    fade = 1 - progress
    if el == 'fire':
        r.sprites.add((x, y + 2., z), (.8, 1.2), (1., .5, .08), FLAME, fade)
    elif el == 'water':
        ring = .3 + progress * 1.2
        r.add('ring', (x, y + 2.1, z), (ring, ring, .5), (.6, .9, 1.), spell.get('yaw', 0.), glow=.5 * fade)
    elif el == 'earth':
        # The ground cracks where the boulder was torn out.
        ring = .4 + progress * 1.1
        r.add('flat_ring', (x, y + .08, z), (ring, .1, ring), (.42, .34, .22), glow=0.)
        r.sprites.add((x, y + .3, z), (1.2, .9), (.55, .46, .33), DUST, fade * .8)
    else:
        r.sprites.add((x, y + 2.1, z), (.5 + progress * 1.4, .5 + progress * 1.4), WIND, SWIRL, fade * .6)


# --------------------------------------------------------------------- particles

def particles(r, items, t):
    for p in items:
        life = p[6] / p[7]
        size = p[9] * min(1, p[6] * 4)
        pos = (p[0], p[1], p[2])
        style = p[11]
        if style == 'ember':
            r.sprites.add(pos, (size * 1.6, size * 3.0), p[8], FLAME, min(1, p[6] * 3))
        elif style == 'spark':
            r.sprites.add(pos, (size, size * 2.5), (1., .7, .3), SPARK, min(1, p[6] * 3))
            if r.preset['effects'] >= .8:
                for i in (1,2,3):
                    trail = (p[0]-p[3]*i*.012,p[1]-p[4]*i*.012,p[2]-p[5]*i*.012)
                    r.sprites.add(trail, (size,size), p[8], SPARK, life*(1.-i*.24))
        elif style == 'smoke':
            grow = size * (1. + (1 - life) * 3.2)
            r.sprites.add(pos, (grow * 3., grow * 2.8), (.2, .2, .2), SMOKE, life)
        elif style == 'drop':
            r.sprites.add(pos, (size * .8, size * 1.6), p[8], DROP, min(1, p[6] * 3))
        elif style == 'mist':
            grow = size * (2.9 - life)
            r.sprites.add(pos, (grow, grow*.69), p[8], DUST, life * .41)
        elif style == 'frost':
            r.sprites.add(pos, (size, size), p[8], SPARK, life)
        elif style == 'chunk':
            r.add('boulder', pos, (size, size * .8, size * .9), p[8], p[9] * 40, pitch=t * 9 + p[9] * 30, roll=t * 6)
        elif style == 'dust':
            grow = p[9] * (1. + (1 - life) * 1.6)
            r.sprites.add(pos, (grow * 2, grow * 1.6), p[8], DUST, life * .7)
        elif style == 'streak':
            r.sprites.add(pos, (size * 2.6, size * .38), p[8], STREAK, min(1, p[6] * 3) * .7)
        elif style == 'puff':
            grow = p[9] * (1. + (1 - life) * 1.2)
            r.sprites.add(pos, (grow * 1.5, grow * 1.5), p[8], SWIRL, life * .4)
        else:
            # Older particle styles (pickups, enemies, level-ups).
            el = p[10]
            if el == 'fire':
                r.sprites.add(pos, (size * 1.6, size * 3.1), p[8], FLAME, min(1, p[6] * 3))
            elif el == 'earth':
                r.add('sphere', pos, (size, size * .7, size), (.60, .50, .32), t * 3)
            elif el == 'water':
                r.sprites.add(pos, (size * .75, size * 1.9), p[8], DROP, min(1, p[6] * 3))
            else:
                r.sprites.add(pos, (size * 2.4, size * .9), p[8], STREAK, min(1, p[6] * 3))
