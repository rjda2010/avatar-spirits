"""Deterministic continuous terrain and world landmarks."""
import math
from world.gardens import BEDS, CHANNELS, MARKET, VALLEY, WHEEL

def _valley_height(x,z):
    # Soft starting valley, sculpted ridges towards each nation's borders.
    r = math.hypot(x,z)
    base = 1.1*math.sin(x*.035)*math.cos(z*.042)+.55*math.sin((x+z)*.083)
    ridge = max(0,(r-48)/145)**1.5
    return base + ridge*(8+8*math.sin(x*.026+z*.019)**2)


ARCHIVE = {'id':'archive','name':'The Drowned Archive','x':-148.,'z':106.,'kind':'archive','nation':'water'}
ARCHIVE_ENTRY = (-122., 106.)
ARCHIVE_ARENA = (-151., 106.)
ARCHIVE_CACHE = (-157., 106.)
ARCHIVE_BELLS = (
    {'id':'reed','name':'Reed Bell','x':-145.,'z':122.},
    {'id':'silt','name':'Silt Bell','x':-164.,'z':113.},
    {'id':'tide','name':'Tide Bell','x':-153.,'z':89.},
)
ARCHIVE_LEVEL = _valley_height(ARCHIVE['x'], ARCHIVE['z'])
ARCHIVE_COLUMNS = tuple(
    (ARCHIVE_ARENA[0]+20*math.cos(angle), ARCHIVE_ARENA[1]+20*math.sin(angle), 1.0, tall)
    for angle,tall in ((.48,7.5),(1.05,5.6),(1.60,7.2),(2.13,4.0),(2.73,6.2),
                       (3.56,7.4),(4.17,3.7),(4.72,6.6),(5.27,5.1),(5.84,7.2))
) + ((-129.5,101.4,1.1,6.5),(-129.5,110.6,1.1,6.5))


def archive_distance(x,z):
    return math.hypot(x-ARCHIVE['x'], z-ARCHIVE['z'])


# Basalt flanks leave a walkable passage through the water curtain.
GARDEN_COLUMNS = tuple(
    (120.+sign*offset, z, width, tall)
    for sign in (-1, 1)
    for offset,z,width,tall in ((7.,168.,4.1,14.), (13.,167.,4.5,17.),
                               (19.,164.,4.4,11.), (23.,159.,3.3,7.),
                               (6.,174.,3.6,12.))
) + ((120.,176.,3.4,14.),)

# Half widths and depths, full heights. Shared by the walking and camera sweeps.
GARDEN_SOLIDS = tuple((x,z,2.1,.68,4.65) for x,z in MARKET) + ((*WHEEL,3.51,1.17,7.2),)


def garden_planted(x, z):
    """Keep the pond, flower beds, stalls and aqueducts free of ground cover."""
    if ((x-120.)/8.)**2 + ((z-162.)/6.)**2 < 1:
        return False
    if 98 < x < 114 and 117 < z < 125:
        return False
    if any((x-bx)**2+(z-bz)**2 < 8 for bx,bz in BEDS):
        return False
    for (ax,az),(bx,bz) in CHANNELS:
        dx,dz = bx-ax,bz-az
        t = min(1., max(0., ((x-ax)*dx+(z-az)*dz)/(dx*dx+dz*dz)))
        if (x-ax-t*dx)**2 + (z-az-t*dz)**2 < 1.4:
            return False
    return True


def height(x,z):
    base = _valley_height(x,z)
    if 72. < x < 168. and 94. < z < 190.:
        distance = math.hypot(x-VALLEY[0],z-VALLEY[1])
        if distance < 48:
            blend = min(1., (48.-distance)/17.)
            blend *= blend*(3.-2.*blend)
            return base+(9.-base)*blend
    if z > 140. and -72. < x < -18.:
        distance = math.hypot(x+45., z-166.)
        if distance < 26.:
            blend = min(1., (26.-distance)/12.)
            blend *= blend*(3.-2.*blend)
            return base+(_valley_height(-45.,166.)-base)*blend
    distance = archive_distance(x,z)
    if distance >= 42:
        return base
    blend = min(1., (42-distance)/11)
    blend *= blend*(3-2*blend)
    # The circular flooded walk has dry causeways between the central court and the bells.
    margin = min(1., max(0., min(distance-18,25-distance))/1.45)
    causeway = min(1., max(0., (min(abs(z-106),abs(x+150))-2.5)/1.6))
    floor = ARCHIVE_LEVEL-.54*margin*causeway
    return base+(floor-base)*blend

