"""Authoritative fixed-step world simulation used by solo and the TCP server."""
import math, random, time, copy
from config import WORLD_LIMIT, ELEMENTS, HAIRCUTS
from player.progression import award, max_hp, BRANCHES, ELEMENT_BRANCHES, validate_profile
from player.animation import DURATIONS, RELEASE
from world import beacon, crossing, flight, lanterns, tidesong
from world.moonwake import Moonwake
from world.combat import (LIGHT_BUFFER_SECONDS, NOVA_INNER_RADIUS, NOVA_OUTER_RADIUS, DODGE, DODGE_BUFFER_SECONDS,
                          BURN_SECONDS, combo_stage, impact_radius, imminent_hit, windup_duration)
from world.archive import Archive, KEEPER_ID, can_wear_mantle
from world import grove
from world.terrain import height, floor_height, blocked, STEP_HEIGHT, LANDMARKS, ATLAS_LANDMARKS, ARCHIVE_ENTRY, archive_distance, LORE

def distance(a,b):return math.hypot(a['x']-b['x'],a['z']-b['z'])
def clamp(v,a,b):return max(a,min(b,v))

# Tougher spirits are worth more: a brute takes ~2.4x the hits of a wisp.
SPIRIT_XP={'wisp':40,'wing':45,'stalker':55,'brute':80}
FIRST_BRIEFING_XP=60

