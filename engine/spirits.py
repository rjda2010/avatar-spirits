"""Silhouette, plumage and pose for the roaming spirits of the valley."""
import math
import numpy as np
from engine.cast_models import strand
from engine.geometry import triangle
from engine import valley

GOLD = (.85,.59,.30)
PALETTE = {
    'wisp':((.17,.23,.33),(.21,.98,.89)),
    'wing':((.27,.20,.43),(.91,.48,.96)),
    'stalker':((.22,.19,.32),(.98,.44,.28)),
    'brute':((.25,.20,.28),(.97,.64,.14)),
}
HORN_SCALE = {'brute':(1.34,.88,.86),'wisp':(.73,.80,.72),'stalker':(.92,.62,2.3)}


def grove_antler(side):
    """A continuous swept branch with three forked tines rooted in its bends."""
    spine = [(0.,0.,0.),(.36,.43,-.16),(.94,.73,-.28),(1.54,.99,-.21),
             (1.87,1.51,-.09),(1.98,1.96,.14)]
    segments = [strand(spine,[.27,.23,.19,.148,.086,.004],material=2.)]
    for i in range(1,4):
        x,y,z = spine[i]
        length = 1.16-.17*i
        branch = [spine[i],(x-.08,y+length*.58,z+.15),(x+.11,y+length,z+.09)]
        fork = [branch[1],(x-.30,y+length*.78,z+.09),(x-.39,y+length*.99,z-.03)]
        segments.append(strand(branch,[.12,.071,.003],material=2.))
        segments.append(strand(fork,[.058,.036,.002],material=2.))
    mesh = np.concatenate(segments)
    if side<0:
        mesh[:,(0,3)] *= -1
        mesh = mesh.reshape(-1,3,10)[:,::-1].reshape(-1,10)
    return mesh


def crescent():
    """A tapered crescent with a raised ridge running from tip to tip."""
    rows = []
    previous = None
    for i in range(33):
        angle = (i/16 - 1.) * 1.94
        width = .33 * math.sin(i*math.pi/32)
        x,y = math.cos(angle),math.sin(angle)
        section = [(x*r,y*r,depth) for r,depth in (
            (1.,0.),(1.-width*.36,width*.30),(1.-width,0.),(1.-width*.36,-width*.30))]
        if previous is not None:
            for j in range(4):
                shade = 1. if j in (0,3) else .68
                color = (shade,shade,shade)
                if i>1:
                    triangle(rows,previous[j-1],section[j],previous[j],color)
                if i<32:
                    triangle(rows,previous[j-1],section[j-1],section[j],color)
        previous = section
    return np.array(rows,dtype='f4')


def meshes():
    parts = {'echo_crescent':crescent()}
    for side in (-1,1):
        name = 'left' if side<0 else 'right'
        parts['antler_'+name] = grove_antler(side)
        horn = [(side*x,y,z) for x,y,z in
                ((.27,.05,0.),(.46,.19,.004),(.58,.42,-.07),(.58,.59,-.14),(.48,.77,-.23))]
        parts['horn_'+name] = strand(horn,[.139,.125,.09,.056,.003],material=0.)
        rows = []
        # Overlapping fan of flight feathers, each with a central ridge.
        for i in range(9):
            u=i/8
            shoulder=(0.,0.,.04-u*.29)
            tip=(side*(1.84-u*.91),.55-u*.95,-.30-u*.94)
            ridge=(side*(1.12-.49*u),.47-u*.67,-.11-u*.71)
            for sign in (-1,1):
                edge=(ridge[0],ridge[1]+.097*sign,ridge[2]-.073+.116*sign)
                tint=(.55+.41*u,.42+.40*u,.82+.16*u) if sign>0 else (.46,.46,.74)
                triangle(rows,shoulder,ridge,edge,tint)
                triangle(rows,ridge,tip,edge,tint)
        parts['fan_'+name]=np.array(rows,dtype='f4')
    return parts


