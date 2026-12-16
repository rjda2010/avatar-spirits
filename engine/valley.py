"""Seasonal detail, village decorations and small animated wildlife."""
import math
import random

import numpy as np

from engine.geometry import triangle
from engine.element_fx import beam
from world.terrain import biome, height


def meadow():
    """Clusters of tapered blades with one bent stem bearing a star-shaped flower."""
    rows = []
    rng = random.Random(211)
    for i in range(25):
        a = i * 2.4
        x, z = math.cos(a), math.sin(a)
        radius = rng.uniform(.03, .86)
        tip = rng.uniform(.36, .92)
        bend = rng.uniform(.09, .42)
        w = rng.uniform(.028, .058)
        base = (x*radius, 0., z*radius)
        left = (base[0]-z*w, 0., base[2]+x*w)
        right = (base[0]+z*w, 0., base[2]-x*w)
        crown = (base[0]+x*bend, tip, base[2]+z*bend)
        triangle(rows, left, crown, right, (.93, 1., .89))
    blades = np.array(rows, dtype='f4')
    blades[:, 9] = 11
    blades[:, 6:9] *= (.62 + .64*blades[:, 1:2])
    return blades


def blossom():
    rows = []
    for i in range(5):
        a = i * math.tau / 5
        x, z = math.cos(a), math.sin(a)
        triangle(rows, (0., .86, 0.), (x*.15-z*.074, .96, z*.15+x*.074),
                 (x*.15+z*.074, .96, z*.15-x*.074))
    flower = np.array(rows,dtype='f4')
    flower[:, 9] = 11
    return flower


def festoon(renderer, start, end, t):
    x, y, z = start
    dx, dy, dz = (b-a for a,b in zip(start,end))
    yaw = math.atan2(dx, dz)
    length = math.hypot(dx,dz)
    pieces = 24
    for i in range(pieces):
        f = (i+.5)/pieces
        drop = 4*f*(1-f)
        px, py, pz = x+dx*f, y+dy*f-drop, z+dz*f
        pitch = math.atan2(4-8*f-dy, length)
        renderer.add('cube',(px,py,pz),(.015,.015,length/(2*pieces*math.cos(pitch))+.01),
                     (.29,.21,.15),yaw,pitch=pitch)
        if i%4 != 2:
            continue
        sway = .12*math.sin(1.7*t+px*.45+pz*.25)
        renderer.add('paper_lantern',(px+sway*.4,py-.32,pz),(.20,.29,.20),(1.,.51,.21),roll=sway)
        for offset in (-.06,-.58):
            renderer.add('cylinder',(px-sway*offset,py+offset,pz),(.17,.032,.17),(.45,.22,.11),roll=sway)
        renderer.add('cube',(px+sway*.75,py-.74,pz),(.032,.16,.032),(.86,.18,.052),roll=sway)


def animate(renderer, viewer, t, near, dusk):
    if near(0,12,74):
        for a,b in (((-9,12),(9,20)), ((-10,26),(9,23)), ((-12,18),(-12,26))):
            festoon(renderer, (a[0],height(*a)+4.8,a[1]), (b[0],height(*b)+4.8,b[1]), t)
    for i in range(13):
        a = t*.081 + i*2.39
        x = math.sin(a)*41
        z = 18 + math.cos(a)*37
        if not near(x,z,85):
            continue
        y = 10 + math.sin(a*4+i)*1.8 + (i%4)
        yaw = a + math.pi/2
        renderer.add('sphere',(x,y,z),(.078,.072,.235),(.28,.35,.40),yaw)
        for side in (-1,1):
            wing = .21 + .62*math.sin(t*7+i)
            span = side*.235*math.cos(wing)
            renderer.add('sphere',(x+math.cos(yaw)*span,y+.23*math.sin(wing),z-math.sin(yaw)*span),
                         (.30,.026,.13),(.81,.82,.74),yaw,roll=side*wing)
    if not viewer:
        return
    # Tile the field in world coordinates so snow and drifting cinders persist as the camera moves.
    cx, cz = viewer['x'], viewer['z']
    count = int(205*renderer.preset['effects'])
    for i in range(count):
        seed = i*17.27
        x = cx + (seed*31 + t*.68 + 21-cx)%42 - 21
        z = cz + (seed*5.36 + math.sin(seed+t*.51) + 21-cz)%42 - 21
        weight = min(1., (21-max(abs(x-cx), abs(z-cz)))/5)
        region = biome(x,z)
        if region in ('earth','air'):
            if i%3:
                continue
            h = 1.65 + 1.25*math.sin(t*.84 + seed)
            pulse = .5 + .5*math.sin(t*2.3+seed)
            tint = (.98,.73,.22) if region=='earth' else (.52,.97,.91)
            size = (.013 + .019*pulse + .015*dusk)*weight
            renderer.add('sphere',(x,height(x,z)+h,z),(size,)*3,tint,glow=.85)
        else:
            snow = region=='water'
            h = (seed+t*(-1.75 if snow else 1.3))%12
            size = weight * min(h, 12-h, 1.) * (.043 if snow else .031)
            tint = (.80,.94,1.) if snow else (1.,.33,.047)
            renderer.add('shard',(x,height(x,z)+h,z),(size,size*1.6,size),tint,t+seed,
                         glow=.43 if snow else .92,roll=t+seed)


