"""Terrain and vegetation meshes for the real-time landscape."""
import math
import random

import numpy as np
from PIL import Image, ImageDraw

from engine.geometry import cone, triangle
from world.terrain import ATLAS_LANDMARKS, ARCHIVE, ARCHIVE_ARENA, ARCHIVE_BELLS, ARCHIVE_CACHE, ARCHIVE_COLUMNS, ARCHIVE_LEVEL, biome, height, river_center


def terrain_mesh():
    axis = np.arange(-220, 222, 2, dtype='f4')
    x, z = np.meshgrid(axis, axis, indexing='ij')
    radius = np.hypot(x, z)
    y = np.sin(x*.035)*np.cos(z*.042)*1.1 + np.sin((x+z)*.083)*.55
    y += (np.maximum(radius-48, 0)/145)**1.5 * (8+8*np.sin(x*.026+z*.019)**2)
    archive=np.hypot(x-ARCHIVE['x'],z-ARCHIVE['z'])<42
    shaped = archive | (np.hypot(x+45, z-166)<26) | (np.hypot(x-120, z-142)<48)
    y[shaped] = [height(float(px),float(pz)) for px,pz in zip(x[shaped],z[shaped])]
    dx, dz = np.gradient(y, 2, 2, edge_order=2)
    normal = np.stack((-dx, np.ones_like(y), -dz), axis=-1)
    normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
    vertices = np.concatenate(
        (np.stack((x,y,z),axis=-1), normal, np.ones((*y.shape,4),dtype='f4')), axis=-1,
    )
    a,b,c,d = vertices[:-1,:-1],vertices[1:,:-1],vertices[1:,1:],vertices[:-1,1:]
    return np.stack((a,c,b,a,d,c),axis=-2).reshape(-1,10)


def trail_distance(x, z):
    distance = math.inf
    for end in ATLAS_LANDMARKS[1:]:
        dx, dz = end['x'], end['z'] - 12
        along = max(0., min(1., (x*dx+(z-12)*dz)/(dx*dx+dz*dz)))
        distance = min(distance, math.hypot(x-along*dx, z-12-along*dz))
    return distance


def trail_verges():
    """Anchor small rock gardens and grass tufts on the same road shoulders."""
    rng = random.Random(463)
    for end in ATLAS_LANDMARKS[1:]:
        dx,dz = end['x'],end['z']-12.
        length = math.hypot(dx,dz)
        for step in range(10, int(length)-10, 5):
            along = (step+rng.uniform(-1.5,1.5))/length
            across = rng.choice((-1,1))*rng.uniform(2.5,3.2)/length
            x,z = dx*along-dz*across,12+dz*along+dx*across
            if biome(x,z) not in ('earth','air') or abs(x-river_center(z))<6:
                continue
            if trail_distance(x,z)>2.35:
                yield x,z


def water_court():
    """A level sheet over the excavated moat and gaps between the causeways."""
    rows=[]
    y=ARCHIVE_LEVEL-.03
    for ix in range(-26,26):
        for iz in range(-26,26):
            x,z=ARCHIVE['x']+ix,ARCHIVE['z']+iz
            a,b,c,d=(x,y,z),(x+1,y,z),(x+1,y,z+1),(x,y,z+1)
            if min(height(v[0],v[2]) for v in (a,b,c,d)) < y:
                triangle(rows,a,c,b)
                triangle(rows,a,d,c)
    return np.array(rows,dtype='f4')


