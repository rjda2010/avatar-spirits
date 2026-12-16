"""The Echokring: a fractured sun dial suspended above the observatory court."""
import math
import numpy as np

from engine.geometry import triangle
from engine.element_fx import beam
from world.echo import CENTER, RADIUS, ECLIPSE_RADIUS, POOL_RADIUS
from world.terrain import height

# The flat plaza is twelve metres beyond the final Starfall flight gate.
X, Z = CENTER
Y = height(X, Z)
GOLD = (1., .59, .18)
BRONZE = (.69, .37, .13)
JADE = (.18, 1., .62)
SLATE = (.23, .32, .48)
COLORS = {'fire': (1., .24, .056), 'water': (.09, .66, 1.),
          'earth': (.99, .65, .19), 'air': (.26, 1., .81)}


def sun_segment():
    """One piece of the broken ring with bevels and a recessed stone face."""
    rows = []
    section = ((4.31, .18), (4.31, -.18), (4.40, -.28), (4.5, -.28),
               (4.55, -.17), (4.87, -.17), (4.94, -.28), (5.02, -.28),
               (5.13, -.15), (5.13, .18))
    last = None
    for i in range(13):
        a = (i / 12 - .5) * .69
        edge = [(r * math.cos(a), r * math.sin(a), z) for r,z in section]
        if last:
            for j in range(len(edge)):
                tone = SLATE if j == 5 else GOLD
                triangle(rows, last[j-1], edge[j-1], edge[j], tone)
                triangle(rows, last[j-1], edge[j], last[j], tone)
        if i in (0,12):
            hub = (4.71 * math.cos(a), 4.71 * math.sin(a), .02)
            for j in range(len(edge)):
                a1,b1 = (edge[j-1], edge[j]) if i else (edge[j], edge[j-1])
                triangle(rows, hub, a1, b1, BRONZE)
        last = edge
    return np.asarray(rows, dtype='f4')


def dial():
    """An etched compass rose with twelve long points and short minute marks."""
    rows = []
    for i in range(72):
        a = i * math.tau / 72
        wide = i % 6 == 0
        length = 1.42 if wide else .37 if i % 3 == 0 else .19
        width = .30 if wide else .053
        sn,cs = math.sin(a), math.cos(a)
        def point(r, side):
            return (sn*r+cs*side, 0., cs*r-sn*side)
        tip = point(11.73-length, 0.)
        left,right = point(11.56, -width),point(11.56, width)
        triangle(rows, tip, left, right)
        triangle(rows, left, point(11.73, 0.), right)
    return np.asarray(rows, dtype='f4')


def meshes():
    return {'echo_segment': sun_segment(), 'echo_dial': dial()}


def eclipse(renderer, t, wave, accent):
    add = renderer.add
    cy,cz = Y+7.25+.19*math.sin(t*.72), Z+16.45
    center = (X,cy,cz)
    # Counter-rotating inscriptions and a dark planet against a luminous disc.
    for i in range(8):
        angle = math.tau*i/8+t*.088
        shift = .22+.18*math.sin(t*.83+i*2.7)
        add('echo_segment',(X+math.cos(angle)*shift,cy+math.sin(angle)*shift,cz),
            (1.,1.,1.),(1.,1.,1.),roll=angle,glow=.22)
        a = angle+math.pi/8
        radius = 4.9+.11*math.cos(1.7*t+i)
        gem = (X+math.cos(a)*radius,cy+math.sin(a)*radius,cz-.12)
        add('cube',gem,(.17,.17,.17),accent if i<2*wave else GOLD,
            roll=angle+math.pi/4,glow=.93)
    add('echo_dial',center,(.351,1.,.351),GOLD,pitch=math.pi/2,
        roll=-.13*t,glow=.69)
    add('thin_ripple',center,(4.18,1.,4.18),accent,pitch=math.pi/2,glow=.91)
    add('sphere',center,(2.86,2.86,.19),(1.,.63,.19),glow=1.)
    add('sphere',(X+.17*math.sin(t*.44),cy+.10,cz-.28),(2.64,2.64,.38),(.012,.009,.054))
    renderer.sprites.add((X,cy,cz+.32),(6.8,6.8),GOLD,6,.68)
    for i in range(28):
        a = i*2.4+t*.16
        r = 3.28+.5*math.sin(i*11.+t*.62)
        pos = (X+math.sin(a)*r,cy+math.cos(a)*r,cz-.3)
        renderer.sprites.add(pos,(.12,.21),GOLD,4,.85)


