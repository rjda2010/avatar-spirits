"""Authoritative fixed-step world simulation used by solo and the TCP server."""
import math, random, time, copy
from config import WORLD_LIMIT, ELEMENTS, HAIRCUTS, ROBE_STYLES
from player.progression import award, max_hp, BRANCHES, ELEMENT_BRANCHES, validate_profile
from player.animation import DURATIONS, RELEASE
from world import grove, elements, gardens, pursuit, beacon, crossing, flight, lanterns, tidesong, starfall
from world.moonwake import Moonwake
from world.rewards import ITEM_LIMIT, POINT_LIMIT, give_item
from world.combat import (DIFFICULTIES, DODGE, DODGE_BUFFER_SECONDS, BURN_SECONDS, LIGHT_BUFFER_SECONDS, NOVA_INNER_RADIUS, NOVA_OUTER_RADIUS,
                          combo_stage, impact_radius, imminent_hit, windup_duration)
from world.archive import Archive, KEEPER_ID, can_wear_mantle
from world.terrain import height, floor_height, blocked, STEP_HEIGHT, LANDMARKS, ATLAS_LANDMARKS, ARCHIVE_ENTRY, archive_distance, LORE, collectible_available

def distance(a,b):return math.hypot(a['x']-b['x'],a['z']-b['z'])
def clamp(v,a,b):return max(a,min(b,v))

# Tougher spirits are worth more: a brute takes ~2.4x the hits of a wisp.
SPIRIT_XP={'wisp':40,'wing':45,'stalker':55,'brute':80}
FIRST_BRIEFING_XP=60

