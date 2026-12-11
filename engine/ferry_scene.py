"""The working quay, river relics and the two versions of the restored crossing."""
import math
import numpy as np
from world import crossing
from world.terrain import height
from engine.geometry import triangle
from engine.camera import look_at, perspective

WOOD=(.42,.30,.194)
CEDAR=(.545,.362,.207)
BRASS=(.74,.513,.246)
JADE=(.245,.456,.416)
PAPER=(.98,.667,.31)
MEMORY_LENGTH=8.


def remembered_position(age):
    f=min(1.,max(0.,age/MEMORY_LENGTH))
    z=3.7+15.6*f
    x=34.+8.*math.sin(z*.022)+.38*math.sin(f*math.pi)
    return x,height(x,z)+.28+.042*math.sin(age*2.2),z


class FerryMemoryCamera:
    hide_viewer=True
    portrait=False

    def __init__(self,age,aspect):
        bx,by,bz=remembered_position(age)
        f=min(1.,age/MEMORY_LENGTH)
        self.eye=np.array((bx+8.35+f*.84,by+2.56+f*.46,bz+3.6-f*2.2))
        self.target=np.array((bx,by+.88,bz+.45))
        self.distance=float(np.linalg.norm(self.eye-self.target))
        self.vp=perspective(math.radians(42.),aspect)@look_at(self.eye,self.target)


def remembered_ferry(renderer,age):
    """Seven lights in an empty hull repeat the crossing the ledger left out."""
    add=renderer.add
    x,y,z=remembered_position(age)
    tide=(.28,.66,.64)
    yaw=-1.41
    add('ferry_hull',(x,y,z),(1.17,1.08,1.),(.78,1.08,1.16),yaw)
    for i in range(7):
        forward=(i-3)*.57
        side=(-1 if i%2 else 1)*(.14 if i in (0,6) else .33)
        cx=x+forward*math.cos(yaw)+side*math.sin(yaw)
        cz=z-forward*math.sin(yaw)+side*math.cos(yaw)
        cy=y+.79+.12*math.sin(age*1.6+i*1.77)
        add('cylinder',(cx,cy-.165,cz),(.138,.027,.138),(.64,.41,.20),yaw)
        add('paper_lantern',(cx,cy,cz),(.128,.179,.128),(1.,.69,.36),yaw)
        add('cylinder',(cx,cy+.163,cz),(.108,.022,.108),(.73,.49,.26),yaw)
        # Glints move down the river with each lantern.
        for j in range(4):
            px=cx+.14+.17*j
            pz=cz+.048*math.sin(j*1.45+age*2.+i)
            add('sphere',(px,height(px,pz)+.205,pz),(.081+.043*j,.008,.025),(1.,.59,.27),glow=.48)
    for j in range(3):
        ax,az=x-.13*j,z-2.-j*.81
        add('thin_ripple',(ax,height(ax,az)+.202,az),(.61+.20*j,.05,.84+.20*j),tide,glow=.11)
    for j in range(26):
        a=j*2.399+age*.32
        r=.61+(j%5)*.16
        px=x+r*math.cos(a)
        pz=z-1.6+(j%9)*.42+r*.21*math.sin(a)
        h=.68+(j%7)*.15+.28*math.sin(age*.9+j)
        add('sphere',(px,y+h,pz),(.016,.023,.016),(.55,.95,.88),glow=.62)


def ferry_mesh():
    rows=[]
    def section(t,level,side):
        bow=abs(t)**1.74
        width=(1.-bow)*(.32+.48*level)+.037
        return t*2.38, .03+.56*level+bow*(.16+.23*level),side*width
    for i in range(26):
        a,b=i/13-1,(i+1)/13-1
        for side in (-1,1):
            for j in range(4):
                low,high=j/4,(j+1)/4
                p,q,r,s=section(a,low,side),section(b,low,side),section(b,high,side),section(a,high,side)
                color=((.41,.23,.12),(.48,.28,.14),(.22,.39,.34),(.68,.45,.23))[j]
                if side<0:p,q,r,s=q,p,s,r
                triangle(rows,p,q,r,color);triangle(rows,p,r,s,color)
                # The inner planks catch light from above.
                inner=[(x,y-.014,z*.93) for x,y,z in (p,q,r,s)]
                triangle(rows,inner[0],inner[2],inner[1],color);triangle(rows,inner[0],inner[3],inner[2],color)
        p,q,r,s=section(a,0,1),section(b,0,1),section(b,0,-1),section(a,0,-1)
        triangle(rows,p,q,r,(.54,.38,.21));triangle(rows,p,r,s,(.54,.38,.21))
    mesh=np.asarray(rows,dtype='f4')
    mesh[:,9]=2
    return mesh


