"""The Drowned Archive's shared chapter state and Bellkeeper encounter."""
import math

from player.progression import max_hp
from world.rewards import POINT_LIMIT, give_item
from world.terrain import ARCHIVE_ARENA, ARCHIVE_BELLS, ARCHIVE_CACHE, ARCHIVE_ENTRY, archive_distance, height

KEEPER_ID = 'archive_keeper'
KEEPER_HEALTH = 960.
ARCHIVE_MEMORY = 'archive_keeper_memory'
PHASES = ('De eerste klokslag', 'Dwarsstroom', 'Breekgolf')


def distance_to(player, point):
    return math.hypot(player['x']-point[0], player['z']-point[1])


def can_wear_mantle(character):
    return ARCHIVE_MEMORY in character['lore']


def inside_hazard(px, pz, hazard):
    dx, dz = px-hazard['x'], pz-hazard['z']
    if hazard['shape']=='lane':
        angle = hazard['angle']
        cs, sn = math.cos(angle), math.sin(angle)
        return abs(dx*cs-dz*sn)<hazard['width'] and abs(dx*sn+dz*cs)<hazard['length']
    distance = math.hypot(dx,dz)
    return hazard.get('inner',0.) <= distance < hazard['r']


class Archive:
    def __init__(self, saved=None):
        saved = saved if isinstance(saved, dict) else {}
        self.started = saved.get('started') is True
        lit = saved.get('bells', [])
        lit = lit if isinstance(lit, list) else []
        self.bells = [bell['id'] for bell in ARCHIVE_BELLS if self.started and bell['id'] in lit]
        self.completed = len(self.bells)==len(ARCHIVE_BELLS) and saved.get('completed') is True
        self.quiet_time = 0.

    @property
    def battle(self):
        return len(self.bells)==len(ARCHIVE_BELLS) and not self.completed

    def snapshot(self):
        return {'started':self.started,'bells':self.bells.copy(),'completed':self.completed}

    def briefing(self, sim, player):
        if not self.started:
            self.started = True
            sim.emit('archive_title',player=player['id'],title='The Drowned Archive',subtitle='Een nieuw hoofdstuk')
        if self.completed:
            return 'Het Archief heeft zijn herinneringen terug. Laat het water de stemmen naar verre oevers dragen.'
        if self.battle:
            return 'De drie klokken luiden. Luister naar de klokkenwachter in het hart van het Archief.'
        return ('Toen Nahl terugkwam, klonk er een klok onder het westelijke moeras. Daar hebben de oude '
                'archivarissen hun namen verborgen. Open de atlas en volg het geestenpad naar het Archief. '
                'Laat de drie klokken luiden voor de klokkenwachter.')

    def interact(self, sim, player):
        if archive_distance(player['x'],player['z'])>31:
            return False
        if not self.started:
            if distance_to(player,ARCHIVE_ARENA)<6 or any(distance_to(player,(b['x'],b['z']))<4.5 for b in ARCHIVE_BELLS):
                sim.tell(player,'De inscripties zwijgen. Spreek met Reijer zodra het evenwicht is hersteld.')
                return True
            return False
        if self.completed and distance_to(player,ARCHIVE_CACHE)<4.7:
            character = player['character']
            if can_wear_mantle(character):
                sim.tell(player,'Hier leven de oude archivarissen voort in onze herinnering.')
            else:
                character['lore'].append(ARCHIVE_MEMORY)
                give_item(character,'tonic',3)
                character['points']=min(POINT_LIMIT,character['points']+2)
                sim.xp(player,900)
                sim.emit('archive_title',player=player['id'],title='Het Archief herinnert zich weer',
                         subtitle='Archiefmantel vrijgespeeld · Trek hem aan bij Personage')
                sim.emit('pickup',x=player['x'],z=player['z'],element='water')
            return True
        for bell in ARCHIVE_BELLS:
            if distance_to(player,(bell['x'],bell['z']))>=4.5:
                continue
            if bell['id'] in self.bells:
                sim.tell(player,bell['name']+' luidt al.')
                return True
            self.bells.append(bell['id'])
            sim.emit('archive_bell',x=bell['x'],z=bell['z'],element='water',radius=6.)
            sim.tell(player,f'{bell["name"]} luidt · {len(self.bells)}/3.')
            if self.battle:
                self.spawn(sim)
                sim.emit('archive_title',x=ARCHIVE_ARENA[0],z=ARCHIVE_ARENA[1],
                         title='The Bellkeeper',subtitle='De eerste klokslag')
            return True
        if distance_to(player,ARCHIVE_ARENA)<6:
            if self.completed:
                sim.tell(player,'De herstelde documenten liggen op de westelijke lessenaar.')
            else:
                sim.tell(player,'De klokkenwachter bewaakt de documenten.' if self.battle else 'Laat de drie klokken rond de binnenplaats luiden.')
            return True
        return False

    def spawn(self, sim):
        sim.spawn_enemy(KEEPER_ID,*ARCHIVE_ARENA,'boss')
        keeper = sim.enemies[KEEPER_ID]
        keeper.update(hp=KEEPER_HEALTH,max_hp=KEEPER_HEALTH,timer=1.75,attack_index=0,attack_name='',guarded=True)
        self.quiet_time = 0.

    def checkpoint(self, player):
        if self.started and archive_distance(player['x'],player['z'])<31:
            return ARCHIVE_ENTRY
        return 0.,2.

    def respawn(self, sim, player):
        x,z = self.checkpoint(player)
        player.update(x=x,z=z,y=height(x,z),vy=0.,hp=max_hp(player['character']),invuln=3.)
        sim.tell(player,'De klokken hebben je teruggebracht naar het Archief.' if (x,z)==ARCHIVE_ENTRY else 'De lantaarns hebben je teruggebracht. Je voortgang is bewaard.')

    def damage(self, sim, keeper, amount):
        if keeper['state']=='phase_change':
            return 0.
        phase = keeper['phase']
        next_health = keeper['max_hp']*(3-phase)/3
        if keeper['guarded']:
            # Its shell yields after the phase's opening attack, even against high-level arts.
            return max(0.,min(amount*.24,keeper['hp']-next_health-1))
        if phase==3:
            return amount
        if keeper['hp']-amount > next_health:
            return amount
        keeper.update(phase=phase+1,state='phase_change',timer=1.55,hazards=[],attack_name='',
                      guarded=True,attack_index=0)
        sim.emit('archive_title',x=keeper['x'],z=keeper['z'],title=PHASES[phase],
                 subtitle=f'De klokkenwachter · Fase {phase+1}')
        sim.emit('archive_bell',x=keeper['x'],z=keeper['z'],element='water',radius=10.)
        return max(0.,keeper['hp']-next_health)

    def defeat(self, sim, keeper):
        self.completed=True
        keeper.update(hazards=[],attack_name='')
        sim.emit('archive_title',x=keeper['x'],z=keeper['z'],title='De laatste klok zwijgt',
                 subtitle='Lees de herstelde documenten voor je beloning.')

    def update(self, sim, keeper, dt):
        keeper['slow'] = max(0.,keeper['slow']-dt)
        targets=[p for p in sim.players.values() if p['hp']>0 and not p.get('moon_flying') and distance_to(p,ARCHIVE_ARENA)<24]
        if not targets:
            self.quiet_time+=dt
            if self.quiet_time>5. and (keeper['hp']<keeper['max_hp'] or keeper['state']!='idle'):
                self.spawn(sim)
            return
        self.quiet_time=0.
        keeper['timer']-=dt
        keeper['flash']=max(0.,keeper['flash']-dt)
        target=min(targets,key=lambda p:distance_to(p,(keeper['x'],keeper['z'])))
        state=keeper['state']
        if state in ('recover','phase_change'):
            if keeper['timer']<=0:
                keeper.update(state='idle',timer=.26)
            return
        if state=='windup':
            if keeper['timer']<=0:
                for hazard in keeper['hazards']:
                    sim.emit('archive_impact',x=hazard['x'],z=hazard['z'],element='water',radius=hazard.get('r',7.))
                for p in targets:
                    if any(inside_hazard(p['x'],p['z'],hazard) for hazard in keeper['hazards']):
                        sim.damage_player(p,20+keeper['phase']*5,keeper)
                keeper.update(state='recover',timer=(1.35,1.12,.85)[keeper['phase']-1]*sim.challenge.recovery,hazards=[],attack_name='',guarded=False)
            return
        dx,dz=target['x']-keeper['x'],target['z']-keeper['z']
        keeper['yaw']=math.atan2(dx,dz)
        distance=math.hypot(dx,dz)
        if distance>8:
            stride=min(1.,(1.26 if keeper['slow'] else 2.8)*dt/max(.001,distance))
            next_x,next_z=keeper['x']+dx*stride,keeper['z']+dz*stride
            if distance_to({'x':next_x,'z':next_z},ARCHIVE_ARENA)<9:
                keeper.update(x=next_x,z=next_z)
        if keeper['timer']<=0:
            self.wind_up(keeper,target,sim.challenge.warning)

    def wind_up(self, keeper, target, warning=1.):
        phase=keeper['phase']
        index=keeper['attack_index']
        x,z=target['x'],target['z']
        if phase==3 and index%2==0:
            name='Weergalmend getij'
            hazards=[{'shape':'ring','x':keeper['x'],'z':keeper['z'],'r':14.,'inner':6.}]
            duration=1.42
        elif phase>=2 and index%2==(0 if phase==2 else 1):
            name='Dwarsstroom'
            angle=keeper['yaw']+(0.55 if index%4<2 else -.55)
            cs,sn=math.cos(angle),math.sin(angle)
            hazards=[{'shape':'lane','x':x+side*cs*7.,'z':z-side*sn*7.,
                      'width':2.05,'length':15.,'angle':angle} for side in (0,1)]
            duration=1.40 if phase==2 else 1.18
        else:
            name='Klokslag'
            angle=keeper['yaw']
            cs,sn=math.cos(angle),math.sin(angle)
            hazards=[{'shape':'circle','x':x+cs*side*5.6,'z':z-sn*side*5.6,'r':3.65} for side in (0,-1,1)]
            duration=1.27
        duration *= warning
        keeper.update(state='windup',timer=duration,windup=duration,hazards=hazards,
                      attack_name=name,attack_index=index+1)