def tide_arch():
    """Recessed joints between the wedge stones of a tidal arch."""
    rows=[]
    spans=23
    for i in range(spans):
        a=math.pi*(i+.021)/spans
        b=math.pi*(i+.979)/spans
        outer=1.15+(.045 if i in (0,11,22) else 0.)
        front=.91+(.09 if i%4==0 else 0.)
        ring=[(.84,a),(outer,a),(outer,b),(.84,b)]
        p=[(r*math.cos(t),r*math.sin(t),z) for z in (-front,front) for r,t in ring]
        gray=.83+.15*math.sin(i*4.72)**2
        for j,k,l,m in ((0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
            triangle(rows,p[j],p[k],p[l],(gray,)*3)
            triangle(rows,p[j],p[l],p[m],(gray,)*3)
    return np.array(rows,dtype='f4')


def shore_pine():
    """A wind-pruned silhouette with a forked trunk and tiered needle fans."""
    rng=random.Random(310)
    rows=[]
    for i in range(6):
        a,b=i*math.tau/6,(i+1)*math.tau/6
        p,q=(.11*math.cos(a),0,.11*math.sin(a)),(.11*math.cos(b),0,.11*math.sin(b))
        triangle(rows,p,(.19,2.43,-.09),q,(.37,.30,.24))
    for j in range(17):
        h=.88+j*.09
        size=(2.70-h)*.42
        angle=j*2.39
        x=.12*h+math.cos(angle)*size*.60
        z=math.sin(angle)*size*.74
        top=(x+.20,h+.32,z)
        points=[]
        for i in range(13):
            a=i*math.tau/13
            r=size*rng.uniform(.74,1.12)
            points.append((x+r*math.cos(a),h+rng.uniform(-.13,.03),z+r*.72*math.sin(a)))
        for i in range(13):
            shade=rng.uniform(.68,1.1)
            tone=(.17*shade,.30*shade,.24*shade)
            triangle(rows,points[i],top,points[(i+1)%13],tone)
            triangle(rows,points[i],points[(i+1)%13],(x,h-.12,z),tone)
    return np.array(rows,dtype='f4')


def flat_annulus(inner):
    rows=[]
    for index in range(64):
        a,b=(index*math.tau/64,(index+1)*math.tau/64)
        p,q=(math.cos(a),0.,math.sin(a)),(math.cos(b),0.,math.sin(b))
        r,s=(q[0]*inner,0.,q[2]*inner),(p[0]*inner,0.,p[2]*inner)
        triangle(rows,p,r,q)
        if inner:triangle(rows,p,s,r)
    return np.array(rows,dtype='f4')


def archive_stones(add):
    """Baked blocks, bronze bell frames, and the vaulted entrance."""
    rng=random.Random(651)
    stone=(.82,.89,.86)
    bronze=(.56,.44,.26)
    cx,cz=ARCHIVE_ARENA
    floor=ARCHIVE_LEVEL
    for i,(x,z,width,tall) in enumerate(ARCHIVE_COLUMNS):
        base=height(x,z)
        add('cube',x,base+.14,z,(width+.33,.28,width+.33),stone,i*.25,16)
        add('cube',x,base+.45,z,(width,.14,width),stone,i*.25,16)
        courses=math.ceil(tall/.80)
        for course in range(courses):
            depth=width*(.92-course*.021)
            tone=rng.uniform(.82,1.0)
            add('cube',x,base+.75+course*.80,z,(depth,.395,depth),tuple(value*tone for value in stone),i*.25,16)
        add('cube',x,base+courses*.80+.38,z,(width+.12,.16,width+.12),stone,i*.25,16)
        if i%3==0:
            add('cube',x,base+courses*.80+.58,z,(width+.16,.08,width+.16),bronze,i*.25,7)
    # Worn pavers follow the entire route through the flooded court.
    for i in range(16):
        for side in (-1,1):
            x=-122.0-i*1.75
            z=106+side*.96
            y=height(x,z)
            add('cube',x,y-.073,z,(.82,.10,.91),stone,rng.uniform(-.018,.018),17)
    for i in range(56):
        angle=i*math.tau/56
        x,z=cx+math.cos(angle)*12.,cz+math.sin(angle)*12.
        add('cube',x,floor-.068,z,(.44,.091,.64),stone,-angle,17)
        add('cube',x,floor+.04,z,(.075,.031,.42),bronze,-angle,7)
    for i in range(24):
        angle=i*math.tau/24
        x,z=cx+math.cos(angle)*4.1,cz+math.sin(angle)*4.1
        add('cube',x,floor-.063,z,(.37,.095,.50),stone,-angle,17)
    for bell in ARCHIVE_BELLS:
        x,z=bell['x'],bell['z'];y=height(x,z)
        add('cylinder',x,y+.04,z,(2.35,.13,2.35),stone,material=17)
        add('cylinder',x,y+.19,z,(1.40,.15,1.40),stone,material=16)
        for side in (-1,1):
            add('cube',x+side*.89,y+1.57,z,(.22,1.43,.28),stone,side*.04,16)
            add('cube',x+side*.89,y+2.83,z,(.30,.13,.33),bronze,material=7)
        add('cube',x,y+3.07,z,(1.30,.16,.31),stone,material=16)
        add('cylinder',x,y+2.,z,(.54,.56,.54),bronze,material=7)
        add('cylinder',x,y+1.48,z,(.66,.11,.66),bronze,material=7)
    x,z=ARCHIVE_CACHE
    add('cube',x,floor+.39,z,(.81,.44,.58),stone,material=16)
    add('cube',x,floor+.87,z,(1.02,.11,.68),bronze,material=7)
    for i in range(56):
        angle=rng.random()*math.tau
        distance=rng.uniform(26,33)
        x,z=cx+math.cos(angle)*distance,cz+math.sin(angle)*distance
        if x>-133 and abs(z-106)<5:continue
        scale=rng.uniform(.20,.68)
        add(f'crag{i%4}',x,height(x,z)+scale*.22,z,(scale,scale*.58,scale*.84),stone,angle,16)
    rows=[]
    x,y,z=-129.5,floor+6.3,106.
    for i in range(17):
        a=(i+.034)*math.pi/17
        b=(i+.966)*math.pi/17
        tone=rng.uniform(.86,1.0)
        def point(angle,radius,side):
            return x+.96*side,y+radius*math.sin(angle),z+radius*math.cos(angle)
        for face,other in ((1,-1),(-1,1)):
            p,q,r,s=point(a,4.1,face),point(b,4.1,face),point(b,5.25,face),point(a,5.25,face)
            triangle(rows,p,q,r,(tone,)*3)
            triangle(rows,p,r,s,(tone,)*3)
            for radius in (4.1,5.25):
                p,q,r,s=point(a,radius,face),point(b,radius,face),point(b,radius,other),point(a,radius,other)
                triangle(rows,p,q,r,(tone,)*3)
                triangle(rows,p,r,s,(tone,)*3)
    mesh=np.array(rows,dtype='f4')
    mesh[:,9]=16
    return mesh


def leaf_texture():
    """Draw a cutout of backlit leaves along several overlapping twigs."""
    size = 320
    image = Image.new('RGBA',(size,size))
    draw = ImageDraw.Draw(image)
    rng = random.Random(278)
    for index in range(8):
        x = 148 + rng.uniform(-50,50)
        y = 289 + rng.uniform(-11,14)
        dx = rng.uniform(-125,125)
        dy = -rng.uniform(135,248)
        draw.line((x,y,x+dx,y+dy),fill=(89,71,42,255),width=2)
        for i in range(10):
            f = (i+1)/11
            ax,ay = x+dx*f,y+dy*f
            length = rng.uniform(17,45)*(1-f*.44)
            angle = (-1 if i%2 else 1)*rng.uniform(.54,1.22) - math.pi/2 + dx*.004
            fx,fy = math.cos(angle),math.sin(angle)
            width = length*rng.uniform(.24,.38)
            leaf = []
            for side, steps in ((1,range(9)),(-1,range(8,-1,-1))):
                for step in steps:
                    u = step/8
                    spread = math.sin(math.pi*u)**.83*width*side
                    leaf.append((ax+fx*length*u-fy*spread,ay+fy*length*u+fx*spread))
            light = rng.randrange(28)
            draw.polygon(leaf,fill=(54+light,83+light,31+light//2,255))
            draw.line((ax,ay,ax+fx*length*.85,ay+fy*length*.85),fill=(93+light,115+light,55+light//2,255))
    return image


def grass_mesh():
    rng = random.Random(41)
    rows = []
    for i in range(7):
        angle = i*2.4
        lean = rng.uniform(.14,.43)
        top = rng.uniform(.52,1.)
        base = .32*i/7
        width = rng.uniform(.037,.069)
        color = (rng.uniform(.78,.98),rng.uniform(.85,1.04),rng.uniform(.74,.96))
        left, right = None, None
        for level in range(5):
            t = level/4
            along = base + lean*t*t
            x,z = math.cos(angle)*along, math.sin(angle)*along
            edge = width*(1-t)
            a = (x-math.sin(angle)*edge,top*t,z+math.cos(angle)*edge)
            b = (x+math.sin(angle)*edge,top*t,z-math.cos(angle)*edge)
            if left is not None:
                tint = tuple(value*(.65+.4*t) for value in color)
                triangle(rows,left,a,right,tint)
                if level < 4:
                    triangle(rows,right,a,b,tint)
            left,right = a,b
    mesh = np.array(rows,dtype='f4')
    mesh[:,9] = 11
    return mesh


def crag_mesh(seed):
    """Jointed rock silhouette with irregular crests and geological layering."""
    rng = random.Random(seed)
    rows = []
    ring_count = 11
    radial = 22
    profile = [(rng.uniform(.70,1.18),rng.uniform(-.2,.2)) for _ in range(radial)]
    rings = []
    for layer in range(ring_count):
        t = layer/(ring_count-1)
        ring = []
        for index,(radius, crest) in enumerate(profile):
            a = index*math.tau/radial
            r = radius*(1-.63*t**2.1)*rng.uniform(.91,1.1)
            crest_height = crest*(.25+.55*t)
            if layer == ring_count-1:
                r *= .20
            ring.append((r*math.cos(a)+t*.25,2*t-1+crest_height,r*math.sin(a)-t*.17))
        rings.append(ring)
    for lower,upper in zip(rings,rings[1:]):
        for j in range(radial):
            k = (j+1)%radial
            tint = rng.uniform(.88,1.04)
            triangle(rows,lower[j],upper[k],lower[k],(tint,)*3)
            triangle(rows,lower[j],upper[j],upper[k],(tint,)*3)
    for index in range(radial):
        triangle(rows,(.25,.95,-.17),rings[-1][(index+1)%radial],rings[-1][index])
    return np.array(rows,dtype='f4')


BRANCH = cone(8,top=.48)


def tree_mesh(x,z,scale,rotation,conifer):
    """Build tapered branches and intersecting cutout foliage in world space."""
    rng = random.Random(round(x*481+z*727))
    root = np.array([x,height(x,z)-.18,z])
    pieces = []
    foliage = []

    def branch(a,b,radius,tint):
        up = b-a
        length = np.linalg.norm(up)
        up /= length
        right = np.cross(up,(0,0,1))
        right /= max(np.linalg.norm(right),1.e-6)
        forward = np.cross(right,up)
        frame = np.stack((right,up,forward),axis=1)
        mesh = BRANCH.copy()
        weight = np.array([radius,length*.5,radius])
        mesh[:,:3] = (mesh[:,:3]*weight)@frame.T + (a+b)*.5
        mesh[:,3:6] = (mesh[:,3:6]/weight)@frame.T
        mesh[:,6:9] = tint
        mesh[:,9] = 2
        pieces.append(mesh)

    def card(center,angle,extent,tall,tint):
        across = np.array([math.cos(angle),rng.uniform(-.40,.40),math.sin(angle)])*extent
        up = np.array([math.sin(angle)*.4,1.,-math.cos(angle)*.4])*tall
        corners = (center-across-up,center+across-up,center+across+up,center-across+up)
        tex = ((0,1),(1,1),(1,0),(0,0))
        normal = np.cross(across,up)
        normal /= np.linalg.norm(normal)
        for i in (0,1,2,0,2,3):
            foliage.append((*corners[i],*normal,*tex[i],tint,10.))

    h = scale*(7.0 if conifer else 6.3)
    lean = np.array([.55*math.cos(rotation),0.,.55*math.sin(rotation)])*scale
    fork = root+np.array([0,h*.51,0])+lean*.36
    tip = root+np.array([0,h*1.08,0])+lean
    branch(root,fork,.43*scale,(.71,.67,.57))
    branch(fork,tip,.25*scale,(.65,.62,.54))
    for i in range(9):
        angle = rotation+i*2.39996
        f = .41+i*.057
        start = root+np.array([0,h*f,0])+lean*f
        reach = scale*(1.35+math.sin(i*.42)*.7)
        if conifer:
            reach *= 1.35-i*.105
        horizontal = np.array([math.cos(angle),0,math.sin(angle)])
        end = start+horizontal*reach+np.array([0,scale*(.65 if conifer else 1.15),0])
        branch(start,end,.16*scale*(1-i*.057),(.68,.63,.52))
        for j in range(5):
            # Dark inner leaves, a broad sunlit crown and a drooping outer spray.
            tier = (.30,.68,.95,.79,.38)[j]
            center = start+(end-start)*(.45+j*.20)+np.array([0,scale*tier,0])
            center += np.array([rng.uniform(-.5,.5),rng.uniform(-.35,.35),rng.uniform(-.5,.5)])*scale
            extent = scale*rng.uniform(1.05,1.63)*(1-i*.032)
            tint = rng.uniform(.81,1.06)*(.83 if conifer else 1.)*(.74+.36*tier+.018*i)
            card(center,angle+j*.72,extent,extent*.81,tint)
            under = center + horizontal*(.24*scale)
            under[1] -= .36*scale
            card(under,angle+j*.72+1.35,extent*.92,extent*.77,tint*.83)
    return np.concatenate((*pieces,np.array(foliage,dtype='f4')))


def tiled_roof(x,y,z):
    """A curved hip roof with rolled eaves and staggered clay tiles."""
    rows = []
    width, depth = 3.72, 3.45

    def elevation(px,pz):
        cross = abs(pz)/depth
        hip = max(0.,(abs(px)-2.62)/(width-2.62))
        fall = min(1.,max(cross,hip))
        eave = .19*cross**6+.22*hip**5+.28*(hip*cross)**3
        return y+1.42*(1-fall)**1.33+eave

    # Share the tile boundaries so the sky cannot show through open seams.
    def tile(ix,iz):
        u,v = width*(ix/24-1),depth*(iz/11-1)
        ridge = .065*(ix%2)+.026*(iz%2)
        return x+u,elevation(u,v)+ridge,z+v

    grid = [[tile(i,j) for j in range(23)] for i in range(49)]
    for ix in range(48):
        for iz in range(22):
            tint = .87+.10*math.sin((ix//2)*23+iz*15)
            p,q,r,s = grid[ix][iz],grid[ix+1][iz],grid[ix+1][iz+1],grid[ix][iz+1]
            triangle(rows,p,r,q,(tint,.94*tint,.84*tint))
            triangle(rows,p,s,r,(tint,.94*tint,.84*tint))
    mesh = np.array(rows,dtype='f4')
    mesh[:,9] = 9
    # The cedar fascia follows the curved roofline, including the raised corners.
    fascia = []
    perimeter = ([row[0] for row in grid] + grid[-1][1:] +
                 [row[-1] for row in grid[-2::-1]] + grid[0][-2::-1])
    for a,b in zip(perimeter,perimeter[1:]):
        c,d = (b[0],b[1]-.19,b[2]),(a[0],a[1]-.19,a[2])
        triangle(fascia,a,b,c,(.74,.56,.40))
        triangle(fascia,a,c,d,(.62,.45,.32))
    trim = np.array(fascia,dtype='f4')
    trim[:,9] = 2
    return np.concatenate((mesh,trim))
