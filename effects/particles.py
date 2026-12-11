import math,random
from config import ELEMENTS
from world.terrain import height

class Effects:
    def __init__(self):self.particles=[];self.numbers=[];self.spells=[];self.rng=random.Random(8)
    def event(self,e):
        k=e['kind'];el=e.get('element','air');color=tuple(v/255 for v in ELEMENTS.get(el,{'color':(195,91,236)})['color'])
        if k in ('hit','hurt'):
            label=str(e['value'])
            if e.get('finisher'):label+='  ×1.5'
            self.numbers.append({'x':e['x'],'z':e['z'],'y':height(e['x'],e['z'])+2.6,'text':label,'life':1.,'color':(255,124,129) if k=='hurt' else (255,236,183)})
        if 'x' not in e:return
        if k in ('nova','cast','enemy_attack','dash','defeat','level','archive_bell','archive_impact','perfect_dodge','counterstrike'):
            self.spells.append({**e,'life':1.2 if k=='nova' else .65,'duration':1.2 if k=='nova' else .65,'color':color})
        count={'cast':12,'hit':16,'hurt':12,'defeat':42,'nova':75,'dash':20,'enemy_attack':36,'pickup':25,'level':70,'archive_bell':84,'archive_impact':36,'flight_gate':28}.get(k,0)
        if k=='perfect_dodge':count=22
        elif k=='counterstrike':count=50
        rad=e.get('radius',1.)
        for i in range(count):
            a=self.rng.random()*math.tau;speed=self.rng.uniform(1,5)*(1.5 if k=='nova' else 1)
            if k=='nova':x=e['x']+math.sin(a)*rad*.7;z=e['z']+math.cos(a)*rad*.7
            else:x=e['x'];z=e['z']
            life=self.rng.uniform(.3,1.1)
            self.particles.append([x,e.get('y',height(x,z))+self.rng.uniform(.1,2),z,math.sin(a)*speed,self.rng.uniform(1,5),math.cos(a)*speed,life,life,color,self.rng.uniform(.05,.22),el])
        self.particles=self.particles[-1600:]
    def update(self,dt):
        for spell in self.spells:spell['life']-=dt
        self.spells=[s for s in self.spells if s['life']>0]
        for p in self.particles:
            p[0]+=p[3]*dt;p[1]+=p[4]*dt;p[2]+=p[5]*dt;p[4]-=dt*(6 if p[10]=='earth' else 1);p[6]-=dt
        self.particles=[p for p in self.particles if p[6]>0]
        for n in self.numbers:n['life']-=dt;n['y']+=dt
        self.numbers=[n for n in self.numbers if n['life']>0]