def _region(x,z):
    if z < -32: return 'water' if x < 20 else 'air'
    if x > 55: return 'fire'
    return 'earth'

def biome(x,z):
    if (x-VALLEY[0])**2 + (z-VALLEY[1])**2 < 45.**2:
        return 'earth'
    return _region(x,z)

def river_center(z):
    return 34. + 8. * math.sin(z * .022)


def ground_color(x,z):
    b=biome(x,z)
    n=.018*math.sin(x*.045+z*.037)
    colors={'earth':(.22,.39,.28),'fire':(.28,.24,.26),'water':(.67,.80,.84),'air':(.43,.57,.48)}
    c=colors[b]
    if abs(x-river_center(z)) < 4.2: c=(.23,.42,.38)
    return tuple(max(0,v+n) for v in c)

LANDMARKS = [
 {'id':'haven','name':'Lantern Haven','x':0.,'z':12.,'kind':'village','nation':'earth'},
 {'id':'grove','name':'The Whispering Grove','x':-65.,'z':48.,'kind':'shrine','nation':'earth'},
 {'id':'frost','name':'Mirrorwater Sanctuary','x':-82.,'z':-85.,'kind':'shrine','nation':'water'},
 {'id':'ember','name':'Cinder Gate','x':103.,'z':57.,'kind':'shrine','nation':'fire'},
 {'id':'sky','name':'Temple of the Last Wind','x':90.,'z':-112.,'kind':'temple','nation':'air'},
 {'id':'rift','name':'The Hollow Between','x':4.,'z':-160.,'kind':'rift','nation':'air'},
 {'id':'cave','name':'Cave of Remembered Names','x':-139.,'z':4.,'kind':'cave','nation':'earth'},
]
ATLAS_LANDMARKS = (*LANDMARKS, ARCHIVE)
NPCS=[{'id':'sena','name':'Keeper Reijer','x':-4.,'z':8.,'element':'water'}, {'id':'taro','name':'Naoufal · Wayfarer','x':6.,'z':15.,'element':'earth'}, {'id':'orin','name':'Ruben · Archivist','x':87.,'z':-108.,'element':'air'}]
LORE=[('The First Promise','The temples were never locks. They were listening places. The spirits crossed when people stopped hearing them.'), ('A Name in the Snow','A spirit without a remembered name becomes a hunger. Speak to the small ones before you raise your fists.'), ('Ashes of the Accord','Keeper Nahl tried to silence grief itself. His vessel broke, and every unspoken sorrow escaped.'), ('The Hollow Keeper','Nahl waits between worlds, carrying a thousand voices. Return the three echoes. Then give him his own name.')]

def collectible_available(item, opened, character):
    if item['kind'] == 'lore':
        return 'lore'+str(item['lore']) not in character['lore']
    return item['id'] not in opened


def props():
    import random
    rng=random.Random(214)
    out=[]
    for i in range(480):
        x,z=rng.uniform(-202,202),rng.uniform(-202,202)
        if any(math.hypot(x-p['x'],z-p['z']) < (15 if p['kind']!='village' else 21) for p in LANDMARKS): continue
        # Keep the original random sequence so old saves retain their scenery.
        kind='rock' if _region(x,z)=='fire' or rng.random()<.20 else 'tree'
        out.append((kind,x,z,rng.uniform(.7,1.6),rng.random()*6.28))
    return out

def ferry_channel(x,z):
    return 2.<z<27. and abs(x-river_center(z))<5.


PROPS=[prop for prop in props() if archive_distance(prop[1],prop[2])>34 and not ferry_channel(prop[1],prop[2])]

HAVEN_MAPLES = ((-8,20,1.52),(8,13,1.28),(-6,31,1.55),(16,6,1.15),
                (24,34,1.5),(-19,7,1.2),(27,3,1.41),(-7,1,1.3),(11,2,1.33))
# Keep the landing circles and the two letter stands clear of tree trunks.
PROPS = [prop for prop in PROPS if math.hypot(prop[1]+45, prop[2]-166) > 17.]
PROPS.extend(('maple',x,z,scale,x*.46) for x,z,scale in HAVEN_MAPLES)
PROPS = [prop for prop in PROPS if math.hypot(prop[1]-120, prop[2]-142) > 35.]
PROPS.extend(('maple',x,z,scale,x*.35) for x,z,scale in (
    (95,131,1.3), (96,144,1.5), (107,154,1.1), (135,156,1.3),
    (142,148,1.5), (146,135,1.3), (139,119,1.3), (99,114,1.2)))