def waterfront(renderer, viewer, t, world_time, chimes):
    add=renderer.add
    def box(x,y,z,s,color=CEDAR,yaw=0):
        add('dock_plank',(x,y,z),s,color,yaw)
    def pole(x,y,z,r,h,color=WOOD):
        add('dock_post',(x,y,z),(r,h,r),color)
    def lamp(x,y,z,size=1.):
        add('paper_lantern',(x,y,z),(.18*size,.25*size,.18*size),PAPER)
        for side in (-1,1):
            add('cylinder',(x,y+side*.218*size,z),(.157*size,.030*size,.157*size),BRASS,glow=-5)
    def mooring(x,z,sign):
        base=height(x,z)
        for j in range(8):
            box(x+sign*(j-3.5)*.40,base+.18+.013*math.cos(j),z,(.19,.093,1.48),CEDAR if j%3 else WOOD)
        for side in (-1,1):
            pole(x+sign*1.1,base+.08,z+side*1.32,.132,.72)
            for dy in (.48,.56):
                add('flat_ring',(x+sign*1.1,base+dy,z+side*1.32),(.16,.15,.16),(.69,.56,.35))
    x,z=crossing.LANDING
    mooring(x,z,1);mooring(*crossing.FAR_BANK,-1)
    y=height(x,z)
    # The brass bells have different shapes as well as different pitches.
    for side in (-1,1):
        pole(x+side*.98,y+1.35,z-1.6,.106,1.41)
    box(x,y+2.72,z-1.6,(1.28,.102,.132),WOOD)
    for side,width,drop in ((-1,.33,.31),(1,.222,.23)):
        px=x+side*.52
        pole(px,y+2.47,z-1.6,.023,.19,BRASS)
        age=max(0.,t-chimes.get('low' if side<0 else 'high',-100.))
        swing=.23*math.exp(-age*2.9)*math.sin(age*17.)
        add('harbor_bell',(px+.26*math.sin(swing),y+2.15,z-1.6),(width,drop,width),BRASS,roll=swing)
        add('sphere',(px+.35*math.sin(swing),y+1.98-drop*.5,z-1.6),(.058,.078,.058),(.37,.25,.13))
    answer=t-chimes.get('answer',-100.)-.42
    if 0.<answer<4.7:
        ax,az=crossing.FAR_BANK
        for i in range(3):
            r=(answer-.33*i)*1.4
            if r>.05:
                add('thin_ripple',(ax-2.,height(ax-2.,az)+.23,az),(r,.08,r*.64),(.32,.63,.61),glow=max(.03,.22-r*.038))
    # A tilted hull and its crooked row of seven tally marks.
    wx,wz=crossing.WRECK;wy=height(wx,wz)
    add('ferry_hull',(wx+1.28,wy+.11,wz),(1.1,1.06,1.),(1.,1.,1.),-.32,roll=-.15)
    c=viewer['character'] if viewer else {}
    record=c.get('crossing',{})
    clues=record.get('clues',())
    inspected=crossing.STAGES.index(crossing.stage(c))>crossing.STAGES.index('wreck')
    raised=inspected or 'lift' in clues
    progress=min(1.,max(0.,(t-chimes.get('lift',-99.))/.83)) if raised else 0.
    angle=-2.29*progress*progress*(3.-2.*progress)
    yaw=-.32
    def plank_local(sx,sy,sz):
        # Pivot along the right edge, where one bolt still holds the seat.
        ax=(sx-.47)*math.cos(angle)-sy*math.sin(angle)+.47
        ay=(sx-.47)*math.sin(angle)+sy*math.cos(angle)
        return wx+.53+ax*math.cos(yaw)+sz*math.sin(yaw),wy+.74+ay,wz-ax*math.sin(yaw)+sz*math.cos(yaw)
    add('dock_plank',plank_local(0,0,0),(.47,.070,.91),CEDAR,yaw,roll=angle)
    for j in range(7):
        pos=plank_local(-.12+.037*(j%2),-.078,-.60+j*.18)
        add('cube',pos,(.130,.012,.014),(.18,.103,.054),yaw+(.27 if j==6 else 0.),roll=angle)
    add('cylinder',plank_local(.37,.076,-.71),(.038,.021,.038),BRASS,yaw,-5,roll=angle)
    if raised and not inspected and 'glass' not in clues:
        box(wx+.38,wy+.693,wz+.28,(.19,.055,.18),WOOD)
        add('sphere',(wx+.38,wy+.846,wz+.28),(.105,)*3,(.075,.43,.58),glow=-5)
        add('sphere',(wx+.338,wy+.902,wz+.358),(.019,.021,.013),(.72,.91,.94),glow=.28)
        add('ring',(wx+.32,wy+.752,wz+.275),(.118,.073,.054),(.15,.37,.25),pitch=1.2)
    # Ruben dries ribbons here when the wind no longer reaches his temple.
    wx,wz=crossing.WIND_POST;wy=height(wx,wz)
    pole(wx+1.54,wy+2.02,wz,.091,2.1);box(wx+1.54,wy+3.75,wz,(1.35,.059,.07),WOOD)
    for j in range(8):
        px=wx+.45+j*.31
        add('sleeve',(px,wy+3.42+math.sin(j)*.09,wz+.04),(.087,.30,.024),
            JADE if j%2 else (.76,.65,.38),roll=.16+.14*math.sin(t*2.+j*.7))
    # An ink-stained ledger where the first conversation takes place.
    x,z=-5.35,8.15;y=height(x,z)
    box(x,y+.92,z,(.68,.075,.42))
    for sx in (-.53,.53):
        for sz in (-.29,.29):box(x+sx,y+.44,z+sz,(.042,.46,.042),WOOD)
    for side in (-1,1):
        add('cube',(x+side*.183,y+1.044,z),(.186,.032,.267),(.78,.703,.53),roll=-side*.06)
    lamp(x-.44,y+1.19,z+.21,.64)
    result=crossing.ending(c)
    if not result:return
    if result=='watch':
        trip=viewer.get('ferry_trip')
        if trip:
            bx,bz=crossing.boat_position(trip['east'],trip['time']/crossing.RIDE_TIME)
        else:
            east=viewer.get('ferry_east',False)
            bx,bz=crossing.boat_position(east,0.)
        by=height(bx,bz)+.14+.019*math.sin(t*1.8)
        add('ferry_hull',(bx,by,bz),(1.,1.,1.),(1.,1.,1.))
        for dx in (-.78,.34,.99):box(bx+dx,by+.42,bz,(.175,.043,.58))
        pole(bx-1.54,by+.67,bz,.042,.64);lamp(bx-1.54,by+1.42,bz,.75)
        add('sleeve',(bx+.26,by+.68,bz-.69),(.041,.82,.044),WOOD,roll=1.25+(.23*math.sin(t*3.) if trip else 0.))
    else:
        x,z=crossing.LANDING;y=height(x,z)
        box(x-.3,y+.86,z+1.92,(1.19,.46,.088),JADE)
        for sx in (-.96,.96):pole(x-.3+sx,y+.56,z+1.92,.083,.62)
        for j in range(7):
            box(x-1.04+.235*j,y+.88,z+1.822,(.022,.155,.011),BRASS,(-.19 if j==6 else 0.))
        start=viewer.get('ferry_lights')
        age=max(0.,world_time-start) if start is not None else 0.
        for j in range(9):
            f=min(1.,max(0.,(age-j*.49)/9.))
            lx=x+2.2+j*.55+2.4*f+math.sin(t*.32+j)*.095
            lz=z+1.9+math.sin(j*1.6)*.54+f*(4.+j*.38)
            ly=height(lx,lz)+.275+.027*math.sin(t*1.44+j*.8)
            add('ferry_hull',(lx,ly,lz),(.155,.26,.205),(.96,.84,.61),j*.73)
            lamp(lx,ly+.143,lz,.55)
