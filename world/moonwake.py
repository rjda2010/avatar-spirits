"""One pilot's spirit memory. Distance increases towards -Z in solo and rooms."""
from dataclasses import dataclass
from collections import deque
import math


MOONCALF = 'moonwake_companion'
INTRO_TIME = 6.2
BREACH_TIME = 9.5


@dataclass(frozen=True)
class Spire:
    name: str
    x: float
    y: float
    distance: float
    period: float


SPIRES = (
    Spire('The Salt Lantern', -19., 13., 217., 2.6),
    Spire('The Drowned Choir', 24., 25., 502., 2.3),
    Spire('The Astral Crown', -14., 36., 819., 2.0),
)
# Pearls trace optional flight lines between the towers. Dark squalls cut across them.
PEARLS = ((-3,14,46),(-10,17,91),(-19,13,162),
          (-6,12,275),(7,20,338),(20,26,427),
          (18,32,560),(5,26,633),(-11,33,746))
SQUALLS = ((8,13,114),(-12,15,308),(15,24,388),
           (12,29,604),(-6,31,685),(-14,34,762))

MAX_SCORE = 400*len(SPIRES)+40*len(PEARLS)+150


def valid_best(value):
    return type(value) is int and 0 <= value <= MAX_SCORE


def remember_solo_flight(known, local):
    """A returning room character also carries accomplishments earned in solo."""
    if (isinstance(local.get('lore'),list) and MOONCALF in local['lore']
            and valid_best(local.get('moonwake_best'))):
        if MOONCALF not in known['lore']:
            known['lore'].append(MOONCALF)
        known['moonwake_best']=max(known.get('moonwake_best',0),local['moonwake_best'])


def clamp(value, low, high):
    return min(high, max(low, value))


def squall_center(index, time):
    x, y, distance = SQUALLS[index]
    return x + 6*math.sin(time*.67+index*1.7), y + 2*math.cos(time*.61+index), distance


