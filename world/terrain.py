"""Deterministic continuous terrain and world landmarks."""
import math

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


def height(x,z):
    base = _valley_height(x,z)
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

def biome(x,z):
    if z < -32: return 'water' if x < 20 else 'air'
    if x > 55: return 'fire'
    return 'earth'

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
NPCS=[{'id':'sena','name':'Keeper Sena','x':-4.,'z':8.,'element':'water'}, {'id':'taro','name':'Taro · Wayfarer','x':6.,'z':15.,'element':'earth'}, {'id':'orin','name':'Orin · Archivist','x':87.,'z':-108.,'element':'air'}]
LORE=[('The First Promise','The temples were never locks. They were listening places. The spirits crossed when people stopped hearing them.'), ('A Name in the Snow','A spirit without a remembered name becomes a hunger. Speak to the small ones before you raise your fists.'), ('Ashes of the Accord','Keeper Nahl tried to silence grief itself. His vessel broke, and every unspoken sorrow escaped.'), ('The Hollow Keeper','Nahl waits between worlds, carrying a thousand voices. Return the three echoes. Then give him his own name.')]

def props():
    import random
    rng=random.Random(214)
    out=[]
    for i in range(480):
        x,z=rng.uniform(-202,202),rng.uniform(-202,202)
        if any(math.hypot(x-p['x'],z-p['z']) < (15 if p['kind']!='village' else 21) for p in LANDMARKS): continue
        kind='rock' if biome(x,z)=='fire' or rng.random()<.20 else 'tree'
        out.append((kind,x,z,rng.uniform(.7,1.6),rng.random()*6.28))
    return out

def ferry_channel(x,z):
    return 2.<z<27. and abs(x-river_center(z))<5.


PROPS=[prop for prop in props() if archive_distance(prop[1],prop[2])>34 and not ferry_channel(prop[1],prop[2])]

def blocked(x,z,r=.45,*,altitude=None):
    # Consistent server-side collision for trunks, boulders, and village buildings.
    if archive_distance(x,z)<31:
        for cx,cz,radius,tall in ARCHIVE_COLUMNS:
            if (x-cx)**2+(z-cz)**2 < (radius+r)**2:
                if altitude is None or altitude<height(cx,cz)+tall+.75:
                    return True
    for kind,px,pz,s,yaw in PROPS:
        rr=(.55 if kind=='tree' else 1.25)*s+r
        if abs(x-px)<rr and abs(z-pz)<rr and (x-px)**2+(z-pz)**2<rr*rr:
            if altitude is None or altitude<height(px,pz)+(7.9 if kind=='tree' else 2.)*s:
                return True
    for hx,hz in [(-12,15),(12,23),(-13,29)]:
        if abs(x-hx)<3+r and abs(z-hz)<2.7+r:
            if altitude is None or altitude<height(hx,hz)+5.1:
                return True
    return False
