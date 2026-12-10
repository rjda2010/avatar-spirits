"""Continuous full-body bending choreography with two-bone limb IK.

All phases derive from authoritative animation time, so remote clients see the
same anticipation, strike, and recovery. This module needs no graphics library.
"""
import math
from world.terrain import height
from dataclasses import dataclass

DURATIONS={'light':.48,'heavy':.86,'ability':.66,'ultimate':1.1,'dodge':.5}
RELEASE={'fire':{'light':.07,'heavy':.18,'ultimate':.26},'water':{'light':.12,'heavy':.22,'ultimate':.30},'earth':{'light':.15,'heavy':.26,'ultimate':.32},'air':{'light':.07,'heavy':.16,'ultimate':.24}}

def clamp(v,a=0.,b=1.):return max(a,min(b,v))
def smooth(v):v=clamp(v);return v*v*(3.-2*v)
def mix(a,b,t):return tuple(x+(y-x)*t for x,y in zip(a,b))
def add(a,b):return tuple(x+y for x,y in zip(a,b))
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def mul(a,s):return tuple(x*s for x in a)
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def norm(a):return math.sqrt(dot(a,a))
def unit(a):return mul(a,1/max(norm(a),1e-7))

def two_bone(a,target,upper,lower,hint):
    """Solve a stable hinge joint in the plane through the pole/hint."""
    dvec=sub(target,a);d=clamp(norm(dvec),abs(upper-lower)+.001,upper+lower-.001);axis=unit(dvec)
    projected=sub(sub(hint,a),mul(axis,dot(sub(hint,a),axis)))
    if norm(projected)<1e-5:projected=(0,0,1)
    pole=unit(projected);along=(upper*upper-lower*lower+d*d)/(2*d);bend=math.sqrt(max(0,upper*upper-along*along))
    joint=add(a,add(mul(axis,along),mul(pole,bend)));end=add(a,mul(axis,d));return joint,end

@dataclass
class Pose:
    joints:dict
    bob:float=0.
    root_pitch:float=0.
    root_roll:float=0.
    twist:float=0.
    lean:float=0.
    aura:float=0.
    def point(self,v):
        x,y,z=v
        # Upper body leans and rotates from the pelvis; lower legs stay planted.
        weight=smooth((y-1.1)/.6);a=self.twist*weight;c,s=math.cos(a),math.sin(a);x,z=x*c+z*s,-x*s+z*c
        a=self.lean*weight;c,s=math.cos(a),math.sin(a);yy=y-1.35;y=1.35+yy*c-z*s;z=yy*s+z*c
        yy=y-1.35;c,s=math.cos(self.root_pitch),math.sin(self.root_pitch);y=1.35+yy*c-z*s;z=yy*s+z*c
        c,s=math.cos(self.root_roll),math.sin(self.root_roll);yy=y-1.35;x,yy=x*c-yy*s,x*s+yy*c
        plant=1. if abs(self.root_pitch)>.1 else smooth((v[1]-.15)/.7)
        return x,yy+1.35+self.bob*plant,z