# ---------------------------------------------------------------- 1.9 landmarks
# Haven gets a lantern tower you can see from the Grove, stone lanterns light the
# road between them, and the Grove becomes a ring of ancient trees and standing
# stones with an open side facing Haven. Positions are shared data so the
# simulation (collision) and the renderer (meshes, lights) always agree.
def _clear(x,z,room):
    return all(math.hypot(x-px,z-pz)>room+.55*s for _,px,pz,s,_ in PROPS)


def _route_lanterns():
    grove=next(l for l in LANDMARKS if l['id']=='grove')
    sx,sz=0.,12.;ex,ez=grove['x'],grove['z']
    length=math.hypot(ex-sx,ez-sz);ux,uz=(ex-sx)/length,(ez-sz)/length
    out=[]
    for i,t in enumerate((.17,.27,.37,.47,.57,.67,.77,.86)):
        for side in ((2.9,-2.9) if i%2 else (-2.9,2.9)):
            x=sx+(ex-sx)*t-uz*side;z=sz+(ez-sz)*t+ux*side
            if _clear(x,z,1.3):
                out.append((round(x,2),round(z,2)));break
    return tuple(out)


ROUTE_LANTERNS=_route_lanterns()
HAVEN_TOWER=(-17.5,36.5)
HAVEN_WELL=(7.5,9.5)
HAVEN_NORTH_GATE=(-2.5,-9.5,math.radians(-18))
GROVE_CENTER=(-65.,48.)
GROVE_APPROACH=math.atan2(0.-GROVE_CENTER[0],12.-GROVE_CENTER[1])
GROVE_GATE=(-45.5,37.2,GROVE_APPROACH)


def gate_posts(gate,span=3.1):
    cx,cz,yaw=gate
    cs,sn=math.cos(yaw),math.sin(yaw)
    return ((cx-cs*span,cz+sn*span),(cx+cs*span,cz-sn*span))


def _grove_ring(count,radius,wobble,gap,seed):
    out=[]
    for i in range(count):
        a=i*math.tau/count+seed
        if abs((a-GROVE_APPROACH+math.pi)%math.tau-math.pi)<gap:continue
        r=radius+wobble*math.sin(i*1.7+seed)
        x,z=GROVE_CENTER[0]+math.sin(a)*r,GROVE_CENTER[1]+math.cos(a)*r
        if _clear(x,z,1.6):out.append((round(x,2),round(z,2),a))
    return tuple(out)


GROVE_TREES=tuple((x,z,2.05+.35*math.sin(i*2.3),a) for i,(x,z,a) in enumerate(_grove_ring(12,19.,2.2,.62,.21)))
GROVE_STONES=_grove_ring(7,14.5,.8,1.25,.05)
# (x, z, radius) solid footprints for the new pieces; gate roadways stay open.
DECOR_COLLIDERS=(
    tuple((x,z,.42) for x,z in ROUTE_LANTERNS)
    +((*HAVEN_TOWER,1.75),(*HAVEN_WELL,1.05))
    +tuple((px,pz,.48) for gate in (HAVEN_NORTH_GATE,GROVE_GATE) for px,pz in gate_posts(gate))
    +tuple((x,z,.55*s) for x,z,s,_ in GROVE_TREES)
    +tuple((x,z,.95) for x,z,_ in GROVE_STONES)
)