def draw(renderer, arena, t, lights, eye=None):
    add = renderer.add
    wave = arena['wave']
    accent = COLORS[arena['element']]
    if arena['phase']=='won':
        accent = GOLD
    elif arena['phase']=='lost':
        accent = (.64,.24,.63)
    rune = arena.get('eclipse')
    if rune:
        accent = (1.,.18,.11)
    pulse = .5+.5*math.sin(t*1.95)
    add('thin_ripple',(X,Y+.034,Z),(RADIUS,1.,RADIUS),accent,glow=.63+.16*pulse)
    add('thin_ripple',(X,Y+.036,Z),(11.81,1.,11.81),BRONZE,glow=.27)
    add('echo_dial',(X,Y+.038,Z),(1.,1.,1.),GOLD,glow=.39)
    add('echo_dial',(X,Y+.028,Z),(.23,1.,.23),GOLD,glow=.24)

    # Leave the camera's line of sight clear when the player backs up to the rim.
    if eye is None or eye[2] < Z+14.8:
        eclipse(renderer,t,wave,accent)
    lights.append((X,Y+6.,Z+12.,18.,(1.7,.74,.23)))
    for i in range(12):
        a = (i+.5)*math.tau/12
        sn,cs = math.sin(a),math.cos(a)
        x,z = X+sn*15.3,Z+cs*15.3
        tall = 2.45+1.54*math.cos(a*3)**2+1.25*max(0.,cs)
        if eye is not None and (eye[0]-X)*sn+(eye[2]-Z)*cs>13.65:
            continue
        add('basalt',(x,Y+.03,z),(1.2,.51,1.2),SLATE,a,glow=-14.)
        add('basalt',(x,Y+tall*.5,z),(.68,tall*.5,.68),SLATE,a,glow=-14.)
        for level in (.64,tall-.12):
            add('basalt',(x,Y+level,z),(.81,.106,.81),BRONZE,a,glow=-5.)
        add('cube',(x-sn*.67,Y+tall*.57,z-cs*.67),(.04,tall*.26,.025),accent,a,glow=.66)
        crown = (x,Y+tall+.65+.12*math.sin(t*1.4+i),z)
        add('cube',crown,(.26,.26,.26),GOLD,t*.68,glow=.8,roll=.78,pitch=.62)
        renderer.sprites.add(crown,(1.5,1.5),GOLD,2,.20)
        if i%3==1:
            lights.append((X+sn*10.,Y+3.,Z+cs*10.,10.,accent))
        for j in range(3):
            u = (t*.19+i*.34+j/3.)%1.
            r = 12.35+1.3*math.sin(i+j*5.2+u*2.1)
            mote = (X+sn*r+.45*cs*u,Y+u*4.,Z+cs*r)
            renderer.sprites.add(mote,(.069,.18),accent,4,.76*math.sin(math.pi*u))

    if rune:
        x,z = rune['x'],rune['z']
        ice = (.18,.64,1.)
        remaining = rune['time']/rune['limit']
        r = max(.15, RADIUS*remaining)
        add('thin_ripple',(X,Y+.11,Z),(r,1.,r),accent,glow=.94)
        add('thin_ripple',(x,Y+.13,z),(ECLIPSE_RADIUS,1.,ECLIPSE_RADIUS),ice,glow=1.)
        add('echo_dial',(x,Y+.12,z),(.20,1.,.20),ice,-t*.47,glow=.86)
        beam(renderer,(x,Y+.1,z),(x,Y+5.,z),.034,ice)
        lights.append((x,Y+2.,z,8.,(.18,1.8,5.)))
        for i in range(10):
            a = i*math.tau/10+t*1.7
            h = (i*.4+t*1.9)%4.
            pt = x+math.sin(a)*1.9,Y+h,z+math.cos(a)*1.9
            renderer.sprites.add(pt,(.26,1.1),ice,4,.72*(1.-h*.25))

    if arena.get('pool') and not rune:
        x,z,power = arena['pool']
        lights.append((x,Y+1.3,z,5.6,tuple(c*(.6+power) for c in JADE)))
        add('thin_ripple',(x,Y+.076,z),(POOL_RADIUS,1.,POOL_RADIUS),JADE,glow=.92)
        add('echo_dial',(x,Y+.081,z),(.165,1.,.165),JADE,t*.37,glow=.75)
        for i in range(12):
            u = (i/12.+t*.53)%1.
            a = i*2.4+t
            pos = (x+1.3*math.sin(a),Y+.12+u*(.65+power),z+1.3*math.cos(a))
            renderer.sprites.add(pos,(.09,.21),JADE,4,math.sin(math.pi*u))