class Simulation:
    def __init__(self, saved=None):
        self.players={};self.inputs={};self.enemies={};self.projectiles=[];self.pending=[];self.events=[];self.seq=0;self.time=0.;self.rng=random.Random(443)
        self.quest={'started':False,'seals':[],'finished':False};self.opened=[];self.motes=[]
        self.archive=Archive(saved.get('archive') if saved else None)
        self.moon_runs={}
        self.items=[]
        for i,(x,z) in enumerate([(-18,-6),(22,4),(-36,32),(35,-36),(-66,57),(-82,-75),(111,62),(92,-105),(-137,8)]):
            self.items.append({'id':f'chest{i}','x':x,'z':z,'kind':'chest' if i%3 else 'lore','lore':i%len(LORE)})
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

    def spawn_enemy(self,eid,x,z,kind):
        hp={'wisp':55,'stalker':80,'wing':60,'brute':130,'boss':300,'final':680}[kind]
        self.enemies[eid]={'id':eid,'x':x,'z':z,'home_x':x,'home_z':z,'hp':hp,'max_hp':hp,'kind':kind,'yaw':0.,'state':'idle','timer':1.,'phase':1,'attack_x':x,'attack_z':z,'slow':0.,'flash':0.,'respawn':90.,'hazards':[]}

    def add_player(self,pid,profile):
        validate_profile(profile)
        # A character identity is unique inside a room.
        if any(p['character']['uid']==profile.get('uid') for p in self.players.values()):raise ValueError('This character is already in the room.')
        p=copy.deepcopy(profile)
        p['name']=str(p['name'])[:18];p['level']=int(clamp(int(p['level']),1,50))
        p['skills']={b:int(clamp(p.get('skills',{}).get(b,0),0,3)) for b in BRANCHES}
        p['points']=int(clamp(p.get('points',0),0,49))
        self.players[pid]={'id':pid,'character':p,'x':0.,'z':2.,'y':height(0,2),'vy':0.,'yaw':0.,'hp':float(max_hp(p)),'energy':100.,'cooldowns':{'light':0.,'heavy':0.,'ability':0.,'ultimate':0.,'dodge':0.},'action':'idle','anim':0.,'anim_length':.5,'gait':0.,'action_serial':0,'hit_react':0.,'shield':0.,'invuln':0.,'block':False,'combo':0,'last_attack':-9.,'down':0.,'message':'Welcome to Lantern Haven. Find Keeper Reijer.','message_time':8.,'moving':False,'dash':0.}
        flight.clear(self.players[pid])
        self.players[pid]['light_queued']=False
        self.players[pid]['dodge_queued']=False
        self.players[pid]['input_seq']=0
        self.players[pid]['counter']=0.
        self.players[pid]['ferry_focus']=crossing.stage(p) not in ('sena','done')
        self.players[pid]['tide_focus']=tidesong.active(p) and not self.players[pid]['ferry_focus']
        if self.quest['finished']:
            self.players[pid]['message']='The Drowned Archive awaits in the atlas.' if self.archive.started else 'Keeper Reijer is waiting in Lantern Haven.'
        self.inputs[pid]={}
        return self.players[pid]

    def switch_player(self,pid,profile):
        """Change characters in-place without resetting the world or combat resources."""
        validate_profile(profile)
        p=self.players[pid]
        if profile['uid']==p['character']['uid']:raise ValueError('This character is already active.')
        if p['hp']<=0:raise ValueError('Wait until your character has recovered.')
        if pid in self.moon_runs:raise ValueError('Keer eerst terug uit Moonwake.')
        if p['gliding'] or p['sky_run']:raise ValueError('Land before switching characters.')
        if p.get('ferry_trip'):raise ValueError('Wacht tot de veerboot aanlegt.')
        if any(e['hp']>0 and distance(p,e)<18 for e in self.enemies.values()):
            raise ValueError('Move away from hostile spirits before switching characters.')
        if any(ally['id']!=pid and ally['character']['uid']==profile['uid'] for ally in self.players.values()):
            raise ValueError('This character is already in the room.')
        for key in ('beacon_count','beacon_demo','beacon_arrival','beacon_strike'):
            p.pop(key,None)
        previous=copy.deepcopy(p['character']);ratio=p['hp']/max_hp(previous)
        p['character']=copy.deepcopy(profile);p['hp']=max(1.,min(max_hp(profile),ratio*max_hp(profile)))
        p.update(action='idle',anim=0.,shield=0.,block=False,dash=0.,combo=0,moving=False,counter=0.,light_queued=False)
        p.update(ferry_scene=None,ferry_beats=0,ferry_east=False,ferry_lights=None,
                 ferry_focus=crossing.stage(profile) not in ('sena','done'))
        p.update(tide_node=None,tide_focus=tidesong.active(profile) and not p['ferry_focus'])
        p['action_serial']+=1;self.inputs[pid]={}
        self.pending=[art for art in self.pending if art['player']!=pid]
        self.projectiles=[art for art in self.projectiles if art['owner']!=pid]
        self.tell(p,'Now playing as '+profile['name']+' · '+profile['element'].upper())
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
                self.inputs[pid]={'mx':clamp(vals[0],-1,1),'mz':clamp(vals[1],-1,1),'yaw':vals[2]%(2*math.pi),'block':bool(cmd.get('block'))}
            except (ValueError,TypeError,OverflowError):return
            # Clients predict their own walking; the acknowledged sequence lets them replay the rest.
            seq=cmd.get('seq')
            if type(seq) is int and 0<=seq<2**31:p['input_seq']=seq
        elif p.get('ferry_trip'):return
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
        elif kind=='tonic':
            character=p['character']
            missing=max_hp(character)-p['hp']
            if character['inventory']['tonic']>0 and not self.is_down(p) and missing>0:
                character['inventory']['tonic']-=1
                restored=self.heal(p,65)
                self.emit('heal',x=p['x'],z=p['z'],element='water',value=int(restored),player=pid)
        elif kind=='skill':
            b=cmd.get('branch');c=p['character']
            if b in BRANCHES and c['points']>0 and c['skills'][b]<3:
                c['points']-=1;c['skills'][b]+=1;self.heal(p,18);self.tell(p,f'{ELEMENT_BRANCHES[c["element"]][b][c["skills"][b]-1]} learned.')
        elif kind in ('travel','flight_travel'):
            self.travel(p,cmd.get('id'),kind=='flight_travel')
        elif kind=='archive_mantle' and can_wear_mantle(p['character']):
            p['character']['archive_mantle'] = p['character'].get('archive_mantle') is not True

    def xp(self,p,value):
        if award(p['character'],value):
            # A level-up refills an active character; a downed one waits for respawn.
            self.heal(p,max_hp(p['character']));self.emit('level',x=p['x'],z=p['z'],element=p['character']['element'],value=p['character']['level']);self.tell(p,'Level gained. Open Skills to spend a skill point.')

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
            self.tell(p,'Land before using a spirit path.')
            return
        if any(e['hp']>0 and distance(p,e)<18 for e in self.enemies.values()):
            self.tell(p,'Cannot travel while hostile spirits are nearby.')
            return
        if launch_pad:
            if place=='orin':
                if not self.quest['finished'] and 'sky' not in p['character']['discovered']:return
                mentor=next(npc for npc in crossing.cast(p['character']) if npc['id']=='orin')
                x,z=mentor['x'],mentor['z']+3.8
                heading=math.pi
                message='Speak with Ruben to learn about the Silkwing.'
            else:
                course=next((c for c in flight.COURSES.values() if c.key==place),None)
                if not course or not flight.has_glider(p['character']):return
                x,z=course.launch
                heading=course.heading
                message='Press Interact at the launch platform.'
            p.update(x=x,z=z,y=height(x,z),vy=0.,dash=0.,yaw=heading)
            self.emit('flight_launch',player=p['id'],yaw=heading)
            self.tell(p,message)
            return
        lm=next((l for l in ATLAS_LANDMARKS if l['id']==place),None)
        unlocked=self.archive.started if place=='archive' else place in p['character']['discovered']
        if not lm or not unlocked:return
        x,z=ARCHIVE_ENTRY if place=='archive' else (lm['x'],lm['z']+13)
        p.update(x=x,z=z,y=height(x,z),vy=0.,dash=0.)
        if place=='archive':
            p.update(yaw=-math.pi/2,message_time=0.)
            self.emit('archive_arrival',player=p['id'],yaw=p['yaw'])
        else:
            self.tell(p,'The spirit paths carry you onward.')

    def attack(self,p,kind):
        if p['hp']<=0:return
        if kind=='jump':
            ground=floor_height(p['x'],p['z'])
            if p['gliding'] or p['y']>ground+.32:
                flight.toggle(self,p)
            elif p['y']<=ground+.12:
                p['vy']=6.8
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
        if p['energy']<cost:self.tell(p,'Let your energy recover.');return
        if kind=='ultimate' and c['skills']['offense']<2:
            self.tell(p,'Unlock the second Offensive skill to awaken this art.');return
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
                self.area(p,p['x']+dx*2,p['z']+dz*2,radius,dmg*2.3,el,cone=el=='fire',art='heavy',stagger='counter' if counter else ('earth' if el=='earth' else False))
        elif kind=='ability':
            if el in ('fire','air'):
                p['dash']=.45 if el=='air' else .34;p['invuln']=.6
                self.area(p,p['x']+dx*4,p['z']+dz*4,5,dmg*1.5,el,art='ability')
            else:
                p['shield']=6 if el=='earth' else 4
                if el=='water':self.heal(p,22)
                self.emit('nova',x=p['x'],z=p['z'],element=el,radius=4.,art='ability',player=p['id'])
        elif kind=='ultimate':
            self.area(p,p['x']+dx*5,p['z']+dz*5,13,dmg*5.5,el,art='ultimate',stagger='earth' if el=='earth' else False)
            if el=='water':
                # Healing rain mends active allies; downed allies still respawn normally.
                for ally in self.players.values():
                    if ally.get('moon_flying') or distance(p,ally)>=18:continue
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
            if element=='air' and e['kind'] not in ('boss','final'):
                d=max(1,distance(p,e));e['x']+=(e['x']-p['x'])/d*3;e['z']+=(e['z']-p['z'])/d*3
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
        if e['hp']==0:e['respawn']=90.
        if element=='water':e['slow']=2.
        self.emit('hit',x=e['x'],z=e['z'],element=element,value=int(damage),finisher=finisher,enemy=e['id'],
                  player=p['id'] if p else None)
        if e['hp']>0:
            if burn or (finisher and element=='fire'):
                # Fire keeps biting: a short burn that ticks twice a second.
                e['burn']=BURN_SECONDS;e['burn_dps']=max(2.,damage*.10);e['burn_owner']=p['id'] if p else None
                e['burn_clock']=0.
            if stagger:self.stagger(e,stagger)
        if e['hp']==0:
            self.emit('defeat',x=e['x'],z=e['z'],element=element)
            if e['id']==KEEPER_ID:
                self.archive.defeat(self,e)
                return
            boss=e['kind'] in ('boss','final')
            for ally in self.players.values():
                if distance(ally,e)<70:
                    self.xp(ally,240 if boss else SPIRIT_XP.get(e['kind'],45));ally['character']['inventory']['essence']+=4 if boss else 1
            if boss and e['id']!='rift':
                self.tell(p,'The guardian is free. Approach the shrine and press E.')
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
                    self.xp(ally,240);ally['character']['inventory']['essence']+=4
        self.quest['finished']=True
        self.emit('ending',x=keeper['x'],z=keeper['z'],tidesong=through_song)
        for ally in self.players.values():
            self.xp(ally,600);self.tell(ally,'Nahl remembers his name. Balance returns. Your journey continues.')

    def damage_player(self,p,damage,source):
        if p['hp']<=0 or p.get('moon_flying') or p['invuln']>0 or p['y']>height(p['x'],p['z'])+4.2:return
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
            p.update(ferry_trip=None,ferry_scene=None,ferry_beats=0)
            p['counter']=0.
            p['down']=5.;self.tell(p,'The lanterns call you home…')

    def interact(self,p):
        if p['hp']<=0:return
        if p['sky_run']:
            flight.abandon(self,p,'Run ended')
            return
        if p['gliding']:return
        if tidesong.visit(self,p):return
        if crossing.visit(self,p):return
        if beacon.visit(self,p):return
        if lanterns.visit(self,p):return
        course=flight.at_launch(p)
        if course:
            if flight.has_glider(p['character']):
                flight.launch(self,p,course)
            else:
                self.tell(p,'Ruben at the Temple of the Last Wind has a wing for you.')
            return
        c=p['character']
        for npc in crossing.cast(c):
            if distance(p,npc)<4.5:
                if npc['id']=='sena':
                    self.quest['started']=True
                    milestones=c.setdefault('milestones',[])
                    if 'reijer' not in milestones:
                        # The first briefing is a real step forward, not a silent conversation.
                        milestones.append('reijer');self.xp(p,FIRST_BRIEFING_XP)
                    text=(self.archive.briefing(self,p) if self.quest['finished'] else 'Vroeger wachtte Nahl tot de laatste mens was uitgepraat. Toen het verdriet hem te veel werd, sloot hij het op in een kruik. Hoor je dat bonzen bij het bos? Daar zit de eerste scherf. Volg de echo’s naar het bos, Mirrorwater en Cinder Gate.')
                    self.emit('dialogue',player=p['id'],speaker='sena',name=npc['name'],text=text)
                elif npc['id']=='taro':
                    if c['side_done']:text='Hoor je dat fluitje onder de steiger? Gisteren kreeg ik er zowaar antwoord op. Dat heb jij gedaan.'
                    elif c['inventory']['essence']>=5 and c['side_active']:
                        c['inventory']['essence']-=5;c['inventory']['tonic']+=3;c['side_done']=True;self.xp(p,180);text='Vijf stemmen. Allemaal anders. Ik dacht dat ik dezelfde vijf noten terug zou krijgen. Hier, drie flesjes voor onderweg.'
                    else:c['side_active']=True;text='Er zaten vijf geesten onder mijn steiger. Elke ochtend floten ze als ik begon te zagen. Breng me vijf spirit essences, dan geef ik ze hun stemmen terug. Ik heb drie genezende drankjes voor je.'
                    self.emit('dialogue',player=p['id'],speaker='taro',name=npc['name'],text=text)
                else:
                    if 'sky_lore' not in c['lore']:c['lore'].append('sky_lore');self.xp(p,100)
                    if c['inventory']['relic']>=3:
                        c['inventory']['relic']-=3;c['points']+=1
                        self.tell(p,'Ruben restored an ancient teaching: +1 skill point for 3 relics.')
                    learned=flight.learn(self,p)
                    text=('Take this Silkwing. Jump and press Jump again in the air to open it. Find launch platforms in the Sky Trails page of the atlas. Hold Block in flight to dive.'
                          if learned else 'The Hollow Keeper is not your enemy. The corruption is. Three echoes will open his prison. Speak his name: Nahl.')
                    self.emit('dialogue',player=p['id'],speaker='orin',name=npc['name'],text=text)
                return
        if self.archive.interact(self,p):
            return
        for item in self.items:
            if item['id'] in self.opened or distance(p,item)>3.5:continue
            self.opened.append(item['id'])
            if item['kind']=='chest':c['inventory']['tonic']+=1;c['inventory']['relic']+=1;self.xp(p,65);self.tell(p,'Treasure found: relic +1, healing tonic +1.')
            elif item['kind']=='herb':c['inventory']['tonic']+=1;self.tell(p,'Moonleaf gathered: healing tonic +1.')
            else:
                index=item['lore'];key=f'lore{index}'
                if key not in c['lore']:c['lore'].append(key);self.xp(p,70)
                title,text=LORE[index];self.emit('dialogue',player=p['id'],name=title,text=text)
            self.emit('pickup',x=item['x'],z=item['z'],element=c['element']);return
        for lm in LANDMARKS:
            if distance(p,lm)>11:continue
            lid=lm['id']
            if lid in ('grove','frost','ember'):
                if self.enemies[lid]['hp']>0:self.tell(p,'Free the corrupted guardian before restoring this shrine.')
                elif lid not in self.quest['seals']:
                    self.quest['seals'].append(lid);self.quest['started']=True
                    for ally in self.players.values():self.xp(ally,160)
                    self.emit('nova',x=lm['x'],z=lm['z'],element=lm['nation'],radius=12)
                    self.tell(p,{'grove':'In het hout hoor je Nahl fluisteren. “Vertel maar. Ik heb tijd.”',
                                 'frost':'Onder het ijs klinkt een tweede stem. “Wie luistert er eigenlijk naar jou, Nahl?”',
                                 'ember':'In de as staat een kruik met twee handvatten. Nahl had hem al die jaren alleen gedragen.'}[lid])
                    if lid=='frost' and tidesong.stage(c)=='meet':
                        self.emit('tide_hint',player=p['id'])
                else:self.tell(p,'This spirit shrine is at peace.')
            elif lid=='rift':self.tell(p,'The three echoes must be restored.' if len(self.quest['seals'])<3 else 'Nahl waits. Free him from the corruption.')
            elif lid=='cave':
                if 'cave_secret' not in c['lore']:c['lore'].append('cave_secret');c['inventory']['relic']+=3;self.xp(p,160)
                self.emit('dialogue',player=p['id'],name='The remembered names',text='A hundred names are carved here. At the very end, a fresh inscription reads: Nahl, keeper of the listening places.')
            else:self.tell(p,'A spirit waypoint. Open M to travel to discovered places.')
            return
        self.tell(p,'Approach a person, treasure, or shrine to interact.')

    def step(self,dt):
        previous_time = self.time
        dt=min(dt,.06);self.time+=dt
        for p in self.players.values():
            beacon.step_demo(self, p, previous_time)
            if p['id'] in self.moon_runs:
                self.step_moon(p['id'],dt)
                continue
            for k in p['cooldowns']:p['cooldowns'][k]=max(0,p['cooldowns'][k]-dt)
            for k in ('anim','shield','invuln','message_time','dash','hit_react','counter'):p[k]=max(0,p[k]-dt)
            if p['hp']<=0:
                p['light_queued']=False
                p['down']-=dt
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
            p['energy']=min(100,p['energy']+dt*(8 if p['block'] else 19))
            flight.check_course(self,p)
            for lm in ATLAS_LANDMARKS:
                if lm['id']=='archive' and not self.archive.started:continue
                in_range=archive_distance(p['x'],p['z'])<31 if lm['id']=='archive' else distance(p,lm)<18
                if in_range and lm['id'] not in p['character']['discovered']:
                    p['character']['discovered'].append(lm['id']);self.xp(p,80)
                    if lm['id']=='archive':
                        self.emit('archive_title',player=p['id'],title='The Drowned Archive',subtitle='The western marshes')
                    else:
                        self.emit('discover',player=p['id'],name=lm['name'],x=lm['x'],z=lm['z'])
                        self.tell(p,'Discovered '+lm['name']+' · waypoint unlocked')
        waiting=[]
        for art in self.pending:
            if art['at']>self.time:waiting.append(art);continue
            caster=self.players.get(art['player'])
            if caster and caster['hp']>0 and caster['action_serial']==art['serial']:
                self.release_art(caster,art['kind'],art['damage'],art['element'],art['yaw'],art['counter'])
        self.pending=waiting
        self.update_projectiles(dt)
        for e in self.enemies.values():
            if e['hp']<=0:
                if e['kind'] not in ('boss','final'):
                    e['respawn']-=dt
                    if e['respawn']<=0 and all(distance(p,e)>45 for p in self.players.values()):
                        e.update(hp=e['max_hp'],x=e['home_x'],z=e['home_z'],state='idle',timer=1.)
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
            targets=[p for p in self.players.values() if p['hp']>0 and not p.get('moon_flying')]
            if not targets:continue
            target=min(targets,key=lambda p:distance(p,e));d=distance(e,target)
            boss=e['kind'] in ('boss','final');reach=7 if boss else (13 if e['kind']=='wisp' else 2.5)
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
                    e['state']='recover';e['timer']=1.3 if boss else 1.
            elif e['state']=='recover':
                if e['timer']<=0:e['state']='idle'
            elif d < (34 if boss else 23):
                e['yaw']=math.atan2(target['x']-e['x'],target['z']-e['z'])
                if d<reach and e['timer']<=0:
                    e['state']='windup';e['timer']=windup_duration(e)
                    e['attack_x']=target['x'];e['attack_z']=target['z'];e['hazards']=[]
                    self.emit('windup',x=e['x'],z=e['z'],enemy=e['id'],duration=e['timer'],boss=boss)
                    if boss and e['phase']==2:
                        for j in range(3 if e['id']!='rift' else 5):
                            a=j*math.tau/(3 if e['id']!='rift' else 5)+self.time
                            radius=7 if e['id']=='frost' else (11 if e['id']=='ember' else 5)
                            e['hazards'].append({'x':target['x']+math.sin(a)*radius,'z':target['z']+math.cos(a)*radius,'r':3.2})
                elif d>reach*.8:
                    speed=(2.4 if boss else {'stalker':4.1,'brute':2.1,'wing':3.8,'wisp':2.5}[e['kind']])*(.45 if e['slow']>0 else 1)
                    nx=e['x']+math.sin(e['yaw'])*speed*dt;nz=e['z']+math.cos(e['yaw'])*speed*dt
                    if not blocked(nx,nz,.65):e['x'],e['z']=nx,nz
            elif distance(e,{'x':e['home_x'],'z':e['home_z']})>2:
                angle=math.atan2(e['home_x']-e['x'],e['home_z']-e['z']);e['x']+=math.sin(angle)*dt*2;e['z']+=math.cos(angle)*dt*2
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
            self.emit('hit',x=e['x'],z=e['z'],element='fire',value=max(1,int(amount)),burn=True,enemy=e['id'])
            if e['hp']==0:
                e['hp']=1.
                if owner:self.hurt_enemy(e,1.,owner,'fire')
                else:e['hp']=0;e['respawn']=90.

    def update_projectiles(self,dt):
        remaining=[]
        for s in self.projectiles:
            s['life']-=dt;s['x']+=s['dx']*s['speed']*dt;s['z']+=s['dz']*s['speed']*dt;s['y']=height(s['x'],s['z'])+2.1
            # Projectiles sail over low boulders but still strike trunks, walls and big rocks.
            if blocked(s['x'],s['z'],.15,altitude=s['y']-.6):s['life']=0
            owner=self.players.get(s['owner'])
            if owner:
                for e in self.enemies.values():
                    if e['hp']<=0 or e['id'] in s['hit'] or (e['id']=='rift' and len(self.quest['seals'])<3):continue
                    if distance(s,e)<(2.7 if e['kind'] in ('boss','final') else 1.25):
                        self.hurt_enemy(e,s['damage'],owner,s['element'],finisher=s.get('finisher',False),stagger=s.get('stagger',False));s['hit'].append(e['id'])
                        if not s['pierce']:s['life']=0;break
            if s['life']>0:remaining.append(s)
            elif not s['hit'] and self.in_combat(s['x'],s['z']):
                self.emit('whiff',x=s['x'],z=s['z'],element=s['element'],player=s['owner'],radius=1.)
        self.projectiles=remaining

    def walk(self,p,inp,dt):
        mx,mz=inp.get('mx',0),inp.get('mz',0)
        length=max(1,math.hypot(mx,mz))
        p['block']=bool(inp.get('block')) and p['energy']>1 and p['dash']<=0
        speed=(7.2 if p['character']['element']=='air' else 6.2)*(1+p['character']['skills']['mobility']*.08)
        if p['block']:speed*=.42
        if p['dash']>0:mx=math.sin(p['yaw']);mz=math.cos(p['yaw']);speed=26;length=1
        elif abs(mx)+abs(mz)>.05:p['yaw']=math.atan2(mx,mz)
        if p['anim']>0 and p['action'] in ('light','heavy','ultimate'):p['yaw']=inp.get('yaw',p['yaw'])
        p['moving']=abs(mx)+abs(mz)>.05
        if p['moving']:p['gait']=(p['gait']+dt*11.)%math.tau
        nx=clamp(p['x']+mx/length*speed*dt,-WORLD_LIMIT,WORLD_LIMIT)
        nz=clamp(p['z']+mz/length*speed*dt,-WORLD_LIMIT,WORLD_LIMIT)
        # Folding the wing above an obstacle keeps the same altitude-aware collision
        # until the character has descended to ordinary jumping height.
        ground=floor_height(p['x'],p['z'])
        grounded=p['vy']<=0 and p['y']<=ground+.05
        altitude=p['y'] if p['y']>ground+2.5 else None
        feet=p['y']
        if not blocked(nx,p['z'],altitude=altitude,feet=feet):p['x']=nx
        if not blocked(p['x'],nz,altitude=altitude,feet=feet):p['z']=nz
        floor=floor_height(p['x'],p['z'])
        if grounded and floor<=p['y']<=floor+STEP_HEIGHT+.2:
            # Walk down the far side of a boulder instead of floating off its edge.
            p['y']=floor;p['vy']=0
            return
        p['vy']-=19*dt;p['y']+=p['vy']*dt
        if p['y']<floor:p['y']=floor;p['vy']=0

    def snapshot(self,viewer=None):
        data={'time':self.time,'players':list(self.players.values()),'enemies':list(self.enemies.values()),'projectiles':self.projectiles,'quest':self.quest,'archive':self.archive.snapshot(),'opened':self.opened,'events':self.events,'items':self.items}
        if viewer in self.moon_runs:data['moon_view']=self.moon_runs[viewer].view()
        return data

    def persistent(self):
        return {'quest':self.quest,'archive':self.archive.snapshot(),'opened':self.opened,'dead':[e['id'] for e in self.enemies.values() if e['hp']<=0 and e['id']!=KEEPER_ID]}
