"""Authoritative gliding, thermal lift and individual time trials."""
from dataclasses import dataclass
import math

from config import WORLD_LIMIT
from world.rewards import give_item
from world.terrain import blocked, floor_height, height

GLIDER = 'silkwing_glider'
LAUNCH_SECONDS = 1.65
GATE_RADIUS = 4.6


@dataclass(frozen=True)
class Course:
    key: str
    title: str
    region: str
    launch: tuple[float, float]
    lift: float
    gates: tuple[tuple[float, float, float], ...]
    gold: int
    silver: int
    limit: int

    @property
    def heading(self):
        x, _, z = self.gates[0]
        return math.atan2(x-self.launch[0], z-self.launch[1])

    def gate_heading(self,index):
        x,_,z=self.gates[index]
        if index==0:return self.heading
        previous_x,_,previous_z=self.gates[index-1]
        return math.atan2(x-previous_x,z-previous_z)


COURSES = {
    course.key: course for course in (
        Course('haven', 'Haven Sweep', 'Lantern Haven', (8,36), 18.,
               ((21,16,39),(39,13,44),(53,10,49),(69,12,57),(90,12,61),(106,9,54),
                (103,9,39),(86,12,29),(65,12,18),(46,13,10),(29,11,1),(10,8,4)),
               18_000, 26_000, 48_000),
        Course('temple', 'Temple Traverse', 'High Sanctuaries', (91,-121), 21.,
               ((100,23,-136),(111,20,-153),(128,17,-154),(147,24,-143),(157,25,-122),(154,24,-103),
                (139,23,-91),(122,22,-81),(101,21,-78),(84,21,-86),(74,17,-100)),
               18_500, 27_000, 50_000),
        Course('marsh', 'Marsh Lanterns', 'Western marshes', (-119,83), 22.,
               ((-132,31,90),(-147,28,101),(-166,25,110),(-180,24,122),(-178,29,141),(-165,27,151),
                (-145,27,155),(-130,28,145),(-118,24,133),(-112,22,115),(-118,17,102)),
               19_500, 27_500, 52_000),
    )
}

# Center, radius and lift ceiling measured above the local ground.
UPDRAFTS = (
    (8.,36.,5.,22.), (63.,53.,9.,23.), (99.,57.,7.,22.), (87.,30.,10.,19.), (51.,12.,9.,21.), (35.,5.,9.,18.),
    (91.,-121.,5.,26.), (136.,-149.,11.,22.), (157.,-122.,10.,20.), (119.,-81.,10.,19.), (87.,-87.,9.,17.),
    (-119.,83.,5.,27.), (-177.,122.,11.,22.), (-170.,148.,9.,22.), (-137.,148.,10.,17.),
)


def has_glider(character):
    return GLIDER in character['lore']


def medal(course, milliseconds):
    return 'Goud' if milliseconds<=course.gold else 'Zilver' if milliseconds<=course.silver else 'Brons'


def valid_records(records):
    return isinstance(records,dict) and all(
        key in COURSES and type(value) is int and 0<value<=COURSES[key].limit
        for key,value in records.items()
    )


def at_launch(player):
    if player['gliding'] or player['y']>floor_height(player['x'],player['z'])+.40:
        return None
    return next((course for course in COURSES.values()
                 if math.hypot(player['x']-course.launch[0],player['z']-course.launch[1])<4.25),None)


def learn(sim,player):
    character=player['character']
    if has_glider(character):
        return False
    character['lore'].append(GLIDER)
    sim.emit('flight_notice',player=player['id'],title='Silkwing vrijgespeeld',
             subtitle='Spring en druk in de lucht nogmaals op de springtoets.')
    return True


def launch(sim,player,course):
    x,z=course.launch
    floor=height(x,z)
    player.update(x=x,z=z,y=floor,vy=0.,yaw=course.heading,gliding=True,glide_bank=0.,
                  dash=0.,block=False,moving=False,action='idle',anim=0.,message_time=0.)
    player['action_serial']+=1
    player['sky_result']=None
    player['sky_run']={'course':course.key,'gate':0,'ready':sim.time+LAUNCH_SECONDS}
    sim.emit('flight_launch',player=player['id'],yaw=course.heading)


def clear(player):
    player.update(gliding=False,glide_bank=0.,sky_run=None,sky_result=None)


def abandon(sim,player,reason):
    run=player['sky_run']
    if run:
        player['sky_result']={'course':run['course'],'status':reason,'at':sim.time}
        player['sky_run']=None


