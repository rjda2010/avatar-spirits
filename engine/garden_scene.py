"""Water gardens. The course of the aqueduct is driven by the viewer's sluices."""
import math
import numpy as np
from engine.geometry import triangle
from engine import kingfisher
from engine.scenery import crag_mesh
from world import gardens
from world.terrain import GARDEN_COLUMNS, height

JADE = (.18,.44,.38)
OAK = (.49,.31,.16)
BRASS = (.91,.63,.24)
LIME = (.58,.76,.38)
SPRAY = (.65,.93,1.)
WATER = (.12,.63,.80)
IVORY = (.99,.91,.74)


def meshes():
    # Two concentric crowns of folded petals. A raised spine catches the light.
    petals = []
    for layer in (0,1):
        for i in range(8):
            a = (i+layer*.5)*math.tau/8
            dx,dz = math.sin(a),math.cos(a)

            def pt(r,h,offset):
                r *= 1.-.32*layer
                return dx*r+dz*offset,h+layer*.31*r,dz*r-dx*offset
            base = pt(.04,0,0)
            peak = pt(1.,.51,0)
            mid = pt(.56,.23,0)
            for side in (-1,1):
                edge = pt(.64,.07,side*(.29-.08*layer))
                triangle(petals,base,mid,edge,(.65,.63,.69))
                triangle(petals,mid,peak,edge)
    # A scalloped lip accelerates into a near-vertical curtain.
    sheet = []
    for col in range(12):
        def surface(i, j):
            u,v = i/12,j/16
            return ((u-.5)*(1.+v*.17), -v*v, -v*.18+.009*math.cos(u*22.))
        for row in range(16):
            p,q,r,s = surface(col,row),surface(col+1,row),surface(col+1,row+1),surface(col,row+1)
            tint = .65+.21*math.cos(col*7.4)+.15*row/16
            color = (.49*tint,.89*tint,tint)
            triangle(sheet,p,q,r,color)
            triangle(sheet,p,r,s,color)
    # Triplanar stone keeps the grain consistent on the tall, irregular walls.
    cliff = crag_mesh(721)
    cliff[:,9] = 4.
    stream = []
    triangle(stream,(-1,0,-1),(-1,0,1),(1,0,1))
    triangle(stream,(-1,0,-1),(1,0,1),(1,0,-1))
    return {**kingfisher.meshes(), 'sora_lotus':np.array(petals,dtype='f4'), 'sora_fall':np.array(sheet,dtype='f4'),
            'sora_cliff':cliff, 'sora_stream':np.array(stream,dtype='f4')}