class Simulation:
    def __init__(self, saved=None, difficulty='normal'):
        self.difficulty = difficulty
        self.fields = {}
        self.routes = {}
        self.players={};self.inputs={};self.enemies={};self.projectiles=[];self.pending=[];self.events=[];self.seq=0;self.time=0.;self.rng=random.Random(443)
        self.day_time = 0.
        if saved and type(saved.get('day_time')) in (int,float) and math.isfinite(saved['day_time']):
            self.day_time = saved['day_time'] % 540.
        self.quest={'started':False,'seals':[],'finished':False};self.opened=[];self.motes=[]
        self.archive=Archive(saved.get('archive') if saved else None)
        self.moon_runs={}
        self.items=[]
        for i,(x,z) in enumerate([(-18,-6),(22,4),(-36,32),(35,-36),(-66,57),(-82,-75),(111,62),(92,-105),(-137,8)]):
            self.items.append({'id':f'chest{i}','x':x,'z':z,'kind':'chest' if i%3 else 'lore','lore':i%len(LORE)})
        self.items.append({'id':'snow_tablet', 'x':-72., 'z':-78., 'kind':'lore', 'lore':1})
        for i in range(24):
            self.items.append({'id':f'herb{i}','x':self.rng.uniform(-150,150),'z':self.rng.uniform(-150,150),'kind':'herb'})
        for i,(x,z) in enumerate([(-14,-17),(14,-25),(-26,9),(-40,34),(-70,30),(-92,-62),(-64,-96),(84,44),(118,72),(74,-89),(107,-121),(-128,19),(14,-127)]):
            self.spawn_enemy(f'spirit{i}',x,z,['wisp','stalker','wing','brute'][i%4])
        for lid in ['grove','frost','ember','rift']:
            p=next(l for l in LANDMARKS if l['id']==lid)
            # The Grove guardian waits in front of its shrine, facing the path from Haven.
            x,z=(p['x']+9.5,p['z']-1.5) if lid==grove.GUARDIAN_ID else (p['x'],p['z']-7)
            self.spawn_enemy(lid,x,z,'boss' if lid!='rift' else 'final')
        grove.prepare(self.enemies[grove.GUARDIAN_ID])
        if saved:
            self.quest.update(saved.get('quest',{}));self.opened=saved.get('opened',[])
            for eid,e in self.enemies.items():
                if eid in saved.get('dead',[]):e['hp']=0
        if self.archive.battle:
            self.archive.spawn(self)

    @property
    def difficulty(self):
        return self._difficulty

    @difficulty.setter
    def difficulty(self, value):
        self._difficulty = value if isinstance(value,str) and value in DIFFICULTIES else 'normal'
        self.challenge = DIFFICULTIES[self._difficulty]

    def wall_at(self, x, z, radius=.65):
        return any(f['element'] == 'earth' and elements.inside_wall(f, x, z, radius)
                   for f in self.fields.values())

    def spawn_enemy(self,eid,x,z,kind):
        self.routes.pop(eid, None)
        hp={'wisp':55,'stalker':80,'wing':60,'brute':130,'boss':300,'final':680}[kind]
        self.enemies[eid]={'id':eid,'x':x,'z':z,'home_x':x,'home_z':z,'hp':hp,'max_hp':hp,'kind':kind,'yaw':0.,'state':'idle','timer':1.,'phase':1,'attack_x':x,'attack_z':z,'slow':0.,'flash':0.,'respawn':90.,'hazards':[]}

    def add_player(self,pid,profile):
        validate_profile(profile)
        # A character identity is unique inside a room.
        if any(p['character']['uid']==profile.get('uid') for p in self.players.values()):raise ValueError('Dit personage is al in de kamer.')
        p=copy.deepcopy(profile)
        p['name']=str(p['name'])[:18];p['level']=int(clamp(int(p['level']),1,50))
        p['skills']={b:int(clamp(p.get('skills',{}).get(b,0),0,3)) for b in BRANCHES}
        self.players[pid]={'id':pid,'character':p,'x':0.,'z':2.,'y':height(0,2),'vy':0.,'yaw':0.,'hp':float(max_hp(p)),'energy':100.,'cooldowns':{'light':0.,'heavy':0.,'ability':0.,'ultimate':0.,'dodge':0.},'action':'idle','anim':0.,'anim_length':.5,'gait':0.,'action_serial':0,'hit_react':0.,'shield':0.,'invuln':0.,'block':False,'combo':0,'last_attack':-9.,'down':0.,'message':'','message_time':0.,'moving':False,'dash':0.}
        # Reserve a clear arrival spot for each new companion in Haven.
        for x,z in ((0.,2.),(-2.,2.),(2.,2.),(0.,-.5)):
            if all(math.hypot(x-peer['x'],z-peer['z']) >= 1.5
                   for key,peer in self.players.items() if key != pid):
                self.players[pid].update(x=x,z=z,y=height(x,z))
                break
        self.players[pid].update(speed=0., sprinting=False, landing=0., jump_buffer=0.,
                                 stride=0., footfalls=0, resonance=0)
        flight.clear(self.players[pid])
        self.players[pid]['light_queued']=False
        self.players[pid]['dodge_queued']=False
        self.players[pid]['input_seq']=0
        self.players[pid]['counter']=0.
        self.players[pid]['ferry_focus']=crossing.stage(p) not in ('sena','done')
        self.players[pid]['tide_focus']=tidesong.active(p) and not self.players[pid]['ferry_focus']
        if self.quest['finished']:
            self.players[pid]['message_time']=5.
            self.players[pid]['message']='Je vindt The Drowned Archive in de atlas.' if self.archive.started else 'Reijer wacht op je in Lantern Haven.'
        self.inputs[pid]={}
        return self.players[pid]

    def switch_player(self,pid,profile):
        """Change characters in-place without resetting the world or combat resources."""
        validate_profile(profile)
        p=self.players[pid]
        if profile['uid']==p['character']['uid']:raise ValueError('Je speelt al met dit personage.')
        if p['hp']<=0:raise ValueError('Wacht tot je personage hersteld is.')
        if pid in self.moon_runs:raise ValueError('Keer eerst terug uit Moonwake.')
        if p['gliding'] or p['sky_run']:raise ValueError('Land before switching characters.')
        if p.get('ferry_trip'):raise ValueError('Wacht tot de veerboot aanlegt.')
        if any(e['hp']>0 and distance(p,e)<18 for e in self.enemies.values()):
            raise ValueError('Neem eerst afstand van vijandige geesten om van personage te wisselen.')
        if any(ally['id']!=pid and ally['character']['uid']==profile['uid'] for ally in self.players.values()):
            raise ValueError('Dit personage is al in de kamer.')
        for key in ('star_until','beacon_count','beacon_demo','beacon_arrival','beacon_strike'):
            p.pop(key,None)
        self.stop_motion(p)
        self.fields.pop(pid, None)
        p['resonance'] = 0
        p.pop('shared_pin', None)
        previous=copy.deepcopy(p['character']);ratio=p['hp']/max_hp(previous)
        p['character']=copy.deepcopy(profile);p['hp']=max(1.,min(max_hp(profile),ratio*max_hp(profile)))
        p.update(action='idle',anim=0.,shield=0.,block=False,dash=0.,combo=0,moving=False,counter=0.,light_queued=False)
        p.update(ferry_scene=None,ferry_beats=0,ferry_east=False,ferry_lights=None,
                 ferry_focus=crossing.stage(profile) not in ('sena','done'))
        p.update(tide_node=None,tide_focus=tidesong.active(profile) and not p['ferry_focus'])
        p['action_serial']+=1;self.inputs[pid]={}
        self.pending=[art for art in self.pending if art['player']!=pid]
        self.projectiles=[art for art in self.projectiles if art['owner']!=pid]
        self.tell(p,'Je speelt nu als '+profile['name'])
        return previous

    def emit(self,kind,**data):
        self.seq+=1;self.events.append({'id':self.seq,'kind':kind,'time':self.time,**data})
        self.events=self.events[-140:]

    def tell(self,p,text):p['message']=text;p['message_time']=5.

    @staticmethod
    def is_down(p):
        return p['hp']<=0

    def heal(self,p,amount):
        """Restore health to an active character and return how much was restored.

        Healing never revives: a downed character (hp 0) only returns through
        respawn(), after the down timer, at a checkpoint. Solo and the room
        server share this rule because both run this simulation.
        """
        if self.is_down(p) or amount<=0:return 0.
        before=p['hp']
        p['hp']=min(float(max_hp(p['character'])),p['hp']+amount)
        return p['hp']-before

    def respawn(self,p):
        """Bring a downed character back at its checkpoint with full health."""
        self.archive.respawn(self,p)
        p['down']=0.

    def command(self,pid,cmd):
        p=self.players.get(pid)
        if not p or not isinstance(cmd,dict):return
        kind=cmd.get('type')
        if kind in ('interact','travel','flight_travel','jump') or cmd.get('cancel_queued') is True:
            p['light_queued']=False
        if cmd.get('cancel_queued') is True:
            self.stop_motion(p)
        if pid in self.moon_runs:
            run=self.moon_runs[pid]
            if kind=='moon_controls':
                self.inputs[pid]={'steer':clamp(cmd['steer'],-1,1),'climb':clamp(cmd['climb'],-1,1),
                                  'surge':cmd.get('surge') is True,'paused':cmd.get('paused') is True} if all(
                    type(cmd.get(k)) is int for k in ('steer','climb')) else {}
            elif kind=='moon_call' and not self.inputs[pid].get('paused'):run.cast()
            elif kind=='moon_skip':run.skip_intro()
            elif kind=='moon_retry' and run.phase=='complete':self.start_moon_flight(p)
            elif kind=='moon_leave':
                del self.moon_runs[pid];self.inputs[pid]={};p['moon_flying']=False
                self.emit('tide_landed',player=pid,completed=run.phase=='complete')
            return
        if kind=='input':
            try:
                vals=[float(cmd.get(k,0)) for k in ['mx','mz','yaw']]
                if not all(math.isfinite(v) for v in vals):return
                self.inputs[pid]={'mx':clamp(vals[0],-1,1),'mz':clamp(vals[1],-1,1),'yaw':vals[2]%(2*math.pi),'block':bool(cmd.get('block')), 'sprint':cmd.get('sprint') is True}
            except (ValueError,TypeError,OverflowError):return
            seq=cmd.get('seq')
            if type(seq) is int and 0<=seq<2**31:p['input_seq']=seq
        elif p.get('ferry_trip'):return
        elif kind == 'share_pin':
            point = cmd.get('point')
            if point is None:
                p.pop('shared_pin', None)
            elif (isinstance(point, list) and len(point) == 2
                  and all(type(v) is int and abs(v) <= WORLD_LIMIT for v in point)):
                p['shared_pin'] = list(point)
        elif kind=='tide_visit':tidesong.visit(self,p,True)
        elif kind=='tide_reply':tidesong.respond(self,p,cmd.get('node'),cmd.get('answer'))
        elif kind=='tide_leave':p['tide_node']=None
        elif kind=='tide_track':
            p['tide_focus']=cmd.get('active') is True
            if p['tide_focus']:p['ferry_focus']=False
        elif kind in ('light','heavy','ability','ultimate','dodge','jump'):self.attack(p,kind)
        elif kind=='interact':self.interact(p)
        elif kind=='ferry_visit':crossing.visit(self,p,True)
        elif kind=='ferry_track':
            p['ferry_focus']=cmd.get('active') is True
            if p['ferry_focus']:p['tide_focus']=False
        elif kind=='ferry_leave':p.update(ferry_scene=None,ferry_beats=0)
        elif kind=='ferry_reply':crossing.respond(self,p,cmd.get('scene'),cmd.get('answer'))
        elif kind=='haircut' and cmd.get('style') in tuple(HAIRCUTS):p['character']['haircut']=cmd['style']
        elif kind == 'dye':
            style = cmd.get('style')
            if type(style) is int and style in range(len(ROBE_STYLES)):
                p['character']['trim'] = style
        elif kind == 'brew':
            inventory = p['character']['inventory']
            if p['hp'] > 0 and inventory['essence'] >= 3 and inventory['tonic'] < ITEM_LIMIT:
                inventory['essence'] -= 3
                inventory['tonic'] += 1
                self.emit('pickup',x=p['x'],z=p['z'],element='water')
        elif kind=='tonic':
            character=p['character']
            missing=max_hp(character)-p['hp']
            if character['inventory']['tonic']>0 and not self.is_down(p) and missing>0:
                character['inventory']['tonic']-=1
                restored=self.heal(p,65)
                self.emit('heal',x=p['x'],z=p['z'],element='water',value=int(restored),player=pid)
        elif kind=='skill':
            b=cmd.get('branch');c=p['character']
            if p['hp'] > 0 and b in BRANCHES and c['points'] > 0 and c['skills'][b] < 3:
                previous_max = max_hp(c)
                c['points'] -= 1
                c['skills'][b] += 1
                # Only a larger health pool changes HP. Preserve existing wounds.
                p['hp'] += max_hp(c) - previous_max
                name = ELEMENT_BRANCHES[c['element']][b][c['skills'][b]-1]
                self.tell(p, f'Je hebt {name} geleerd.')
        elif kind in ('travel','flight_travel'):
            self.travel(p,cmd.get('id'),kind=='flight_travel')
        elif kind == 'toggle_lio' and starfall.stage(p['character']) >= starfall.DONE:
            p['character']['lio_resting'] = not p['character'].get('lio_resting', False)
        elif kind=='archive_mantle' and can_wear_mantle(p['character']):
            p['character']['archive_mantle'] = p['character'].get('archive_mantle') is not True

    def xp(self,p,value):
        c = p['character']
        if award(c,value):
            c['points'] = min(POINT_LIMIT, c['points'])
            # A teammate can earn XP for a fallen player during the countdown.
            if p['hp'] > 0:
                p['hp'] = max_hp(c)
                self.tell(p,'Level omhoog! Open Vaardigheden om je punt te besteden.')
            self.emit('level',x=p['x'],z=p['z'],element=c['element'],value=c['level'])

    def start_moon_flight(self,p):
        pid=p['id']
        p['light_queued']=False
        self.moon_runs[pid]=Moonwake()
        self.inputs[pid]={}
        p.update(moon_flying=True,tide_focus=True,ferry_focus=False,tide_node=None,moving=False,block=False,
                 dash=0.,vy=0.,anim=0.,counter=0.,message_time=0.)
        p['action_serial']+=1
        self.emit('tide_launch',player=pid)

    def step_moon(self,pid,dt):
        run=self.moon_runs[pid]
        controls=self.inputs[pid]
        if not controls.get('paused'):
            run.step(dt,controls.get('steer',0),controls.get('climb',0),controls.get('surge',False))
        for note in run.events:
            if note=='complete':run.claim(self.players[pid]['character'])
            self.emit('tide_note',player=pid,note=note)
        run.events.clear()

    def travel(self,p,place,launch_pad=False):
        if p['hp']<=0:return
        if p['gliding'] or p['sky_run']:
            self.tell(p,'Land eerst om een geestenpad te gebruiken.')
            return
        if any(e['hp']>0 and distance(p,e)<18 for e in self.enemies.values()):
            self.tell(p,'Je kunt niet reizen met vijandige geesten in de buurt.')
            return
        if launch_pad:
            if place=='orin':
                if not self.quest['finished'] and 'sky' not in p['character']['discovered']:return
                mentor=next(npc for npc in crossing.cast(p['character']) if npc['id']=='orin')
                x,z=mentor['x'],mentor['z']+3.8
                heading=math.pi
                message='Vraag Ruben naar de Silkwing.'
            else:
                course=next((c for c in flight.COURSES.values() if c.key==place),None)
                if not course or not flight.has_glider(p['character']):return
                x,z=course.launch
                heading=course.heading
                message='Gebruik de interactietoets op het startplatform.'
            self.stop_motion(p)
            p.update(x=x,z=z,y=height(x,z),vy=0.,dash=0.,yaw=heading)
            self.emit('flight_launch',player=p['id'],yaw=heading)
            self.tell(p,message)
            return
        lm=next((l for l in ATLAS_LANDMARKS if l['id']==place),None)
        unlocked=self.archive.started if place=='archive' else place in p['character']['discovered']
        if not lm or not unlocked:return
        x,z=ARCHIVE_ENTRY if place=='archive' else (lm['x'],lm['z']+13)
        self.stop_motion(p)
        p.update(x=x,z=z,y=height(x,z),vy=0.,dash=0.)
        if place=='archive':
            p.update(yaw=-math.pi/2,message_time=0.)
            self.emit('archive_arrival',player=p['id'],yaw=p['yaw'])
        else:
            self.tell(p,'Het geestenpad brengt je naar je bestemming.')

    def attack(self,p,kind):
        if p['hp']<=0:return
        if kind=='jump':
            ground=floor_height(p['x'],p['z'])
            if p['gliding'] or (flight.has_glider(p['character']) and p['y'] > ground + .32 and self.unlocked(p,'sky')):
                flight.toggle(self,p)
            elif p['vy'] <= 0 and p['y'] <= ground + .01:
                p.update(vy=6.8, jump_buffer=0., landing=0.)
            elif p['vy'] < 0:
                p['jump_buffer'] = .15
            return
        if p['gliding']:return
        c=p['character'];el=c['element'];cd=p['cooldowns']
        if kind not in cd:return
        if cd[kind]>0:
            if kind=='light' and p['action']=='light' and cd[kind]<=LIGHT_BUFFER_SECONDS:
                p['light_queued']=True
            elif kind=='dodge' and cd[kind]<=DODGE_BUFFER_SECONDS:
                # A dodge pressed just before it is ready still happens, on the first ready tick.
                p['dodge_queued']=True
            return
        costs={'light':0,'heavy':22,'ability':25,'ultimate':45,'dodge':15}
        counter=kind=='heavy' and p['counter']>0.
        cost=0 if counter else costs[kind]
        if p['energy']<cost:self.tell(p,'Wacht tot je genoeg energie hebt.');return
        if kind=='ultimate' and c['skills']['offense']<2:
            self.tell(p,'Leer eerst de tweede vaardigheid van de tak Aanval.');return
        p['light_queued']=False
        if kind=='dodge':p['dodge_queued']=False
        p['energy']-=cost
        cd[kind]={'light':.34 if el=='fire' else .48,'heavy':2.4,'ability':7.,'ultimate':13.,'dodge':DODGE[el]['cooldown']}[kind]*(1-c['skills']['mobility']*.08)
        p['action']=kind;p['anim']=DURATIONS[kind];p['anim_length']=DURATIONS[kind];p['action_serial']+=1
        if kind!='dodge':p['yaw']=self.inputs.get(p['id'],{}).get('yaw',p['yaw'])
        dx,dz=math.sin(p['yaw']),math.cos(p['yaw'])
        dmg=(13+c['level']*2)*(1+c['skills']['offense']*.18)
        if kind=='dodge':
            inp=self.inputs.get(p['id'],{})
            mx,mz=inp.get('mx',0.),inp.get('mz',0.)
            if math.hypot(mx,mz)>.12:p['yaw']=math.atan2(mx,mz)
            if (p['invuln']<=0 and p['y']<=height(p['x'],p['z'])+4.2
                    and any(imminent_hit(e,p) for e in self.enemies.values())):
                p['counter']=2.7
                cd['heavy']=0.
                self.emit('perfect_dodge',player=p['id'],x=p['x'],z=p['z'],element=el)
            p['dash']=DODGE[el]['dash'];p['invuln']=.4
            if el=='earth':p['shield']=max(p['shield'],.5)
            self.emit('dash',x=p['x'],z=p['z'],element=el,yaw=p['yaw']);return
        if counter:
            dmg*=1.65
            p['counter']=0.
        if kind=='light':
            p['combo']=combo_stage(p,self.time)%3+1;p['last_attack']=self.time
        delay=RELEASE[el].get(kind,0.)
        if delay:
            self.pending.append({'at':self.time+delay,'player':p['id'],'kind':kind,'damage':dmg,'element':el,'yaw':p['yaw'],'serial':p['action_serial'],'counter':counter})
        else:self.release_art(p,kind,dmg,el,p['yaw'],counter)

    def release_art(self,p,kind,dmg,el,yaw,counter=False):
        c=p['character'];dx,dz=math.sin(yaw),math.cos(yaw)
        if kind == 'heavy' and p['resonance'] == 3:
            p['resonance'] = 0
            dmg *= 1.4
            self.emit('resonance', player=p['id'], x=p['x'], z=p['z'], element=el)
        if counter:self.emit('counterstrike',player=p['id'],x=p['x'],z=p['z'],element=el)
        if kind=='light':
            finisher=p['combo']==3
            dmg*=1.5 if finisher else 1
            self.projectiles.append({'id':self.seq+1,'owner':p['id'],'x':p['x']+dx,'z':p['z']+dz,'y':p['y']+2.1,'dx':dx,'dz':dz,'life':1.2,'speed':24 if el!='earth' else 17,'damage':dmg*(1.3 if el=='earth' else 1),'element':el,'pierce':False,'finisher':finisher,'hit':[]})
            self.emit('cast',x=p['x']+dx,z=p['z']+dz,element=el,yaw=yaw,combo=p['combo'])
        elif kind=='heavy':
            if el=='water':
                self.projectiles.append({'id':self.seq+1,'owner':p['id'],'x':p['x']+dx,'z':p['z']+dz,'y':p['y']+2.1,'dx':dx,'dz':dz,'life':1.8,'speed':30,'damage':dmg*2.7,'element':el,'pierce':True,'hit':[],'stagger':'counter' if counter else False})
                self.emit('nova',x=p['x'],z=p['z'],element=el,radius=3.,art='lance',yaw=yaw)
            else:
                radius=9 if el=='air' else 7.5
                self.area(p,p['x']+dx*2,p['z']+dz*2,radius,dmg*2.3,el,cone=el=='fire',art='heavy',
                          stagger='counter' if counter else ('earth' if el=='earth' else False))
                if el == 'earth':
                    elements.shatter(self, p)
                else:
                    elements.add_field(self, p, yaw, 4.5, dmg)
        elif kind=='ability':
            if el in ('fire','air'):
                if el == 'air':
                    elements.wind_step(self, p)
                p['dash']=.45 if el=='air' else .34;p['invuln']=.6
                self.area(p,p['x']+dx*4,p['z']+dz*4,5,dmg*1.5,el,art='ability')
            else:
                elements.add_field(self, p, yaw, 3.2 if el == 'earth' else 0., dmg)
                p['shield']=6 if el=='earth' else 4
                if el=='water':self.heal(p,22)
                self.emit('nova',x=p['x'],z=p['z'],element=el,radius=4.,art='ability',player=p['id'])
        elif kind=='ultimate':
            self.area(p,p['x']+dx*5,p['z']+dz*5,13,dmg*5.5,el,art='ultimate',stagger='earth' if el=='earth' else False)
            if el=='water':
                # Healing rain mends active allies; downed allies still respawn normally.
                for ally in self.players.values():
                    if ally.get('moon_flying') or distance(p,ally)>=18:
                        continue
                    restored=self.heal(ally,50)
                    if restored>0 and ally is not p:
                        self.emit('heal',x=ally['x'],z=ally['z'],element='water',value=int(restored),player=ally['id'])

    def area(self,p,x,z,radius,damage,element,cone=False,art=None,stagger=False):
        self.emit('nova',x=x,z=z,element=element,radius=radius,art=art or ('ultimate' if radius>=13 else 'heavy'),yaw=p['yaw'],
                  cx=p['x'],cz=p['z'])
        struck=0
        for e in self.enemies.values():
            if e['hp']<=0 or math.hypot(e['x']-x,e['z']-z)>radius:continue
            if e['id']=='rift' and len(self.quest['seals'])<3:continue
            if cone and (e['x']-p['x'])*math.sin(p['yaw'])+(e['z']-p['z'])*math.cos(p['yaw']) < -1:continue
            struck+=1
            self.hurt_enemy(e,damage,p,element,stagger=stagger,burn=element=='fire' and art=='heavy')
            if element=='air' and art!='heavy' and e['kind'] not in ('boss','final'):
                d=max(1,distance(p,e))
                dx,dz=(e['x']-p['x'])/d,(e['z']-p['z'])/d
                for _ in range(3):
                    nx,nz=e['x']+dx,e['z']+dz
                    if blocked(nx,nz):break
                    e['x'],e['z']=nx,nz
                e['y']=height(e['x'],e['z'])
        if not struck and self.in_combat(x,z):
            self.emit('whiff',x=x,z=z,element=element,player=p['id'],radius=radius)

    def in_combat(self,x,z,reach=30.):
        return any(e['hp']>0 and math.hypot(e['x']-x,e['z']-z)<reach for e in self.enemies.values()
                   if e['id']!='rift' or len(self.quest['seals'])>=3)

    def hurt_enemy(self,e,damage,p,element,finisher=False,stagger=False,burn=False):
        if e['hp']<=0:return
        if e['id']==KEEPER_ID:
            damage=self.archive.damage(self,e,damage)
            if damage<=0:return
        elif e['id']==grove.GUARDIAN_ID:
            damage=grove.damage_taken(self,e,damage)
            if damage<=0:return
        damage=min(e['hp'],damage) if e['id']==KEEPER_ID else damage
        e['hp']=max(0,e['hp']-damage);e['flash']=.16
        if e['hp']==0:
            e['respawn']=90.
            self.routes.pop(e['id'], None)
        if element=='water':e['slow']=max(2.,e['slow'])
        if finisher:
            p['resonance'] = min(3, p['resonance'] + 1)
            p['energy'] = min(100., p['energy'] + 8)
        self.emit('hit',x=e['x'],z=e['z'],element=element,value=int(damage),finisher=finisher,enemy=e['id'],player=p['id'])
        if e['hp']>0:
            if burn or (finisher and element=='fire'):
                e.update(burn=BURN_SECONDS,burn_dps=max(2.,damage*.10),burn_owner=p['id'],burn_clock=0.)
            if stagger:self.stagger(e,stagger)
        if e['hp']==0:
            self.emit('defeat',x=e['x'],z=e['z'],element=element)
            if e['id']==KEEPER_ID:
                self.archive.defeat(self,e)
                return
            boss=e['kind'] in ('boss','final')
            for ally in self.players.values():
                if distance(ally,e)<70:
                    self.xp(ally,240 if boss else SPIRIT_XP.get(e['kind'],45))
                    give_item(ally['character'],'essence',4 if boss else 1)
            if boss and e['id']!='rift':
                self.tell(p,'De wachter is vrij. Ga naar het heiligdom en gebruik de interactietoets.')
            if e['id']=='rift':
                self.free_nahl(p)
            if not boss:self.motes.append({'x':e['x'],'z':e['z'],'ttl':120.})
            if e['id']==grove.GUARDIAN_ID:
                self.emit('banner',x=e['x'],z=e['z'],title='De hoeder is vrij',
                          subtitle='Loop naar het heiligdom en druk op E')

    def stagger(self,e,source='earth'):
        """Interrupt a windup: earth arts and counterstrikes knock spirits off balance.

        Guardians only yield to a counterstrike after a perfect dodge.
        """
        if e['id']==grove.GUARDIAN_ID:return source=='counter' and grove.stagger(self,e)
        if e['id']==KEEPER_ID or e['kind'] in ('boss','final') or e['state']!='windup':return False
        e.update(state='recover',timer=1.1,hazards=[])
        self.emit('stagger',x=e['x'],z=e['z'],enemy=e['id'],element='shadow')
        return True

    def free_nahl(self,p,through_song=False):
        if self.quest['finished']:return
        keeper=self.enemies['rift']
        if through_song:
            if not tidesong.stone_ready(p['character'],self.quest) or not tidesong.near(p,tidesong.STONE):return
            keeper.update(hp=0.,state='idle',hazards=[])
            self.quest['ending']='tidesong'
            for ally in self.players.values():
                if distance(ally,keeper)<70:
                    self.xp(ally,240)
                    give_item(ally['character'],'essence',4)
        self.quest['finished']=True
        self.emit('ending',x=keeper['x'],z=keeper['z'],tidesong=through_song)
        for ally in self.players.values():
            self.xp(ally,600);self.tell(ally,'Nahl kent zijn naam weer. Het evenwicht is hersteld. Je reis gaat verder.')

    def damage_player(self,p,damage,source):
        if p['hp']<=0 or p.get('moon_flying') or p.get('echo_active') or p['invuln']>0 or p['y']>height(p['x'],p['z'])+4.2:return
        if source.get('kind') in ('wisp','brute','stalker','wing'):
            for field in self.fields.values():
                if field['element']=='earth' and elements.wall_intercepts(field,source,p):
                    self.emit('wall_block', x=field['x'], z=field['z'], element='earth', player=p['id'])
                    return
        damage *= self.challenge.damage
        raw=damage
        if p['block']:
            damage*=.22;p['energy']=max(0,p['energy']-12)
        if p['shield']>0:damage*=.28
        damage*=1-p['character']['skills']['defense']*.07
        if p['block'] or p['shield']>0:
            # Guard feedback in the defender's own element: stone, water, flame or wind.
            self.emit('block',x=p['x'],z=p['z'],element=p['character']['element'],player=p['id'],
                      value=int(raw-damage),ward=p['shield']>0 and not p['block'])
        p['hp']=max(0,p['hp']-damage);p['invuln']=.35;p['hit_react']=.25
        self.emit('hurt',x=p['x'],z=p['z'],element='shadow',value=int(damage),player=p['id'])
        if p['hp']==0:
            flight.clear(p)
            self.stop_motion(p)
            p['resonance'] = 0
            p.update(ferry_trip=None,ferry_scene=None,ferry_beats=0)
            p['counter']=0.
            p['down']=5.;self.tell(p,'De lantaarns roepen je naar huis…')

    def unlocked(self,p,key):
        return True

    def permit(self,p,key):
        return self.unlocked(p,key)

    def visit_chapters(self,p):
        if gardens.visit(self,p):return True
        if tidesong.visit(self,p):return True
        if crossing.visit(self,p):return True
        if starfall.visit(self,p):return True
        if beacon.visit(self,p):return True
        if lanterns.visit(self,p):return True
        return False

    def briefing(self,p):
        return (self.archive.briefing(self,p) if self.quest['finished'] else 'Vroeger wachtte Nahl tot de laatste mens was uitgepraat. Toen het verdriet hem te veel werd, sloot hij het op in een kruik. Hoor je dat bonzen bij het bos? Daar zit de eerste scherf. Volg de echo’s naar het bos, Mirrorwater en Cinder Gate.')

    def interact(self,p):
        if p['hp']<=0:return
        if p['sky_run']:
            flight.abandon(self,p,'Run ended')
            return
        if p['gliding']:return
        if self.visit_chapters(p):return
        course=flight.at_launch(p)
        if course:
            if not self.permit(p,'sky:'+course.key):return
            if flight.has_glider(p['character']):
                flight.launch(self,p,course)
            else:
                self.tell(p,'Ruben heeft een zweefvleugel voor je in de windtempel.')
            return
        c=p['character']
        for npc in sorted(crossing.cast(c), key=lambda npc: distance(p,npc)):
            if distance(p,npc)<4.5:
                if npc['id']!='sena' and not self.permit(p,'taro' if npc['id']=='taro' else 'sky'):return
                if npc['id']=='sena':
                    self.quest['started']=True
                    milestones=c.setdefault('milestones',[])
                    if 'reijer' not in milestones:
                        # The first briefing is a real step forward, not a silent conversation.
                        milestones.append('reijer');self.xp(p,FIRST_BRIEFING_XP)
                    text=self.briefing(p)
                    self.emit('dialogue',player=p['id'],speaker='sena',name=npc['name'],text=text)
                elif npc['id']=='taro':
                    if c['side_done']:text='Hoor je dat fluitje onder de steiger? Gisteren kreeg ik er zowaar antwoord op. Dat heb jij gedaan.'
                    elif c['inventory']['essence']>=5 and c['side_active']:
                        c['inventory']['essence']-=5
                        give_item(c,'tonic',3)
                        c['side_done']=True
                        self.xp(p,180)
                        text='Hoor je dat? Het deuntje van Mira, mijn zus. Het staat nog in het veerboek bij haar laatste overtocht. Vraag Reijer waarom hij die bladzijde overslaat. Hier, drie flesjes voor onderweg.'
                    else:c['side_active']=True;text='Er zaten vijf geesten onder mijn steiger. Elke ochtend floten ze als ik begon te zagen. Breng me vijf druppels essentie, dan geef ik ze hun stemmen terug. Ik heb drie genezende drankjes voor je.'
                    self.emit('dialogue',player=p['id'],speaker='taro',name=npc['name'],text=text)
                else:
                    if 'sky_lore' not in c['lore']:c['lore'].append('sky_lore');self.xp(p,100)
                    if c['inventory']['relic']>=3 and c['points'] < POINT_LIMIT:
                        c['inventory']['relic']-=3;c['points']+=1
                        self.tell(p,'Je ruilt bij Ruben drie relieken voor één vaardigheidspunt.')
                    learned=flight.learn(self,p)
                    text=('Neem deze Silkwing. Spring en druk in de lucht nog eens op de springtoets om je vleugel te openen. De startplatforms staan bij Sky Trails in de atlas. Houd de blokkeertoets ingedrukt om te duiken.'
                          if learned else 'Hoor je de veerbel? Boven Haven draagt de wind haar tot aan de tempel. Verder naar het westen hoor ik soms een andere klok, diep onder het water.')
                    self.emit('dialogue',player=p['id'],speaker='orin',name=npc['name'],text=text)
                return
        if self.unlocked(p,'archive') and self.archive.interact(self,p):
            return
        for item in self.items:
            if not collectible_available(item,self.opened,c) or distance(p,item)>3.5:continue
            if item['kind'] != 'lore':
                self.opened.append(item['id'])
            if item['kind']=='chest':
                give_item(c,'tonic',1)
                give_item(c,'relic',1)
                self.xp(p,65)
                self.tell(p,'Schat gevonden! De kist bevat een reliek en een levensdrank.')
            elif item['kind']=='herb':
                give_item(c,'tonic',1)
                self.tell(p,'Maanblad geplukt! Je vindt een levensdrank.')
            else:
                index=item['lore'];key=f'lore{index}'
                if key not in c['lore']:c['lore'].append(key);self.xp(p,70)
                title,text=LORE[index];self.emit('dialogue',player=p['id'],name=title,text=text)
            self.emit('pickup',x=item['x'],z=item['z'],element=c['element']);return
        for lm in LANDMARKS:
            if distance(p,lm)>11:continue
            lid=lm['id']
            if not self.permit(p,lid):return
            if lid in ('grove','frost','ember'):
                if self.enemies[lid]['hp']>0:self.tell(p,'Bevrijd de wachter om dit heiligdom te herstellen.')
                elif lid not in self.quest['seals']:
                    self.quest['seals'].append(lid);self.quest['started']=True
                    for ally in self.players.values():self.xp(ally,160)
                    self.emit('nova',x=lm['x'],z=lm['z'],element=lm['nation'],radius=12)
                    self.tell(p,{'grove':'In het hout hoor je Nahl fluisteren. “Vertel maar. Ik heb tijd.”',
                                 'frost':'Onder het ijs klinkt een tweede stem. “Wie luistert er eigenlijk naar jou, Nahl?”',
                                 'ember':'In de as staat een kruik met twee handvatten. Nahl had hem al die jaren alleen gedragen.'}[lid])
                    if lid=='frost' and tidesong.stage(c)=='meet':
                        self.emit('tide_hint',player=p['id'])
                else:self.tell(p,'In dit heiligdom heerst weer rust.')
            elif lid=='rift':self.tell(p,'Herstel eerst de drie echo’s.' if len(self.quest['seals'])<3 else 'Nahl wacht op je. Bevrijd hem van het duister.')
            elif lid=='cave':
                if 'cave_secret' not in c['lore']:
                    c['lore'].append('cave_secret')
                    give_item(c,'relic',3)
                    self.xp(p,160)
                self.emit('dialogue',player=p['id'],name='De namen die zijn gebleven',text='Onder honderd namen staat “Nahl, hoeder van de luisterplaatsen”. Ernaast is een naam weggesleten. In de groeven fluit de wind. Op de wand herken je het teken van Rubens windpost.')
            else:self.tell(p,'Vanaf dit reispunt kun je via de atlas naar ontdekte plekken reizen.')
            return
        self.tell(p,'Ga dichter bij een persoon, schat of heiligdom staan.')

    def step(self,dt):
        previous_time = self.time
        dt=min(dt,.06);self.time+=dt
        self.day_time = (self.day_time + dt) % 540.
        for p in self.players.values():
            if p.get('echo_active'):continue
            beacon.step_demo(self, p, previous_time)
            if p['id'] in self.moon_runs:
                self.step_moon(p['id'],dt)
                continue
            for k in p['cooldowns']:p['cooldowns'][k]=max(0,p['cooldowns'][k]-dt)
            for k in ('anim','shield','invuln','message_time','dash','hit_react','counter'):p[k]=max(0,p[k]-dt)
            if p['hp']<=0:
                p['light_queued']=False
                p.pop('star_until', None)
                p['down']=max(0.,p['down']-dt)
                if p['down']<=0:self.respawn(p)
                continue
            if p['light_queued'] and p['cooldowns']['light']==0:
                p['light_queued']=False
                if not p['gliding'] and not p.get('ferry_trip'):
                    self.attack(p,'light')
            if p.get('dodge_queued') and p['cooldowns']['dodge']==0:
                p['dodge_queued']=False
                if not p['gliding'] and not p.get('ferry_trip'):
                    self.attack(p,'dodge')
            inp=self.inputs.get(p['id'],{})
            if not crossing.ride(p,dt) and not flight.glide_motion(self,p,inp,dt):
                self.walk(p,inp,dt)
            else:
                self.stop_motion(p)
            p['energy']=min(100,p['energy']+dt*(8 if p['block'] else 19))
            starfall.tick(self, p)
            flight.check_course(self,p)
            for lm in ATLAS_LANDMARKS:
                if lm['id']=='archive' and not self.archive.started:continue
                in_range=archive_distance(p['x'],p['z'])<31 if lm['id']=='archive' else distance(p,lm)<18
                if in_range and lm['id'] not in p['character']['discovered'] and self.unlocked(p,lm['id']):
                    p['character']['discovered'].append(lm['id']);self.xp(p,80)
                    if lm['id']=='archive':
                        self.emit('archive_title',player=p['id'],title='The Drowned Archive',subtitle='De westelijke moerassen')
                    else:
                        self.emit('discover',player=p['id'],name=lm['name'],x=lm['x'],z=lm['z'])
                        self.tell(p,'Ontdekt · '+lm['name']+' · Reispunt vrijgespeeld')
        waiting=[]
        for art in self.pending:
            if art['at']>self.time:waiting.append(art);continue
            caster=self.players.get(art['player'])
            if caster and caster['hp']>0 and caster['action_serial']==art['serial']:
                self.release_art(caster,art['kind'],art['damage'],art['element'],art['yaw'],art['counter'])
        self.pending=waiting
        elements.step(self, dt)
        self.update_projectiles(dt)
        for e in self.enemies.values():
            if e['hp']<=0:
                if e['kind'] not in ('boss','final'):
                    e['respawn']-=dt
                    if e['respawn']<=0 and all(distance(p,e)>45 for p in self.players.values()):
                        e.update(hp=e['max_hp'],x=e['home_x'],z=e['home_z'],state='idle',
                                 timer=1.,frozen=0.,slow=0.,flash=0.,hazards=[])
                        self.routes.pop(e['id'],None)
                continue
            if e.get('frozen', 0.) > 0.:
                e['frozen'] = max(0., e['frozen']-dt)
                e['flash'] = max(0., e['flash']-dt)
                continue
            if e['id']==KEEPER_ID:
                self.archive.update(self,e,dt)
                continue
            if e.get('burn',0)>0:
                self.tick_burn(e,dt)
                if e['hp']<=0:continue
            if e['id']==grove.GUARDIAN_ID:
                grove.update(self,e,dt)
                continue
            if e['id']=='rift' and len(self.quest['seals'])<3:continue
            e['flash']=max(0,e['flash']-dt);e['slow']=max(0,e['slow']-dt);e['timer']-=dt
            targets=[p for p in self.players.values() if p['hp']>0 and not p.get('moon_flying') and not p.get('echo_active')]
            if not targets:continue
            target=min(targets,key=lambda p:distance(p,e));d=distance(e,target)
            boss=e['kind'] in ('boss','final');reach=7 if boss else (13 if e['kind']=='wisp' else 2.5)
            # Keep the advertised attack pattern fixed until it resolves.
            if e['state'] != 'windup':
                e['phase']=2 if e['hp']<e['max_hp']*.5 else 1
            if e['state']=='windup':
                if e['timer']<=0:
                    radius=impact_radius(e)
                    self.emit('enemy_attack',x=e['attack_x'],z=e['attack_z'],element='shadow',radius=radius)
                    for p in targets:
                        if math.hypot(p['x']-e['attack_x'],p['z']-e['attack_z'])<radius:self.damage_player(p,26 if boss else 13,e)
                    for hazard in e.get('hazards',[]):
                        self.emit('enemy_attack',x=hazard['x'],z=hazard['z'],element='shadow',radius=hazard['r'])
                        for p in targets:
                            if distance(p,hazard)<hazard['r']:self.damage_player(p,23,e)
                    if boss and e['phase']==2:
                        for p in targets:
                            if NOVA_INNER_RADIUS < distance(p,e) < NOVA_OUTER_RADIUS:self.damage_player(p,18,e)
                        self.emit('nova',x=e['x'],z=e['z'],element='shadow',radius=NOVA_OUTER_RADIUS)
                    e['state']='recover';e['timer']=(1.3 if boss else 1.)*self.challenge.recovery
            elif e['state']=='recover':
                if e['kind'] == 'wisp':
                    pursuit.retreat(self, e, target, dt)
                if e['timer']<=0:e['state']='idle'
            elif d < (34 if boss else 23):
                e['yaw']=math.atan2(target['x']-e['x'],target['z']-e['z'])
                if d<reach and e['timer']<=0:
                    e['state'] = 'windup'
                    self.routes.pop(e['id'],None)
                    e['timer'] = e['windup'] = windup_duration(e, self.challenge.warning)
                    e['attack_x']=target['x'];e['attack_z']=target['z'];e['hazards']=[]
                    self.emit('windup',x=e['x'],z=e['z'],enemy=e['id'],duration=e['timer'],boss=boss)
                    if boss and e['phase']==2:
                        for j in range(3 if e['id']!='rift' else 5):
                            a=j*math.tau/(3 if e['id']!='rift' else 5)+self.time
                            radius=7 if e['id']=='frost' else (11 if e['id']=='ember' else 5)
                            e['hazards'].append({'x':target['x']+math.sin(a)*radius,'z':target['z']+math.cos(a)*radius,'r':3.2})
                elif d>reach*.8:
                    speed=(2.4 if boss else {'stalker':4.1,'brute':2.1,'wing':3.8,'wisp':2.5}[e['kind']])*(.45 if e['slow']>0 else 1)
                    pursuit.approach(self, e, target, d, speed*dt)
            elif math.hypot(e['x']-e['home_x'],e['z']-e['home_z'])>2:
                pursuit.advance(self, e, e['home_x'], e['home_z'], dt*2)
        for m in self.motes:m['ttl']-=dt
        self.motes=[m for m in self.motes if m['ttl']>0]

    def tick_burn(self,e,dt):
        e['burn']=max(0.,e['burn']-dt)
        e['burn_clock']=e.get('burn_clock',0.)+dt
        # Two ticks per second, the first half a second after the hit.
        if e['burn_clock']>=.5:
            e['burn_clock']-=.5
            owner=self.players.get(e.get('burn_owner'))
            amount=e.get('burn_dps',2.)*.5
            if e['id']==grove.GUARDIAN_ID and e['state']=='phase_change':return
            e['hp']=max(0,e['hp']-amount);e['flash']=max(e['flash'],.08)
            self.emit('hit',x=e['x'],z=e['z'],element='fire',value=max(1,int(amount)),burn=True,enemy=e['id'],
                      player=owner['id'] if owner else None)
            if e['hp']==0:
                e['hp']=1.
                if owner:self.hurt_enemy(e,1.,owner,'fire')
                else:e['hp']=0;e['respawn']=90.

    def update_projectiles(self,dt):
        remaining=[]
        for s in self.projectiles:
            s['life']-=dt;s['x']+=s['dx']*s['speed']*dt;s['z']+=s['dz']*s['speed']*dt;s['y']=height(s['x'],s['z'])+2.1
            # Projectiles sail over low boulders but still strike trunks, walls and big rocks.
            if blocked(s['x'],s['z'],.15,altitude=s['y']-.6):continue
            owner=self.players.get(s['owner'])
            if owner:
                for e in self.enemies.values():
                    if e['hp']<=0 or e['id'] in s['hit'] or (e['id']=='rift' and len(self.quest['seals'])<3):continue
                    if distance(s,e)<(2.7 if e['kind'] in ('boss','final') else 1.25):
                        damage = elements.projectile_damage(self, s, e, owner)
                        self.hurt_enemy(e, damage, owner, s['element'], finisher=s.get('finisher',False),stagger=s.get('stagger',False))
                        s['hit'].append(e['id'])
                        if not s['pierce']:s['life']=0;break
            if s['life']>0:remaining.append(s)
            elif not s['hit'] and self.in_combat(s['x'],s['z']):
                self.emit('whiff',x=s['x'],z=s['z'],element=s['element'],player=s['owner'],radius=1.)
        self.projectiles=remaining

    @staticmethod
    def stop_motion(p):
        p.update(speed=0., sprinting=False, stride=0., landing=0., jump_buffer=0.,
                 motion_stride=0., air_pose=0., motion_turn=0., guard_pose=0.)

    def walk(self,p,inp,dt):
        previous_yaw = p['yaw']
        mx, mz = inp.get('mx', 0), inp.get('mz', 0)
        magnitude = math.hypot(mx, mz)
        p['block'] = bool(inp.get('block')) and p['energy'] > 1 and p['dash'] <= 0
        casting = p['anim'] > 0 and p['action'] in ('light', 'heavy', 'ultimate')
        running = magnitude > .05 and inp.get('sprint') and not (casting or p['block'])
        p['sprinting'] = bool(running and p['dash'] <= 0)
        pace = 7.2 if p['character']['element'] == 'air' else 6.2
        pace *= 1 + p['character']['skills']['mobility'] * .08
        target = pace * min(1., magnitude)
        if p['block']:
            target *= .42
        elif p['sprinting']:
            target *= 1.52
        if magnitude > .05:
            mx, mz = mx / magnitude, mz / magnitude
            if p['dash'] <= 0:
                p['yaw'] = math.atan2(mx, mz)
        else:
            target = 0.
            mx, mz = math.sin(p['yaw']), math.cos(p['yaw'])
        if casting:
            p['yaw'] = inp.get('yaw', p['yaw'])
        # Accelerate along the requested heading. Reversals stay responsive.
        p['speed'] += clamp(target - p['speed'], -88 * dt, 65 * dt)
        speed = p['speed']
        if p['dash'] > 0:
            mx, mz, speed = math.sin(p['yaw']), math.cos(p['yaw']), 26.
            p['speed'] = 0.
        x, z = p['x'], p['z']
        nx = clamp(x + mx * speed * dt, -WORLD_LIMIT, WORLD_LIMIT)
        nz = clamp(z + mz * speed * dt, -WORLD_LIMIT, WORLD_LIMIT)
        # Folding the wing above an obstacle keeps the same altitude-aware collision
        # until the character has descended to ordinary jumping height.
        ground=floor_height(p['x'],p['z'])
        grounded=abs(p['vy'])<.01 and p['y']<=ground+.05
        altitude=p['y'] if p['y']>ground+2.5 else None
        feet=p['y']
        if not blocked(nx,p['z'],altitude=altitude,feet=feet):p['x']=nx
        if not blocked(p['x'],nz,altitude=altitude,feet=feet):p['z']=nz
        distance_moved = math.hypot(p['x'] - x, p['z'] - z)
        p['moving'] = distance_moved > .001
        p['landing'] = max(0., p['landing'] - dt)
        p['jump_buffer'] = max(0., p['jump_buffer'] - dt)
        p['stride'] = min(1.45, distance_moved / max(.001, dt * pace)) if p['dash'] <= 0 else 0.
        # Ease presentation independently of input, damage and collisions.
        weight = 1.-math.exp(-dt*14.)
        turn = clamp(math.sin(p['yaw']-previous_yaw)*2.,-1.,1.) if p['moving'] else 0.
        for key,value in (('motion_stride',p['stride']),('motion_turn',turn),('guard_pose',float(p['block']))):
            old = p.get(key,0.)
            p[key] = value if abs(value-old)<.002 else old+(value-old)*weight
        if grounded and p['stride'] > 0:
            old_phase = p['gait']
            phase = old_phase + dt * 11 * p['stride'] ** .68
            if int(phase / math.pi) != int(old_phase / math.pi):
                p['footfalls'] += 1
            p['gait'] = phase % math.tau
        floor=floor_height(p['x'],p['z'])
        if grounded and floor<=p['y']<=floor+STEP_HEIGHT+.2:
            # Walk down the far side of a boulder instead of floating off its edge.
            p['y']=floor;p['vy']=0;p['air_pose']=0.
            return
        p['vy']-=19*dt;p['y']+=p['vy']*dt
        if p['y'] <= floor:
            if p['vy'] < -3.5:
                p['landing'] = .23
                p['footfalls'] += 1
            p['y'] = floor
            p['vy'] = 6.8 if p['jump_buffer'] > 0 else 0.
            p['jump_buffer'] = 0.
        # Height, not vertical velocity, keeps the flight pose through the apex.
        lift = clamp((p['y']-floor)/.94,0.,1.)
        p['air_pose'] = lift*lift*(3.-2.*lift)

    def snapshot(self,viewer=None):
        data={'time':self.time,'day_time':self.day_time,'players':list(self.players.values()),'enemies':list(self.enemies.values()),'projectiles':self.projectiles,'quest':self.quest,'archive':self.archive.snapshot(),'opened':self.opened,'events':self.events,'items':self.items}
        data['fields'] = list(self.fields.values())
        data['difficulty'] = self.difficulty
        if viewer in self.moon_runs:data['moon_view']=self.moon_runs[viewer].view()
        return data

    def persistent(self):
        return {'day_time':self.day_time,'quest':self.quest,'archive':self.archive.snapshot(),'opened':self.opened,'dead':[e['id'] for e in self.enemies.values() if e['hp']<=0 and e['id']!=KEEPER_ID]}