def shrine(renderer, landmark, y, t, active):
    """Raised tiled eaves, brass-bound posts and suspended prayer tablets."""
    add = renderer.add
    x,z = landmark['x'], landmark['z']
    bronze = (.71,.51,.25)
    wood = (.30,.19,.15)
    roof = (.21,.28,.32)
    for side in (-1,1):
        px = x + side*4.5
        for layer in (1.,1.38,4.92,5.72):
            add('cube',(px,y+layer,z),(.47,.095,.535),bronze,glow=-5)
        for i in range(3):
            add('cube',(px,y+2.55+i*.6,z-.50),(.14,.14,.05),bronze,roll=.78)
        for i in range(3):
            add('cube',(px,y+5.35+i*.27,z),(.67+i*.31,.11,.62+i*.14),wood)
        add('paper_lantern',(px-side*.94,y+4.78,z-.52),(.28,.44,.28),bronze)
        add('cube',(px-side*.94,y+5.55,z-.52),(.022,.39,.022),wood)
        add('cube',(px-side*.94,y+4.12,z-.52),(.044,.27,.044),(.86,.23,.09))
        for i in range(9):
            u = (i+.5)/9
            px = x + side*u*6.6
            lift = .98*u**4
            roll = side*math.atan(.59*u**3)
            add('cube',(px,y+6.97+lift,z),(.41,.19,1.14),roof,roll=roll)
            add('cube',(px,y+6.82+lift,z-1.11),(.42,.046,.053),bronze,roll=roll)
            add('cube',(px,y+7.26+lift,z),(.43,.11,.42),roof,roll=roll)
    for i in range(-5,6):
        px = x+i*.53
        drop = .27+.33*math.cos(i*.32)
        add('cube',(px,y+5.98-drop/2,z-.66),(.012,drop/2,.016),bronze)
        add('cube',(px,y+5.8-drop,z-.66),(.11,.20,.045),bronze if active else wood,
            yaw=.28*math.sin(t+i),roll=.12*math.sin(t*2+i))
    add('ring',(x,y+6.48,z-.85),(.44,.44,.34),bronze,glow=-5)
    add('cube',(x,y+6.48,z-.88),(.16,.16,.09),bronze,glow=.62,roll=t*.25)