def waterfall(r, viewer, t, lights, detailed, close_up=False):
    add = r.add
    x,z = gardens.FALLS
    y = height(x,z)
    for i,(cx,cz,width,tall) in enumerate(GARDEN_COLUMNS):
        ground = height(cx,cz)
        angle = i*1.41
        add('sora_cliff',(cx,ground+tall*.42,cz),(width*1.16,tall*.61,width*1.16),
            (.74,.86,.92),angle)
        # Follow the crag's tilted crown for the moss and firs.
        tx = cx+width*(.23*math.cos(angle)-.16*math.sin(angle))
        tz = cz-width*(.16*math.cos(angle)+.23*math.sin(angle))
        add('boulder',(tx,ground+tall*.94,tz),(width*.61,.96,width*.55),(.41,.72,.44),angle)
        size = 1.3+.64*math.cos(angle)
        add('shore_pine',(tx,ground+tall*.94+.39,tz),(size,size*1.78,size),IVORY,angle)
        if detailed:
            for side in (-1,1):
                length = tall*(.51+.16*math.sin(angle+side))
                add('sora_cliff',(cx+side*width*.61,ground+length*.41,cz-width*.48),
                    (width*.65,length*.63,width*.55),(.62,.78,.85),side*angle)
    add('tide_arch',(x,y+4.7,z+5),(6.1,7.7,3.8),(.59,.70,.65))
    add('basalt',(x,y+12.6,z+5),(7.7,1.6,5.1),(.78,.89,.92),glow=-14)
    add('water_pool',(x,y+.05,z-2),(7.6,.12,5.4),WATER,glow=-2)
    # Part the central curtain for the camera while the player enters the grotto.
    opening = min(1.,max(0.,(viewer['z']-158.)/4.))*min(1.,max(0.,(8.-abs(viewer['x']-x))/3.))
    opening *= opening*(3.-2.*opening)
    for i in range(5):
        h = 14.2
        offset = (i-2)*1.61
        separation = (1 if offset>0 else -1)*2.1*opening
        width = 1.78 if i!=2 else 1.78*(1.-opening)
        if width<.05:
            continue
        sx = x+offset+separation
        sz = z+.23*math.cos(i*3.1)
        add('sora_fall',(sx,y+h,sz),(width,h,h),IVORY,glow=.22)
        if not detailed:
            continue
        for j in range(11):
            a = i*11+j
            u = (a*.618+t*.52)%1.
            drop = y+h*(1.-u*u)
            dx = .42*width*math.sin(5.1*a)
            add('shard',(sx+dx,drop,sz-h*.18*u-.18),(.035,.18+.66*u,.055),
                SPRAY,glow=.39,pitch=.11/max(.23,u))
            v = (t*1.13+a*.27)%1.
            add('sphere',(sx+dx,y+.16+3.6*v*(1.-v),sz-h*.18-1.6*v),
                (.067,.08,.067),SPRAY,glow=.43)
        add('thin_ripple',(sx,y+.21,sz-2.7),(1.+.21*math.sin(t*4+i),.1,.48),SPRAY,glow=.42)
        rise = (i*.314+t*.37)%1.
        r.sprites.add((sx+.69*math.sin(t+i),y+.47+rise*1.64,sz-3.5-rise),
                      (1.84+rise,1.2+rise),SPRAY,5,.54*math.sin(rise*math.pi))
    lights.append((x,y+3.,z-2.,11.,WATER))
    if not detailed:
        return
    complete = gardens.stage(viewer['character']) == gardens.COMPLETE
    # The restored wheel turns above the stream. Its timber buckets orbit one axle.
    wx,wz = gardens.WHEEL
    wy = y+3.8
    add('dock_post',(wx,wy,wz),(.39,2.1,.39),OAK,pitch=math.pi/2)
    for dz in (-1.13,1.13):
        for side in (-1,1):
            add('dock_plank',(wx+.73*side,y+1.93,wz+dz),(.19,2.17,.19),OAK,roll=side*.37)
        add('dock_plank',(wx,y+.62,wz+dz),(1.67,.16,.22),OAK)
        add('cylinder',(wx,wy,wz+dz),(.52,.23,.52),BRASS,glow=-5,pitch=math.pi/2)
    for dz in (-.6,.6):
        add('ring',(wx,wy,wz+dz),(3.3,3.3,2.2),OAK)
        add('ring',(wx,wy,wz+dz),(2.8,2.8,1.3),BRASS)
    for i in range(12):
        a = i*math.tau/12+(t*.51 if complete else 0.)
        add('dock_plank',(wx-3.1*math.sin(a),wy+3.1*math.cos(a),wz),(.13,.41,.83),OAK,roll=a)
        if i<6:
            add('dock_plank',(wx,wy,wz),(.13,3.3,.24),OAK,roll=a)
    kingfisher.draw(add,lights,t,complete,close_up)


