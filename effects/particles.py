"""Client-side particles. Every element moves and looks different.

A particle is [x, y, z, vx, vy, vz, life, max_life, color, size, element, style]:
  fire  -> 'ember' (rising flame), 'spark' (fast bright fleck), 'smoke'
  water -> 'drop' (falls, splashes), 'mist', 'frost' (ice glitter)
  earth -> 'chunk' (tumbling rock with gravity), 'dust' (heavy brown puff)
  air   -> 'streak' (spirals around its origin), 'puff' (soft swirling ring)
"""
import math,random
from config import ELEMENTS
from world.terrain import height, biome, river_center

# Base particle budgets per event; scaled by the graphics preset's density.
COUNTS={'cast':12,'hit':24,'hurt':12,'defeat':42,'nova':75,'dash':20,'enemy_attack':36,'pickup':25,'level':70,
        'archive_bell':84,'archive_impact':36,'flight_gate':28,'perfect_dodge':22,'counterstrike':50,
        'resonance':64,'element_combo':40,'wall_block':17}
FIRE=((1.,.42,.06),(1.,.62,.12),(1.,.28,.03))
WATER=((.42,.78,1.),(.62,.90,1.),(.30,.62,.95))
EARTH=((.50,.41,.27),(.58,.49,.33),(.42,.35,.25))
AIR=((.88,.98,.95),(.78,.93,.90),(.96,1.,.98))


# Damage numbers carry the attacker's element colour, so a crowded fight stays legible.
NUMBER_COLORS={'fire':(255,170,96),'water':(150,222,255),'earth':(226,206,140),'air':(222,255,240)}


