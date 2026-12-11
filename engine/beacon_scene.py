"""The signal house, tuned bells and arriving mail skiff."""
import math

from world import beacon
from world.terrain import height, river_center

COPPER = (.68, .43, .22)
CEDAR = (.40, .27, .16)
TILE = (.13, .32, .32)
LAMP = (1., .70, .31)
COLOURS = ((.41,.84,.83), (.66,.76,1.), (1.,.74,.35))


def draw(renderer, player, now, near, lights):
    if not near(*beacon.ORGAN, 130):
        return
    add = renderer.add
    x,z = beacon.ORGAN
    y = height(x,z)
    current = beacon.stage(player['character']) if player else 0
    add('cylinder',(x,y+.10,z),(1.6,.18,1.6),TILE)
    for dx in (-.90,.90):
        add('dock_post',(x+dx,y+2.,z),(.12,2.,.12),CEDAR)
    add('cube',(x,y+3.99,z),(1.30,.14,.53),TILE)
    for index in range(7):
        dx = (index-3)*.22
        length = .52 + .13 * (3-abs(index-3))
        add('cylinder',(x+dx,y+3.83-length,z),(.078,length,.078),COPPER)
    add('dock_plank',(x,y+1.23,z-.40),(.76,.11,.44),CEDAR,pitch=-.21)
    add('cube',(x,y+1.36,z-.42),(.45,.033,.31),(.90,.77,.53),pitch=-.21)
    add('paper_lantern' if current>=3 else 'unlit_lantern',(x,y+4.62,z),(.42,.56,.42),LAMP if current>=3 else TILE,glow=.85 if current>=3 else 0)
    active = beacon.demo_note(player,now) if player else None
    last, struck = player.get('beacon_strike',(-1,-10)) if player else (-1,-10)
    for i,(bx,bz) in enumerate(beacon.BELLS):
        by = height(bx,bz)
        colour = COLOURS[i]
        radius = .61 - .085*i
        pulse = max(0.,1.-max(0.,now-struck)*1.8) if last==i else 0.
        if active == i:
            pulse = 1.
        for dx in (-.85,.85):
            add('dock_post',(bx+dx,by+1.70,bz),(.10,1.75,.10),CEDAR)
        add('cube',(bx,by+3.44,bz),(1.04,.12,.19),TILE)
        add('harbor_bell',(bx,by+2.48,bz),(radius,.77,radius),COPPER,roll=.16*pulse*math.sin(14*now))
        for band in range(i+1):
            add('cube',(bx-.85,by+1.20+band*.23,bz),(.111,.065,.114),colour,glow=.45)
        add('flat_ring',(bx,by+.14,bz),(1.04+.45*pulse,.12,1.04+.45*pulse),colour,glow=.38+.55*pulse)
        if pulse:
            lights.append((bx,by+2.3,bz,8.,colour))
    dx,dz = beacon.DOCK
    for plank in range(10):
        add('dock_plank',(dx+.35*plank,height(dx,dz)+.30,dz),(.173,.095,.85),CEDAR)
    if current < 3:
        return
    for i in range(5):
        bz=dz+3+i*4
        bx=river_center(bz)-1.9
        by=height(bx,bz)+.35+.04*math.sin(now*1.6+i)
        add('cylinder',(bx,by,bz),(.26,.17,.26),TILE)
        add('paper_lantern',(bx,by+.54,bz),(.20,.34,.20),LAMP,glow=.9)
    remaining=max(0.,min(1.,(player.get('beacon_arrival',0.)-now)/beacon.ARRIVAL))
    bz=dz+16*remaining
    bx=river_center(bz)+.26
    by=height(bx,bz)+.22+.055*math.sin(now*1.4)
    add('ferry_hull',(bx,by,bz),(.86,.95,.90),(.88,.96,1.),math.pi/2,roll=.035*math.sin(now))
    pilot = {'character':{'element':'fire','haircut':'plaits','trim':1}, 'x':bx, 'y':by+.16,
             'z':bz-.62,'yaw':-math.pi/2,'moving':False}
    renderer.person(pilot,now,npc=True,on_terrain=False)
    for trail in range(3):
        wake_z=bz+1.6+trail*.62
        size=.55+trail*.15+.08*math.sin(2*now+trail)
        add('thin_ripple',(bx,height(bx,wake_z)+.20,wake_z),(size,.04,.62),(.56,.80,.79),glow=.22)
    add('cube',(bx,by+.53,bz),(.40,.27,.54),CEDAR,roll=.07)
    add('dock_post',(bx,by+1.02,bz+1.15),(.05,.70,.05),COPPER)
    add('paper_lantern',(bx,by+1.81,bz+1.15),(.18,.29,.18),LAMP,glow=1.)


def guide(renderer, player, destination, now):
    dx=destination[0]-player['x']
    dz=destination[1]-player['z']
    distance=math.hypot(dx,dz)
    if distance<.1:
        return
    reach=min(5.,distance)
    for i in range(8):
        phase=(now*.40+i/8)%1.
        x=player['x']+dx/distance*reach*phase
        z=player['z']+dz/distance*reach*phase
        y=max(height(x,z)+.6,player['y']+1.4)+math.sin(phase*math.pi)*.38
        radius=.075*math.sin(phase*math.pi)
        renderer.add('sphere',(x,y,z),(radius,1.3*radius,radius),LAMP,glow=.85)