def echo_warden(part, time, charge, flash):
    """Two crescent arms close around a solar eclipse as the warden charges."""
    sun = (1.,.51,.12)
    moon = (.26,.82,1.)
    robe = (.65,.64,.85) if flash else (.15,.14,.30)
    pulse = .5+.5*math.sin(time*2.7)
    part('veil',(0,1.08,-.14),(1.,1.16,.85),robe)
    part('veil',(0,1.50,-.09),(.90,.62,.86),(.26,.26,.49))

    # The disk stays dark while its corona expands and turns.
    center = (0,2.01,.26)
    part('sphere',center,(.536,.536,.35),(.062,.04,.12))
    part('ring',center,(.556,.556,.71),sun,glow=.67+.31*charge)
    for i in range(12):
        angle = i*math.tau/12+time*.23+charge*1.35
        length = .088+.07*(i%2)+charge*.072
        radius = .565+length
        part('shard',(-radius*math.sin(angle),2.01+radius*math.cos(angle),.22),
             (.068,length,.055),sun,roll=angle,glow=.33+.52*charge)
    part('ring',(0,2.01,.62),(.196,.196,.24),GOLD,glow=-5)
    part('sphere',(0,2.01,.63),(.046+.075*charge,.165,.041),moon,glow=.8)
    for side,color in ((-1,moon),(1,sun)):
        base = 0. if side==1 else math.pi
        tilt = base+side*(.21*math.sin(time*1.55)+charge*.73)
        reach = 1.03+.07*pulse-.90*charge
        at = (side*reach,1.46+.33*charge,.04+.72*charge)
        part('echo_crescent',at,(.93,1.05,.86),color,roll=tilt,glow=.36+.55*charge)
        part('echo_crescent',at,(1.05,1.16,.46),GOLD,roll=tilt,glow=-5)
        part('echo_crescent',(side*.13,1.02,.52),(.36,.44,.28),color,
             roll=base+time*.57,glow=.49+.46*charge)
        for i in range(3):
            part('shard',(side*(.37+.19*i),.76+.08*i+.08*math.sin(time*2+i),-.19),
                 (.093,.51-.09*i,.12),GOLD,roll=math.pi+side*(.33+i*.15),glow=-5)


def draw(r, e, x, y, z, s, t, charge, detailed):
    kind=e['kind']
    boss=kind in ('boss','final')
    robe,glint=PALETTE.get(kind,((.24,.18,.30),(.73,.42,.78)))
    if e['flash']>0:
        robe=(.68,.56,.74)
    yaw=e['yaw']
    cs,sn=math.cos(yaw),math.sin(yaw)
    time = t if not e.get('frozen') else 0.
    hover = .7 if kind in ('wisp','wing') else 0.
    y += hover + (.12 if hover else .052)*math.sin(time*3.+e.get('home_x',x))
    eclipse=e.get('id')=='echo_warden'
    if e['state']=='windup':
        r.threat_marker(e,x,y+s*(3.34 if eclipse else 2.75),z,t,s)
    def place(across,up,forward=0.):
        return (x+s*(cs*across+sn*forward), y+s*up, z+s*(cs*forward-sn*across))
    def part(mesh, at, size, tint, **params):
        r.add(mesh,place(*at),(s*size[0],s*size[1],s*size[2]),tint,yaw,**params)
    if eclipse:
        echo_warden(part,time,charge,e['flash']>0)
        return
    part('veil',(0,1.13),(.86+charge*.08,1.-charge*.10,.71),robe)
    part('spirit_mask',(0,1.91),(.76,.57,.70),(.59,.51,.55))
    if not detailed:
        return
    r.sprites.add(place(0,.74),(s*1.1,s*.95),robe,1,.57)
    for side,name in ((-1,'left'),(1,'right')):
        part('sphere',(side*.21,2.01,.537),(.104,.035,.064),glint,glow=.85,roll=side*.21)
        part('sphere',(side*.20,2.087,.512),(.148,.024,.054),GOLD,roll=side*.25)
        if not boss and kind=='wing':
            flap=math.sin(time*7.7)*.54+charge*.36
            part('fan_'+name,(side*.54,1.50,-.04),(1.,1.,1.),(.74,.50,.90),roll=side*flap)
        elif not boss:
            # Low, swept horns on stalkers and a broad plated brow on brutes.
            part('horn_'+name,(0,2.18),HORN_SCALE.get(kind,(1.,1.,1.)),GOLD,glow=-5)
            if kind=='stalker':
                part('shard',(side*.68,1.74,-.31),(.20,.64,.19),GOLD,glow=-5,
                     roll=-side*.95,pitch=-.57)
        if kind in ('stalker','brute','boss','final'):
            swing=math.sin(time*6+side)*.10
            arm_y=1.15+charge*.25+swing
            part('veil',(side*.85,arm_y,charge*.45),(.32,.55,.33),robe,roll=side*.27)
            for finger in range(3):
                part('cone',(side*.95+(finger-1)*.12,arm_y-.51,charge*.45+.09),
                     (.06,.20,.06),(.61,.56,.64),pitch=math.pi)
            if kind=='brute':
                for i in range(3):
                    part('veil',(side*(.80+.05*i),1.51-.15*i,charge*.44),
                         (.45,.25,.48),(.64,.39,.17),glow=-5,roll=side*.29)
    if boss:
        valley.guardian(r,e,x,y,z,s,time,charge)
    else:
        part('ring',(0,1.4,.508),(.234,.246,.14),GOLD,glow=-5)
        part('shard',(0,1.4,.51),(.145,.168,.126),glint,glow=.4+charge*.55)
        if kind=='wisp':
            for i in range(4):
                a=time*2.7+i*math.pi*.5
                r.sprites.add(place(.91*math.cos(a),1.34+.42*math.sin(2*a),.91*math.sin(a)),(.10,.18),glint,4,.78)