def guardian(renderer, enemy, x, y, z, scale, t, charge):
    """Each corrupted echo carries a different crown and orbiting fragments."""
    add = renderer.add
    yaw = enemy['yaw']
    cs,sn = math.cos(yaw), math.sin(yaw)
    def local(across, up, forward):
        return (x + (across*cs+forward*sn)*scale, y+up*scale, z + (forward*cs-across*sn)*scale)
    key = enemy['id']
    tint = {'frost':(.33,.86,1.), 'grove':(.53,.96,.48),
            'ember':(1.,.31,.045), 'rift':(.84,.34,.98)}[key]
    metal = (.69,.48,.26)
    glow = .41 + charge*.49
    core = local(0,1.33,.68)
    add('ring',core,(.63,.63,.36),metal,yaw,glow=-5)
    for direction in (-1,1):
        gem = local(0,1.33+direction*.14,.68)
        add('shard',gem,(.36,.32,.34),tint,t*2,glow=glow,pitch=math.pi if direction<0 else 0.)
    for side in (-1,1):
        for i in range(3):
            a = side*(.19+i*.14)
            add('sphere',local(a,1.68-i*.073,.63-i*.028),(.19,.035,.075),metal,yaw,roll=-side*.44)
            add('veil',local(side*(.77+i*.055),1.44-i*.13,.09),(.85,.42,.90),metal,yaw,glow=-5,roll=side*.28)
        if key=='grove':
            last = local(side*.28,2.2,0.)
            for i in range(4):
                point = local(side*(.59+.19*i),2.42+.18*i,-.12*i)
                beam(renderer,last,point,.16-.025*i,metal,-5)
                tip = local(side*(.51+.21*i),2.69+.18*i,-.12*i)
                beam(renderer,point,tip,.067,tint,glow)
                last = point
        elif key=='frost':
            for i in range(5):
                add('shard',local(side*(.18+i*.16),2.51-.10*i,-.14),
                    (.23,1.67-.18*i,.28),tint,yaw,glow=glow*.52,roll=-side*(.21+.18*i))
        elif key=='ember':
            for i in range(6):
                a = t*2.7 + i*2.4
                point = local(side*(.29+.12*i),2.18+.15*math.sin(a),-.19)
                renderer.sprites.add(point,(1.18,2.4+.67*math.sin(a)),tint,0,.92)
                add('basalt',point,(.22,.84,.29),(.32,.23,.20),yaw,roll=-side*(.41+i*.14))
        else:
            for i in range(6):
                add('shard',local(side*(1.15+.18*i),1.44+.14*i,-.36),
                    (.32,1.52+.58*math.sin(t*2+i*.35),.22),tint,yaw,glow=.32,roll=-side*.94)
    count = 11 if enemy['phase']==2 else 6
    for i in range(count):
        a = i*math.tau/count + t*.94
        pos = local(math.sin(a)*1.46, 1.26+.26*math.sin(3*a+t), math.cos(a)*1.46)
        add('shard',pos,(.086,.25,.086),tint,a,glow=glow,roll=math.sin(a+t)*.55)


def treasure(renderer, item, t):
    x,z = item['x'], item['z']
    y = height(x,z)
    add = renderer.add
    gold = (.86,.64,.27)
    if item['kind'] == 'chest':
        add('dock_plank',(x,y+.32,z),(.64,.32,.4),(.50,.29,.16))
        add('cylinder',(x,y+.61,z),(.40,.63,.29),(.41,.21,.13),roll=math.pi/2)
        for side in (-1,1):
            add('cube',(x+side*.44,y+.42,z),(.056,.41,.42),gold,glow=-5)
            add('cube',(x,y+.56,z+side*.41),(.66,.042,.032),gold,glow=-5)
            add('cube',(x,y+.52,z+side*.45),(.115,.125,.024),gold,roll=.78)
            add('sphere',(x,y+.52,z+side*.485),(.05,)*3,(.38,1.,.88),glow=.7)
    elif item['kind']=='lore':
        add('cube',(x,y+.67,z),(.34,.67,.15),(.56,.61,.53),glow=-6)
        for side in (-1,1):
            for i in range(3):
                add('cube',(x,y+.58+i*.21,z+side*.156),(.18-.025*i,.016,.01),gold,glow=.58)
    else:
        for i in range(7):
            a = i*2.4
            add('sphere',(x+.17*math.sin(a),y+.24,z+.17*math.cos(a)),(.093,.31,.05),
                (.22,.61,.47),a,pitch=.68+.2*math.cos(i))
        add('blossom',(x,y+.03,z),(.89,.68,.89),(.76,1.,.91),glow=.44)
    for i in range(3):
        a = t*1.8+i*2.09
        size = .024+.013*math.sin(a)
        add('sphere',(x+.23*math.cos(a),y+1.14+.15*math.sin(a*2),z+.23*math.sin(a)),(size,)*3,gold,glow=1.)