class Moonwake:
    VIEW_FIELDS=('phase','age','time','distance','x','y','vx','vy','speed','freed','perfect','hits',
                 'charge','surging','cooldown','feedback','feedback_until','hurt_at')
    def __init__(self):
        self.phase = 'intro'
        self.age = self.time = self.distance = 0.
        self.x, self.y = 0., 14.
        self.vx = self.vy = self.speed = 0.
        self.freed = self.perfect = self.hits = 0
        self.pearls = set()
        self.passed_squalls = set()
        self.charge = 1.
        self.surging = False
        self.cooldown = 0.
        self.last_cast = None
        self.released_at = []
        self.feedback = ''
        self.feedback_until = 0.
        self.hurt_at = -10.
        self.events = []
        self.trail = deque(maxlen=18)

    def view(self):
        """JSON-safe presentation state for pilots connected to a room."""
        cast=self.last_cast
        return {**{key:getattr(self,key) for key in self.VIEW_FIELDS},
                'pearls':sorted(self.pearls),'trail':list(self.trail),'released_at':list(self.released_at),
                'last_cast':(cast[0],cast[1],SPIRES.index(cast[2]),cast[3]) if cast else None}

    def read_view(self,state):
        for key in self.VIEW_FIELDS:setattr(self,key,state[key])
        self.pearls=set(state['pearls'])
        self.trail=deque(state['trail'],maxlen=18)
        self.released_at=list(state['released_at'])
        cast=state['last_cast']
        self.last_cast=(cast[0],cast[1],SPIRES[cast[2]],cast[3]) if cast else None

    @property
    def target(self):
        return SPIRES[self.freed] if self.freed < len(SPIRES) else None

    @property
    def in_range(self):
        return self.target is not None and self.target.distance-self.distance <= 85.

    @property
    def aligned(self):
        return self.in_range and math.hypot(self.x-self.target.x, self.y-self.target.y) <= 10.5

    @property
    def beat(self):
        """Zero at the crest of the call; shared by audio, reticle and scoring."""
        return (self.time/self.target.period) % 1. if self.target else 0.

    @property
    def listening(self):
        return min(self.beat, 1.-self.beat) <= .22

    @property
    def score(self):
        return self.freed*300 + self.perfect*100 + len(self.pearls)*40 + max(0, 150-30*self.hits)

    def skip_intro(self):
        if self.phase == 'intro':
            self.phase, self.age = 'flight', 0.

    def note(self, text, seconds=2.):
        self.feedback, self.feedback_until = text, self.time+seconds

    def cast(self):
        if self.phase != 'flight' or self.cooldown > 0:
            return
        target = self.target
        self.cooldown = .48
        self.last_cast = (self.time, (self.x,self.y+2.,-self.distance), target, False)
        if not self.aligned:
            self.events.append('pulse')
            self.note('Vlieg dichter naar het licht' if not self.in_range else 'Vlieg op dezelfde hoogte als de lantaarn')
            return
        if self.freed and not self.listening:
            self.events.append('pulse')
            self.note('Antwoord zodra de cirkel goud wordt')
            return
        perfect = min(self.beat, 1.-self.beat) <= .115
        self.perfect += int(perfect)
        self.last_cast = (self.time, self.last_cast[1], target, True)
        self.released_at.append(self.time)
        self.cooldown=1.05
        self.freed += 1
        self.events.append('release'+str(self.freed))
        self.note('Zuivere echo' if perfect else 'De toren laat los', 2.65)
        self.charge = 1.
        if self.freed == len(SPIRES):
            self.phase, self.age = 'breach', 0.
            self.surging = False

    def step(self, dt, steer=0., climb=0., surge=False):
        if dt <= 0:
            return
        self.time += dt
        self.age += dt
        if self.phase=='complete':return
        if self.phase == 'intro':
            if self.age >= INTRO_TIME:
                self.skip_intro()
            return
        if self.phase == 'breach':
            self.distance += 12.*dt
            if self.age >= BREACH_TIME:
                self.phase, self.age = 'complete', 0.
                self.events.append('complete')
            return
        self.cooldown = max(0., self.cooldown-dt)
        follow = 1.-math.exp(-5.5*dt)
        self.vx += (clamp(steer,-1.,1.)*22.-self.vx)*follow
        self.vy += (clamp(climb,-1.,1.)*15.-self.vy)*follow
        self.x = clamp(self.x+self.vx*dt, -37., 37.)
        self.y = clamp(self.y+self.vy*dt, 5.5, 45.)
        self.surging = bool(surge and self.charge > (.01 if self.surging else .27))
        self.charge = clamp(self.charge+dt*(-.31 if self.surging else .16), 0., 1.)
        # A headwind holds a pilot who misses a tower within calling distance.
        gap = self.target.distance-self.distance-31.
        desired = min(35. if self.surging else 18., max(0.,gap*.7))
        self.speed += (desired-self.speed)*(1.-math.exp(-3.*dt))
        previous = self.distance
        self.distance = min(self.distance+self.speed*dt, self.target.distance-31.)
        if not self.trail or self.time-self.trail[-1][0] >= .055:
            self.trail.append((self.time,self.x,self.y,-self.distance,self.vx))
        for i,(x,y,d) in enumerate(PEARLS):
            if i not in self.pearls and previous-4. <= d <= self.distance+4. and math.hypot(x-self.x,y-self.y)<5.:
                self.pearls.add(i)
                self.charge = min(1., self.charge+.22)
                self.events.append('pearl')
        for i in range(len(SQUALLS)):
            x,y,d = squall_center(i,self.time)
            if i in self.passed_squalls or not previous <= d < self.distance:
                continue
            self.passed_squalls.add(i)
            if math.hypot(self.x-x,(self.y-y)*1.12) >= 8.:
                continue
            if self.surging:
                self.events.append('slipstream')
                self.note('De wind neemt je mee')
            else:
                self.hits += 1
                self.charge = max(0., self.charge-.24)
                self.vx += -12. if self.x < x else 12.
                self.hurt_at = self.time
                self.events.append('squall')
                self.note('Een windvlaag raakt je')
        if self.in_range and int((self.time-dt)/self.target.period) != int(self.time/self.target.period):
            self.events.append('call')

    def claim(self, character):
        if self.phase != 'complete':
            return
        if MOONCALF not in character['lore']:
            character['lore'].append(MOONCALF)
        character['moonwake_best'] = max(character.get('moonwake_best', 0), self.score)