# Boulders are solid domes you can stand on, not invisible pillars.
# The profile follows the rendered crag mesh: (distance from centre / footprint, height / scale).
ROCK_FOOTPRINT=1.22
ROCK_PROFILE=((0.,1.28),(.40,1.25),(.58,1.0),(.74,.74),(.90,.36),(1.,0.))
# Highest ledge a walking character climbs without jumping.
STEP_HEIGHT=.55
# Boulders whose peak is at most this far above the feet can be walked over.
CLIMB_HEIGHT=1.2
_CELL=6.
_GRID={}
for _prop in PROPS:
    _reach=(ROCK_FOOTPRINT if _prop[0]=='rock' else .55)*_prop[3]+1.2
    for _cx in range(int((_prop[1]-_reach)//_CELL),int((_prop[1]+_reach)//_CELL)+1):
        for _cz in range(int((_prop[2]-_reach)//_CELL),int((_prop[2]+_reach)//_CELL)+1):
            _GRID.setdefault((_cx,_cz),[]).append(_prop)
_ROCK_BASE={(p[1],p[2]):height(p[1],p[2]) for p in PROPS if p[0]=='rock'}


def nearby_props(x,z):
    return _GRID.get((int(x//_CELL),int(z//_CELL)),())


def props_in_bounds(x0,z0,x1,z1):
    """Deduplicate objects spanning several cells of a swept camera or actor."""
    seen = set()
    for i in range(math.floor(min(x0,x1)/_CELL),math.floor(max(x0,x1)/_CELL)+1):
        for j in range(math.floor(min(z0,z1)/_CELL),math.floor(max(z0,z1)/_CELL)+1):
            for prop in _GRID.get((i,j),()):
                if prop not in seen:
                    seen.add(prop)
                    yield prop


def _rock_profile(u):
    for (u0,h0),(u1,h1) in zip(ROCK_PROFILE,ROCK_PROFILE[1:]):
        if u<=u1:
            return h0+(h1-h0)*(u-u0)/(u1-u0)
    return 0.


def rock_surface(x,z):
    """World height of the highest boulder surface at (x,z), or -inf off the rocks."""
    top=-math.inf
    for kind,px,pz,s,_ in nearby_props(x,z):
        if kind!='rock':continue
        reach=ROCK_FOOTPRINT*s
        d2=(x-px)**2+(z-pz)**2
        if d2>=reach*reach:continue
        top=max(top,_ROCK_BASE[(px,pz)]+_rock_profile(math.sqrt(d2)/reach)*s)
    return top


def floor_height(x,z):
    """Where feet rest: the terrain, or the top of a boulder."""
    return max(height(x,z),rock_surface(x,z))


def blocked(x,z,r=.45,*,altitude=None,feet=None):
    # Consistent server-side collision for trunks, boulders, and village buildings.
    # altitude: something airborne (glider, projectile) passes over obstacles below it.
    # feet: a walking character steps up low boulders and is stopped by tall ones.
    if 97. < x < 120. and 117. < z < 166.:
        for cx, cz, width, depth, tall in GARDEN_SOLIDS:
            if abs(x-cx)<width+r and abs(z-cz)<depth+r:
                if altitude is None or altitude < height(cx,cz)+tall:
                    return True
    if 91. < x < 149. and 153. < z < 182.:
        for cx, cz, radius, tall in GARDEN_COLUMNS:
            if (x-cx)**2+(z-cz)**2 < (radius+r)**2:
                if altitude is None or altitude < height(cx,cz)+tall:
                    return True
    if archive_distance(x,z)<31:
        for cx,cz,radius,tall in ARCHIVE_COLUMNS:
            if (x-cx)**2+(z-cz)**2 < (radius+r)**2:
                if altitude is None or altitude<height(cx,cz)+tall+.75:
                    return True
    for kind,px,pz,s,yaw in nearby_props(x,z):
        if kind=='rock':
            if altitude is not None or feet is not None:
                continue  # Handled against the real boulder surface below.
            rr=1.05*s+r
        else:
            rr=.55*s+r
        if abs(x-px)<rr and abs(z-pz)<rr and (x-px)**2+(z-pz)**2<rr*rr:
            if altitude is None or altitude<height(px,pz)+7.9*s:
                return True
    if altitude is not None:
        if altitude<rock_surface(x,z):
            return True
    elif feet is not None:
        edge=r*.6
        for kind,px,pz,s,_ in nearby_props(x,z):
            if kind!='rock':continue
            reach=ROCK_FOOTPRINT*s
            base=_ROCK_BASE[(px,pz)]
            # Low stones are stepped over; a boulder taller than the hips needs a jump.
            allowance=STEP_HEIGHT if base+ROCK_PROFILE[0][1]*s<=feet+CLIMB_HEIGHT else .18
            # The body edge may brush a slope, but must not sink into a rock face.
            for ox,oz,extra in ((0.,0.,0.),(edge,0.,.45),(-edge,0.,.45),(0.,edge,.45),(0.,-edge,.45)):
                d2=(x+ox-px)**2+(z+oz-pz)**2
                if d2>=reach*reach:continue
                if base+_rock_profile(math.sqrt(d2)/reach)*s>feet+allowance+extra:
                    return True
    for hx,hz in [(-12,15),(12,23),(-13,29)]:
        if abs(x-hx)<3+r and abs(z-hz)<2.7+r:
            if altitude is None or altitude<height(hx,hz)+5.1:
                return True
    for cx,cz,radius in DECOR_COLLIDERS:
        if abs(x-cx)<radius+r and (x-cx)**2+(z-cz)**2<(radius+r)**2:
            if altitude is None or altitude<height(cx,cz)+(9.5 if radius>1.5 else 4.):
                return True
    return False