class BendingAnimator:
    @staticmethod
    def sample(p,t):
        el=p['character']['element'];moving=p.get('moving',False);gait=p.get('gait',t*11);swing=math.sin(gait);idle=math.sin(t*1.7)
        duration=p.get('anim_length',.5);active=p.get('anim',0)>0;u=clamp(1-p.get('anim',0)/max(duration,.01));action=p.get('action','idle') if active else 'idle'
        # Three distinct phases instead of a single sine-wave arm movement.
        release_u=RELEASE[el].get(action,.12)/duration
        wind=smooth(u/max(.06,release_u*.8));strike=smooth((u-release_u+.12)/.16);recover=smooth((u-.52)/.48);power=strike*(1-recover)
        width={'fire':.23,'water':.24,'earth':.34,'air':.23}[el]
        hips_y=1.27-(.09 if el=='earth' and not moving else 0)
        feet={-1:(-width,.17,.08),1:(width,.17,.08)}
        hands={-1:(-.46,1.50,.11),1:(.47,1.51,.12)}
        if el=='water':hands={-1:(-.46,1.515,.14),1:(.47,1.53,.17)}
        elif el=='earth':hands={-1:(-.52,1.49,.11),1:(.51,1.49,.15)}
        elif el=='air':hands={-1:(-.46,1.51,.11),1:(.46,1.54,.15)}
        bob=idle*.018;twist=idle*(.025 if el in ('water','air') else .012);lean=0.;root_pitch=0.;root_roll=0.;aura=0.
        if moving:
            bob=abs(math.sin(gait))*.055;lean=.11
            for side in [-1,1]:
                phase=gait+(math.pi if side<0 else 0);feet[side]=(side*width,.17+max(0,math.sin(phase))*.25,math.cos(phase)*.55)
                hands[side]=(side*.47,1.71+math.cos(phase)*.07,-math.cos(phase)*.37)
            twist=math.sin(gait)*.10
        else:
            for side in [-1,1]:
                h=hands[side];hands[side]=(h[0],h[1]+idle*.025,h[2])
            speaker=p.get('witness')
            if speaker:
                breath=math.sin(t*1.7+p.get('x',0.))
                talking=p.get('speaking',False)
                if speaker=='sena':
                    hands[-1]=(-.17,1.80,.34)
                    hands[1]=(.32,1.94+breath*.054,.32) if talking else (.20,1.76,.34)
                elif speaker=='taro':
                    hands[-1]=(-.28,1.68,.31)
                    hands[1]=(.45,1.94+breath*.070,.43) if talking else (.49,1.55,.25)
                elif speaker=='orin':
                    hands[-1]=(-.38,1.84,.34)
                    hands[1]=(.29,2.14+breath*.045,.35) if talking else (.34,1.85,.32)
                twist+=breath*(.085 if talking else .031)
        lead=1 if p.get('combo',1)%2 else -1
        base_hands=hands.copy();base_feet=feet.copy();base_hips=hips_y
        if action=='light':
            if el=='fire':
                ready=(lead*.47,2.04,-.12);extended=(lead*.25,2.16,.90)
                hands[lead]=mix(mix(hands[lead],ready,wind),extended,power);hands[-lead]=(-lead*.40,2.04,.32);twist=lead*(-.25*wind+.65*power);lean=.10*power
                feet[lead]=(lead*width,.17,.3*power)
            elif el=='water':
                angle=-1.1+u*3.3;hands[lead]=(math.sin(angle)*.75,2.05+math.sin(u*math.pi)*.22,math.cos(angle)*.73)
                hands[-lead]=(-math.sin(angle)*.48,1.85,math.cos(angle)*.35);twist=.24*math.sin(u*math.pi*2)
            elif el=='earth':
                hips_y-=wind*.1*(1-recover);bob-=.08*power
                for side in [-1,1]:hands[side]=mix((side*.55,2.30,.08),(side*.36,1.98,.86),power)
                lean=.13*power
            else:
                angle=u*math.tau;hands[lead]=(lead*.45+math.sin(angle)*.18,2.13+math.cos(angle)*.20,.35+power*.55);hands[-lead]=(-lead*.55,2.05,.30)
                twist=lead*.35*math.sin(u*math.pi);feet[-lead]=(-lead*width,.17,.12)
            aura=power
        elif action=='heavy':
            if el=='earth':
                hips_y-=.20*power;lean=.4*power;bob-=.12*power
                for side in [-1,1]:hands[side]=mix((side*.48,2.90,.12),(side*.45,.92,.77),power)
                feet={-1:(-.40,.17,.12),1:(.40,.17,.12)}
            elif el=='water':
                hands[1]=mix((.60,2.30,-.08),(.13,2.15,.95),power);hands[-1]=mix((-.65,1.80,.10),(-.16,2.12,.90),power);twist=-.45*wind+.75*power
            elif el=='fire':
                angle=-1.2+u*3.6;hands[1]=(.30+math.sin(angle)*.48,2.15,math.cos(angle)*.75);hands[-1]=(-.48,2.12,.35)
                twist=-.4*wind+1.15*power;feet[1]=(.25,.17+.28*power,.45*power);lean=.12*power
            else:
                twist=math.tau*smooth(u);hands={-1:(-.70,2.08,.25),1:(.70,2.25,.25)};feet[1]=(.25,.17+.2*math.sin(u*math.pi),.15)
            aura=power
        elif action=='ultimate':
            for side in [-1,1]:hands[side]=mix((side*.55,2.95,.12),(side*.31,2.27,.92),power if el in ('fire','earth') else .15)
            if el=='fire':hands[-1]=(-.45,2.52,.60);twist=-.4*wind+.75*power
            elif el=='air':twist=math.tau*smooth(u)
            elif el=='water':bob+=math.sin(u*math.pi)*.12
            hips_y-=.12*power if el=='earth' else 0;aura=power
        elif action=='ability':
            if el in ('fire','air'):
                lean=.38;hands={-1:(-.47,1.68,-.40),1:(.47,1.68,-.40)}
                if el=='air':twist=math.tau*smooth(u)
            else:
                hands={-1:(-.53,2.12,.58),1:(.53,2.12,.58)};hips_y-=.14*math.sin(u*math.pi)
            aura=math.sin(u*math.pi)
        elif action=='dodge':
            root_pitch=math.tau*smooth(u);bob+=math.sin(u*math.pi)*.30;hips_y-=.15
            hands={-1:(-.35,1.94,.30),1:(.35,1.94,.30)}
            feet={-1:(-.22,.35,.20),1:(.22,.35,-.10)}
        if active:
            settle=smooth((u-.64)/.36)
            hands={side:mix(hands[side],base_hands[side],settle) for side in [-1,1]}
            feet={side:mix(feet[side],base_feet[side],settle) for side in [-1,1]}
            hips_y=hips_y+(base_hips-hips_y)*settle;lean*=1-settle
            if not (el=='air' and action in ('heavy','ultimate','ability')):twist*=1-settle
        if p.get('block') and action not in ('light','heavy','ultimate','dodge'):
            hands={-1:(-.32,2.38,.55),1:(.32,2.25,.63)};hips_y-=.10;lean=.07
        if p.get('gliding'):
            bank=p.get('glide_bank',0.)
            hands={-1:(-.66,2.86,.12),1:(.66,2.86,.12)}
            feet={-1:(-.18,.46,-.46),1:(.19,.43,-.49)}
            hips_y=1.28
            root_pitch=-.19
            root_roll=-bank*.36
            lean=0.
            twist=0.
        elif p.get('vy',0)>1 or p.get('vy',0)<-1:
            feet[-1]=(-width,.37,.25);feet[1]=(width,.26,-.17);hands={-1:(-.61,2.13,.05),1:(.61,2.13,.05)}
        if p.get('hit_react',0)>0:
            lean-=.16*clamp(p['hit_react']/.25);bob-=.06
        if p.get('hp',1)<=0:root_pitch=-1.1;bob=-.50;hands={-1:(-.40,1.30,.40),1:(.40,1.30,.40)}
        if not p.get('gliding') and abs(p.get('vy',0))<.1 and abs(root_pitch)<.1 and 'x' in p:
            yaw=p.get('yaw',0);cs,sn=math.cos(yaw),math.sin(yaw)
            for side in [-1,1]:
                foot=feet[side];wx=p['x']+foot[0]*cs+foot[2]*sn;wz=p['z']-foot[0]*sn+foot[2]*cs
                ground=height(wx,wz)-p.get('y',height(p['x'],p['z']))
                feet[side]=(foot[0],foot[1]+clamp(ground,-.3,.3),foot[2])
        joints={}
        for side in [-1,1]:
            shoulder=(side*.45,2.24+(hips_y-1.27),0)
            elbow_hint=(side*.65,2.61,.50) if p.get('gliding') else ((side*.57,1.85,-.30) if action=='idle' else (side*.95,1.75,-.15))
            elbow,hand=two_bone(shoulder,hands[side],.40,.36,elbow_hint)
            hip=(side*.20,hips_y,0);knee,ankle=two_bone(hip,feet[side],.56,.55,(side*.20,.65,.85))
            joints[side]={'shoulder':shoulder,'elbow':elbow,'hand':hand,'hip':hip,'knee':knee,'ankle':ankle}
        return Pose(joints,bob,root_pitch,root_roll,twist,lean,aura)
