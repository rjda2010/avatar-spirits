"""The kingfisher at the source. Feather colouring is baked in vertex space."""
import math
import numpy as np
from engine.camera import look_at, perspective
from engine.cast_models import strand
from engine.geometry import sphere, transformed, triangle
from world.gardens import CAVE
from world.terrain import height

CREST = (.10,.58,.64)
AZURE = (.07,.32,.49)
INK = (.04,.10,.15)
BREAST = (.98,.48,.13)
MILK = (.99,.91,.73)


def feather(start,end,width,color):
    v = np.linspace(0.,1.,9)
    line = np.asarray(start)[None,:]*(1.-v[:,None])+np.asarray(end)[None,:]*v[:,None]
    line[:,1] += .035*np.sin(v*math.pi)
    plume = strand(line, width*(.10+np.sin(v**.77*math.pi)),color,sides=7,material=0.)
    plume[:,6:9] *= (.94+.12*plume[:,4:5])
    return plume


def meshes():
    unit = sphere(22,16)
    def oval(at,size,color):
        return transformed(unit,at,size,color)

    chest = oval((0,0,0),(.337,.335,.47),CREST)
    plumage = chest[:,1]+chest[:,2]*.56
    chest[plumage < .03,6:9] = BREAST
    chest[(plumage >= .03) & (plumage < .09),6:9] = MILK
    body = [chest]
    head = [oval((0.,0.,0.),(.291,.268,.298),AZURE),
            oval((0.,-.13,-.09),(.22,.146,.204),MILK)]
    for side in (-1,1):
        for i in range(6):
            body.append(feather((side*(.21+.017*i),.12-i*.027,-.17),
                                (side*(.16+.018*i),.08-.042*i,.55-i*.045),
                                .096, CREST if i<2 else AZURE))
            body.append(feather((side*.15,.115,.17),
                                (side*(.02+i*.026),-.12,.78-i*.04),.054,AZURE))
            body.append(oval((side*.338,.095-.018*i,-.12+i*.046),(.014,.028,.019),(.40,.93,.87)))
        head.append(oval((side*.226,-.005,-.109),(.059,.09,.151),INK))
        head.append(oval((side*.242,-.063,.06),(.053,.074,.102),BREAST))
        head.append(oval((side*.237,-.095,.132),(.051,.059,.087),MILK))
        for i in range(5):
            head.append(feather((side*i*.041,.188-.006*i*i,-.112),
                                (side*i*.053,.29-i*i*.011,.27-.021*i),.056,CREST if i%2 else (.16,.75,.73)))
            head.append(oval((side*(.23-.005*i),.108+.01*i,.13-.067*i),(.026,.02,.025),(.22,.91,.85)))
        beak = []
        for sign,tint in ((1,INK),(-1,(.82,.33,.09))):
            a,b,c = (side*.105,-.027,-.251),(0.,sign*.070-.022,-.24),(0.,-.074,-.645)
            triangle(beak,a,b,c,tint)
        head.append(np.array(beak,dtype='f4'))
    # Interlaced bronze reeds wrap a shallow nest.
    reeds = []
    for i in range(8):
        a = np.linspace(0.,math.tau,65)
        radius = .43+.027*i+.042*np.cos(11*a+i*math.pi)
        path = np.stack((radius*np.sin(a),.038*i+.036*np.sin(5*a+i),radius*np.cos(a)),axis=1)
        reeds.append(strand(path,np.full(len(a),.031),(.79,.43+.025*i,.17),material=0.))
    return dict(kingfisher_body=np.concatenate(body),kingfisher_head=np.concatenate(head),
                bronze_nest=np.concatenate(reeds))


def draw(add, lights, t, finished, close_up):
    x,z = CAVE
    y = height(x,z)
    add('cylinder',(x,y+.47,z),(.68,.56,.68),(.29,.57,.45),glow=-14)
    add('bronze_nest',(x,y+1.05,z),(1.,1.,1.),(1.,1.,1.),glow=-5)
    add('cylinder',(x,y+1.17,z),(.54,.075,.54),(.39,.24,.14))
    by = y+1.54+.021*math.sin(3.2*t)
    head_y = by+.262
    yaw = .17+.14*math.sin(1.81*t)
    if finished and not close_up:
        head_y -= .092
        yaw = -.97
    add('kingfisher_body',(x,by,z),(1.,1.,1.),(1.,1.,1.))
    add('kingfisher_head',(x,head_y,z-.205),(1.,1.,1.),(1.,1.,1.),yaw)
    blink = min(1.,abs((t+1.5)%4.8-.1)*16.) if close_up or not finished else 0.
    for sign in (-1,1):
        for u,v,w,r,tint in ((.188,.013,-.203,.053,INK),(.195,.029,-.248,.015,(1.,1.,1.))):
            dx = u*sign*math.cos(yaw)+w*math.sin(yaw)
            dz = w*math.cos(yaw)-u*sign*math.sin(yaw)
            if r>.02 or blink>.5:
                add('sphere',(x+dx,head_y+v,z-.205+dz),(r,r*(.11+.95*blink),r),tint,glow=.46 if r<.02 else 0.)
    lights.extend(((x+.3,y+2.7,z-1.6,4.2,(.94,.76,.53)),(x-1.2,y+2.6,z+.85,4.,(.26,.64,.87))))


class NestCamera:
    portrait = True
    hide_viewer = True
    speaker = 'kingfisher'

    def __init__(self, aspect, age):
        x,z = CAVE
        y = height(x,z)
        u = 1.-math.exp(-max(0.,age)*.63)
        self.eye = np.array((x+1.50+.17*u,y+2.28-.11*u,z-2.43+.32*u))
        self.target = np.array((x,y+1.32,z-.05))
        self.distance = float(np.linalg.norm(self.target-self.eye))
        self.vp = perspective(math.radians(41.),aspect) @ look_at(self.eye,self.target)