def toggle(sim,player):
    run=player['sky_run']
    if run and sim.time<run['ready']:
        return
    if player['gliding']:
        player.update(gliding=False,glide_bank=0.)
    elif has_glider(player['character']) and player['dash']<=0:
        player.update(gliding=True,block=False,action='idle',anim=0.,glide_bank=0.)
        player['action_serial']+=1


def glide_motion(sim,player,inp,dt):
    """Advance the deployed wing. Normal walking owns movement after landing."""
    if not player['gliding']:
        return False
    run=player['sky_run']
    if run and sim.time<run['ready']:
        course=COURSES[run['course']]
        progress=max(0.,1.-(run['ready']-sim.time)/LAUNCH_SECONDS)
        x,z=course.launch
        player.update(x=x,z=z,y=height(x,z)+course.lift*progress,vy=0.,moving=False)
        return True
    turn=0.
    mx,mz=inp.get('mx',0.),inp.get('mz',0.)
    if abs(mx)+abs(mz)>.05:
        desired=math.atan2(mx,mz)
        delta=(desired-player['yaw']+math.pi)%math.tau-math.pi
        turn=max(-2.75,min(2.75,delta*6.4))
    player['yaw']=(player['yaw']+turn*dt)%math.tau
    player['glide_bank']+=(turn*.17-player['glide_bank'])*min(1.,dt*11)
    player.update(block=False,moving=True)
    diving=inp.get('block',False)
    speed=16.0 if diving else 12.5
    x,z,y=player['x'],player['z'],player['y']
    dx,dz=math.sin(player['yaw'])*speed*dt,math.cos(player['yaw'])*speed*dt
    nx=max(-WORLD_LIMIT,min(WORLD_LIMIT,x+dx))
    nz=max(-WORLD_LIMIT,min(WORLD_LIMIT,z+dz))
    if not blocked(nx,z,altitude=y):x=nx
    if not blocked(x,nz,altitude=y):z=nz
    vertical=-7.8 if diving else -2.25
    if not diving:
        for cx,cz,radius,ceiling in UPDRAFTS:
            distance=math.hypot(x-cx,z-cz)
            if distance<radius:
                edge=min(1.,(radius-distance)/2.5)
                headroom=max(0.,min(1.,(height(cx,cz)+ceiling-y)/3.5))
                vertical=max(vertical,-2.25+11.5*edge*headroom)
    player['vy']+=(vertical-player['vy'])*min(1.,dt*5.5)
    floor=floor_height(x,z)
    y+=player['vy']*dt
    if y<=floor+.11:
        player.update(x=x,z=z,y=floor,vy=0.,gliding=False,glide_bank=0.)
        abandon(sim,player,'Geland voor de laatste poort')
    else:
        player.update(x=x,z=z,y=y)
    return True


def check_course(sim,player):
    run=player['sky_run']
    if not run or sim.time<run['ready']:
        return
    course=COURSES[run['course']]
    elapsed=round((sim.time-run['ready'])*1000)
    if elapsed>course.limit:
        abandon(sim,player,'Tijd verstreken')
        return
    if not player['gliding']:
        if player['y']<=floor_height(player['x'],player['z'])+.14:
            abandon(sim,player,'Geland voor de laatste poort')
        return
    x,y,z=course.gates[run['gate']]
    heading=course.gate_heading(run['gate'])
    dx,dz=player['x']-x,player['z']-z
    across=dx*math.cos(heading)-dz*math.sin(heading)
    through=dx*math.sin(heading)+dz*math.cos(heading)
    if abs(through)>.82 or across**2+(player['y']+1.20-y)**2>GATE_RADIUS**2:
        return
    run['gate']+=1
    sim.emit('flight_gate',player=player['id'],x=x,y=y,z=z,element='air')
    if run['gate']<len(course.gates):
        return
    elapsed=max(1,elapsed)
    records=player['character'].setdefault('sky_records',{})
    before=records.get(course.key)
    personal_best=before is None or elapsed<before
    if personal_best:
        records[course.key]=elapsed
    if before is None:
        give_item(player['character'],'relic',1)
        sim.xp(player,170)
    player['sky_result']={'course':course.key,'status':'Finish','at':sim.time,
                          'ms':elapsed,'medal':medal(course,elapsed),'best':personal_best,'first':before is None}
    player['sky_run']=None