class Effects:
    def __init__(self):
        self.particles=[];self.numbers=[];self.spells=[];self.rng=random.Random(8);self.density=1.

    def emit(self,x,y,z,vx,vy,vz,life,color,size,el,style):
        self.particles.append([x,y,z,vx,vy,vz,life,life,color,size,el,style])

    def footstep(self, p):
        x, z, y = p['x'], p['z'], p['y']
        wet = abs(x - river_center(z)) < 3.8
        snow = biome(x,z) == 'water'
        count = 15 if p['landing'] else 5 if p['sprinting'] or wet else 1
        color = (.66,.89,1.) if wet or snow else (.58,.44,.28)
        for _ in range(round(count * self.density)):
            a = self.rng.random() * math.tau
            speed = self.rng.uniform(.25, 2.2)
            self.emit(x, y+.09, z, math.cos(a)*speed, 1.9 if wet else .47,
                      math.sin(a)*speed, self.rng.uniform(.18,.48), color,
                      .085 if wet else .18, 'water' if wet else 'earth', 'drop' if wet else 'dust')

    def number(self,e,text,color,size=23,life=1.,lift=2.6):
        self.numbers.append({'x':e['x'],'z':e['z'],'y':height(e['x'],e['z'])+lift,'text':text,'life':life,'max_life':life,
                             'color':color,'size':size})

    def event(self,e):
        k=e['kind'];el=e.get('element','air');color=tuple(v/255 for v in ELEMENTS.get(el,{'color':(195,91,236)})['color'])
        if k=='hit':
            if e.get('burn'):
                self.number(e,str(e['value']),(255,150,70),15,.6,2.2)
            else:
                label=str(e['value'])
                if e.get('finisher'):label+='  ×1.5'
                big=e.get('finisher') or e['value']>=60
                self.number(e,label,NUMBER_COLORS.get(el,(255,236,183)),30 if big else 23)
        elif k=='hurt':
            self.number(e,str(e['value']),(255,110,118),26,1.1,2.4)
        elif k=='block' and e.get('value',0)>0:
            self.number(e,('WARD ' if e.get('ward') else 'AFGEWEERD ')+'−'+str(e['value']),NUMBER_COLORS.get(el,(220,220,220)),18,1.,3.1)
        elif k=='heal' and e.get('value',0)>0:
            self.number(e,'+'+str(e['value']),(150,240,170),22,1.1,2.8)
        elif k=='stagger':
            self.number(e,'GESTRUIKELD',(255,226,140),20,1.2,4.)
        if 'x' not in e:return
        if e.get('burn'):return
        if k in ('nova','cast','enemy_attack','dash','defeat','level','archive_bell','archive_impact','perfect_dodge','counterstrike',
                 'hit','block','whiff','stagger','element_combo'):
            long=k=='nova' and e.get('art')=='ultimate'
            duration=1.6 if long else (1.2 if k=='nova' else ({'hit':.42,'block':.5,'whiff':.55,'stagger':.8}.get(k,.65)))
            self.spells.append({**e,'life':duration,'duration':duration,'color':color})
        count=int(COUNTS.get(k,0)*self.density)
        if not count:return
        if el in ('fire','water','earth','air') and k in ('cast','hit','nova','dash','defeat','perfect_dodge','counterstrike','pickup',
                                                            'resonance','element_combo','wall_block'):
            getattr(self,'burst_'+el)(e,k,count)
        elif k=='whiff':
            self.burst_whiff(e,count,color,el)
        else:
            self.burst_generic(e,k,count,color,el)
        budget = int(1600*max(.35,self.density))
        if len(self.particles)>budget:
            del self.particles[:-budget]

    def impact_lights(self):
        """A brief pulse at the point of contact, synced with the impact sprites."""
        lights = []
        for spell in reversed(self.spells):
            if spell['kind'] not in ('hit', 'counterstrike', 'element_combo'):
                continue
            heavy = spell['kind'] != 'hit' or spell.get('finisher') or spell.get('value',0) >= 60
            age = spell['duration'] - spell['life']
            remaining = 1. - age / (.25 if heavy else .16)
            if remaining <= 0.:
                continue
            x, z = spell['x'], spell['z']
            power = (4.8 if heavy else 3.4) * remaining**2
            color = tuple(channel * power for channel in spell['color'])
            lights.append((x, height(x,z) + 1.55, z, 9. if heavy else 6., color))
            if len(lights) == 4:
                break
        return lights

    def burst_whiff(self,e,count,color,el):
        """A missed art fizzles out softly: smoke, drips, dust or a dying breeze."""
        style={'fire':'smoke','water':'drop','earth':'dust','air':'puff'}.get(el,'generic')
        for _ in range(count):
            a=self.rng.random()*math.tau
            x,z=e['x']+math.sin(a)*.3,e['z']+math.cos(a)*.3
            self.emit(x,height(x,z)+self.rng.uniform(.8,2.2),z,math.sin(a)*.6,self.rng.uniform(-.2,.6),math.cos(a)*.6,
                      self.rng.uniform(.4,.8),tuple(c*.7 for c in color),self.rng.uniform(.08,.2),el,style)

    def burst_generic(self,e,k,count,color,el):
        rad=e.get('radius',1.)
        for _ in range(count):
            a=self.rng.random()*math.tau;speed=self.rng.uniform(1,5)*(1.5 if k=='nova' else 1)
            if k=='nova':x=e['x']+math.sin(a)*rad*.7;z=e['z']+math.cos(a)*rad*.7
            else:x=e['x'];z=e['z']
            life=self.rng.uniform(.3,1.1)
            self.emit(x,e.get('y',height(x,z))+self.rng.uniform(.1,2),z,math.sin(a)*speed,self.rng.uniform(1,5),math.cos(a)*speed,
                      life,color,self.rng.uniform(.05,.22),el,'generic')

    def _origin(self,e,k):
        rad=e.get('radius',1.) if k=='nova' else .4
        a=self.rng.random()*math.tau
        r=rad*math.sqrt(self.rng.random())*(.85 if k=='nova' else 1.)
        x,z=e['x']+math.sin(a)*r,e['z']+math.cos(a)*r
        return a,x,z,height(x,z)

    def burst_fire(self,e,k,count):
        rng=self.rng;yaw=e.get('yaw')
        for i in range(count):
            a,x,z,ground=self._origin(e,k)
            if k=='cast' and yaw is not None:
                # A forward jet of flame from the fist.
                spread=rng.uniform(-.35,.35);speed=rng.uniform(5,11)
                self.emit(x,ground+rng.uniform(1.7,2.2),z,math.sin(yaw+spread)*speed,rng.uniform(-.4,1.2),math.cos(yaw+spread)*speed,
                          rng.uniform(.18,.38),rng.choice(FIRE),rng.uniform(.10,.20),'fire','ember')
                continue
            style='spark' if i%3==0 else ('smoke' if i%5==0 else 'ember')
            speed=rng.uniform(3,10) if style=='spark' else rng.uniform(.6,3.)
            up=rng.uniform(2.,6.) if style!='smoke' else rng.uniform(.6,1.6)
            self.emit(x,ground+rng.uniform(.2,1.8),z,math.sin(a)*speed,up,math.cos(a)*speed,
                      rng.uniform(.25,.9) if style!='smoke' else rng.uniform(.9,1.6),rng.choice(FIRE),
                      rng.uniform(.04,.09) if style=='spark' else rng.uniform(.12,.28),'fire',style)

    def burst_water(self,e,k,count):
        rng=self.rng
        for i in range(count):
            a,x,z,ground=self._origin(e,k)
            if i%4==0:
                self.emit(x,ground+rng.uniform(.3,1.8),z,math.sin(a)*1.5,rng.uniform(.2,.8),math.cos(a)*1.5,
                          rng.uniform(.6,1.2),rng.choice(WATER),rng.uniform(.42,.70),'water','mist')
            elif e.get('art') in ('lance','freeze') and i%2==0:
                self.emit(x,ground+rng.uniform(.5,2.4),z,math.sin(a)*rng.uniform(.5,2.),rng.uniform(-.3,1.),math.cos(a)*rng.uniform(.5,2.),
                          rng.uniform(.4,.9),(.80,.96,1.),rng.uniform(.05,.10),'water','frost')
            else:
                speed=rng.uniform(1.5,5.5)
                self.emit(x,ground+rng.uniform(.3,1.9),z,math.sin(a)*speed,rng.uniform(3.,7.),math.cos(a)*speed,
                          rng.uniform(.45,1.1),rng.choice(WATER),rng.uniform(.06,.16),'water','drop')

    def burst_earth(self,e,k,count):
        rng=self.rng
        for i in range(count):
            a,x,z,ground=self._origin(e,k)
            if i%3==0:
                self.emit(x,ground+rng.uniform(.1,.6),z,math.sin(a)*rng.uniform(.4,1.8),rng.uniform(.2,1.),math.cos(a)*rng.uniform(.4,1.8),
                          rng.uniform(.9,1.7),rng.choice(EARTH),rng.uniform(.4,.85),'earth','dust')
            else:
                size=rng.uniform(.20,.33) if i%5==0 else rng.uniform(.06,.17)
                speed=rng.uniform(1.5,6.) * (1.-size)
                self.emit(x,ground+rng.uniform(.1,1.2),z,math.sin(a)*speed,rng.uniform(4.,9.),math.cos(a)*speed,
                          rng.uniform(.7,1.3),rng.choice(EARTH),size,'earth','chunk')

    def burst_air(self,e,k,count):
        rng=self.rng
        for i in range(count):
            a,x,z,ground=self._origin(e,k)
            if i%9==0:
                self.emit(x,ground+rng.uniform(.4,2.),z,0.,rng.uniform(.3,1.2),0.,rng.uniform(.4,.8),rng.choice(AIR),rng.uniform(.3,.6),'air','puff')
            else:
                # Velocity is tangential, so streaks circle the burst instead of flying straight out.
                speed=rng.uniform(4.,9.)
                self.emit(x,ground+rng.uniform(.3,2.6),z,math.cos(a)*speed,rng.uniform(.5,2.5),-math.sin(a)*speed,
                          rng.uniform(.35,.8),rng.choice(AIR),rng.uniform(.18,.34),'air','streak')

    def update(self,dt):
        for spell in self.spells:spell['life']-=dt
        self.spells=[s for s in self.spells if s['life']>0]
        swirl_c,swirl_s=math.cos(dt*5.5),math.sin(dt*5.5)
        for p in self.particles:
            style=p[11]
            if style=='chunk':
                p[4]-=dt*16
                floor=height(p[0],p[2])
                if p[1]<floor+p[9] and p[4]<0:
                    p[1]=floor+p[9];p[4]*=-.35;p[3]*=.6;p[5]*=.6  # Rocks bounce and settle.
            elif style=='drop':p[4]-=dt*13
            elif style in ('ember','smoke'):
                p[4]+=dt*(1.2 if style=='ember' else .5);drag=1-min(1.,dt*2.2);p[3]*=drag;p[5]*=drag
            elif style=='spark':p[4]-=dt*5
            elif style=='dust':drag=1-min(1.,dt*1.5);p[3]*=drag;p[5]*=drag;p[4]*=drag
            elif style=='streak':
                vx,vz=p[3],p[5];p[3]=vx*swirl_c-vz*swirl_s;p[5]=vx*swirl_s+vz*swirl_c
            elif style=='generic':p[4]-=dt*(6 if p[10]=='earth' else 1)
            p[0]+=p[3]*dt;p[1]+=p[4]*dt;p[2]+=p[5]*dt;p[6]-=dt
        self.particles=[p for p in self.particles if p[6]>0]
        for n in self.numbers:n['life']-=dt;n['y']+=dt
        self.numbers=[n for n in self.numbers if n['life']>0]