def irrigation(add, c, t, detailed, lights):
    fork, flower = gardens.route(c)
    for index, ((ax,az),(bx,bz)) in enumerate(gardens.CHANNELS):
        dx,dz = bx-ax,bz-az
        length = math.hypot(dx,dz)
        angle = math.atan2(dx,dz)
        wet = index in (0,fork,flower+3)
        x,z = (ax+bx)/2,(az+bz)/2
        y = height(x,z)
        for side in (-1,1):
            add('dock_plank',(x+side*.61*dz/length,y+.14,z-side*.61*dx/length),
                (.095,.155,length*.5),OAK,angle)
        add('cube',(x,y+.062,z),(.54,.054,length*.5),WATER if wet else (.25,.25,.24),
            angle,glow=.12 if wet else -14)
        if wet:
            add('sora_stream',(x,y+.225,z),(.53,1.,length*.5),WATER,angle,glow=-2.)
        if detailed and wet:
            for j in range(8):
                phase = (t*4./length+j/8)%1.
                sway = .26*math.sin(t*2+j*13)
                add('sphere',(ax+dx*phase+sway*dz/length,y+.231,az+dz*phase-sway*dx/length),
                    (.043,.012,.22+.18*math.sin(t+j)),SPRAY,angle,glow=.26)
    for i,(x,z) in enumerate(gardens.GATES):
        y = height(x,z)
        add('cylinder',(x,y+.23,z),(1.13,.28,1.13),(.44,.81,.76),glow=-14)
        add('flat_ring',(x,y+.53,z),(.89,.43,.89),BRASS,glow=.12)
        direction = 1 if c.get('sluices',0) & (1<<i) else -1
        add('dock_post',(x,y+.92,z),(.17,.48,.17),OAK)
        add('dock_plank',(x,y+1.34,z),(.83,.095,.095),BRASS,direction*.48)
        add('sphere',(x+.74*direction,y+1.34,z-.39),(.19,)*3,SPRAY,glow=.47)
        if detailed:
            for h in (.64,1.23):
                add('cylinder',(x,y+h,z),(.21,.071,.21),BRASS,glow=-5)
            for side in (-1,1):
                add('shard',(x+.59*side,y+.55,z-.46),(.13,.08,.19),
                    SPRAY if direction==side else BRASS,-side*.75,glow=.36 if direction==side else 0.)
    for i,(x,z) in enumerate(gardens.BEDS):
        y = height(x,z)
        bloomed = gardens.stage(c) > i+1
        hue = gardens.HUES[i]
        add('cylinder',(x,y+.09,z),(2.2,.15,2.2),(.44,.81,.76),glow=-14)
        add('flat_ring',(x,y+.28,z),(2.1,.28,2.1),BRASS,glow=-5)
        if flower == i or bloomed:
            add('water_pool',(x,y+.25,z),(2.,.09,2.),WATER,glow=-2)
        add('sora_lotus',(x,y+.46,z),(1.74,.81,1.74),LIME,t*.03)
        scale = 1.53 if bloomed else .53
        add('sora_lotus',(x,y+.68,z),(scale,1.35,scale),hue,.1*math.sin(t+i),glow=.35 if bloomed else .11)
        add('sphere',(x,y+1.02,z),(.31,.14,.31),BRASS,glow=.53)
        if detailed and bloomed:
            lights.append((x,y+1.65,z,6.,hue))
            for j in range(7):
                angle = t*.32+math.tau*j/7
                add('sora_lotus',(x+1.65*math.cos(angle),y+.49,z+1.65*math.sin(angle)),
                    (.39,.45,.39),hue,angle,glow=.26)


def market(r, viewer, day, t, speaker):
    for i,(x,z) in enumerate(gardens.MARKET):
        y = height(x,z)
        hue = gardens.HUES[i]
        for side in (-1,1):
            r.add('dock_post',(x+side*2.,y+2.,z),(.14,2.,.14),OAK)
            r.add('paper_lantern',(x+side*2.,y+3.35,z+1.1),(.24,.38,.24),BRASS)
            for k in range(9):
                r.add('cube',(x+(k-4)*.52,y+4.24,z+side*.82),(.261,.044,.89),
                    hue if k%2==0 else IVORY,pitch=side*.37)
        r.add('dock_plank',(x,y+.69,z),(2.1,.72,.68),OAK)
        for k in range(5):
            r.add('sphere',(x+(k-2)*.61,y+1.6,z),(.23,.25,.23),hue,glow=.21)
            r.add('cylinder',(x+(k-2)*.61,y+1.89,z),(.11,.09,.11),BRASS)
    for merchant in (False,True):
        x,z = gardens.resident(day,merchant)
        phase, slope = gardens.cycle(day,merchant)
        yaw = math.atan2(slope,0 if merchant else -phase)
        greeting = gardens.nearby(viewer,(x,z),9.9 if merchant else 5.4)
        if greeting:
            yaw = math.atan2(viewer['x']-x,viewer['z']-z)
        actor = dict(character=dict(element='earth' if merchant else 'water',
                                     haircut='crop' if merchant else 'plaits',trim=3 if merchant else 2),
                     x=x,y=height(x,z),z=z,yaw=yaw,moving=not greeting,
                     resident='mees' if merchant else 'nima',speaking=speaker==('mees' if merchant else 'nima'),
                     stride=.21,gait=phase*14 if merchant else phase*22)
        r.person(actor,t,npc=True)


def draw(renderer, viewer, snapshot, t, near, lights, speaker=None):
    if not viewer or not near(*gardens.VALLEY,115):
        return
    detailed = near(*gardens.VALLEY,67)
    waterfall(renderer,viewer,t,lights,detailed,speaker=='kingfisher')
    irrigation(renderer.add, viewer['character'], t, detailed, lights)
    if detailed:
        market(renderer,viewer,snapshot['day_time'],t,speaker)
