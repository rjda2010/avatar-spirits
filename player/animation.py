"""Continuous full-body bending choreography with two-bone limb IK.

All phases derive from authoritative animation time, so remote clients see the
same anticipation, strike, and recovery. This module needs no graphics library.
"""
import math
from world.terrain import floor_height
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
    dvec=sub(target,a);d=clamp(norm(dvec),abs(upper-lower)+.001,upper+lower-.001);axis=unit(dvec) if norm(dvec)>1e-7 else (0,-1,0)
    projected=sub(sub(hint,a),mul(axis,dot(sub(hint,a),axis)))
    if norm(projected)<1e-5:
        fallback = (0,0,1) if abs(axis[2]) < .9 else (1,0,0)
        projected = sub(fallback,mul(axis,dot(fallback,axis)))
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
    spin:float=0.
    def point(self,v):
        x,y,z=v
        # Upper body leans and rotates from the pelvis; lower legs stay planted.
        weight=smooth((y-1.1)/.6);a=(self.twist-self.spin)*weight+self.spin;c,s=math.cos(a),math.sin(a);x,z=x*c+z*s,-x*s+z*c
        a=self.lean*weight;c,s=math.cos(a),math.sin(a);yy=y-1.35;y=1.35+yy*c-z*s;z=yy*s+z*c
        yy=y-1.35;c,s=math.cos(self.root_pitch),math.sin(self.root_pitch);y=1.35+yy*c-z*s;z=yy*s+z*c
        c,s=math.cos(self.root_roll),math.sin(self.root_roll);yy=y-1.35;x,yy=x*c-yy*s,x*s+yy*c
        plant=smooth((v[1]-.15)/.7)
        plant+=(1.-plant)*smooth(abs(math.sin(.5*self.root_pitch))*3)
        return x,yy+1.35+self.bob*plant,z


STANCE_WIDTH = {'fire':.23, 'water':.24, 'earth':.34, 'air':.23}
REST_HANDS = {
    'fire': ((-.46,1.50,.11), (.47,1.51,.12)),
    'water': ((-.46,1.515,.14), (.47,1.53,.17)),
    'earth': ((-.52,1.49,.11), (.51,1.49,.15)),
    'air': ((-.46,1.51,.11), (.46,1.54,.15)),
}


def _gesture(p,t,hands):
    speaker = p['witness']
    breath = math.sin(t*1.7+p.get('x',0.))
    talking = p.get('speaking',False)
    if speaker=='sena':
        hands[-1]=(-.17,1.80,.34)
        hands[1]=(.32,1.94+breath*.054,.32) if talking else (.20,1.76,.34)
    elif speaker=='taro':
        hands[-1]=(-.28,1.68,.31)
        hands[1]=(.45,1.94+breath*.070,.43) if talking else (.49,1.55,.25)
    elif speaker=='orin':
        hands[-1]=(-.38,1.84,.34)
        hands[1]=(.29,2.14+breath*.045,.35) if talking else (.34,1.85,.32)
    return breath*(.085 if talking else .031)


def _locomotion(p,t,el,width):
    """Mix the rest pose, planted step and running cycle before limb IK."""
    stride = clamp(p.get('motion_stride',p.get('stride',1.) if p.get('moving') else 0.),0.,1.45)
    blend = smooth(stride)
    sprint = smooth((stride-1.)/.45)
    gait = p.get('gait',t*11)
    turn = p.get('motion_turn',0.)
    breath = math.sin(t*1.7)
    hips = 1.27-(.09*(1.-blend) if el=='earth' else 0.)
    feet = {-1:(-width,.17,.08),1:(width,.17,.08)}
    hands = {side:(x,y+.025*breath,z) for side,(x,y,z) in zip((-1,1),REST_HANDS[el])}
    bob = breath*.018*(1.-blend)
    twist = breath*(.025 if el in ('water','air') else .012)*(1.-blend)
    lean = 0.
    if stride > 0.:
        swing, travel = math.sin(gait), math.cos(gait)
        bob += swing**2*(.04+.02*sprint)*blend
        lean = .10*stride+.10*sprint
        twist += ((.10+.055*sprint)*travel + .13*turn)*blend
        for side in (-1,1):
            reach = side*travel
            # Feet slow vertically just before contact and just after toe-off.
            lift = max(0.,-side*swing)**2
            foot = (side*width, .17+lift*(.26+.15*sprint), reach*(.52+.09*sprint))
            hand = (side*(.47+.045*lift), 1.71-reach*.07+.21*sprint, -reach*(.37+.15*sprint))
            feet[side] = mix(feet[side],foot,blend)
            hands[side] = mix(hands[side],hand,blend)
    elif p.get('witness'):
        twist += _gesture(p,t,hands)
    elif p.get('resident'):
        talking = p.get('speaking')
        if p['resident']=='nima':
            hands[-1] = (-.23,1.76,.36)
            hands[1] = (.47,2.1+.125*breath,.42) if talking else (.28,1.77,.33)
        else:
            hands[1] = (.31,1.87,.32)
            hands[-1] = (-.64,1.97+.1*breath,.36) if talking else (-.4,1.62,.24)
        twist += breath*(.10 if talking else .027)
    return hands, feet, hips, bob, twist, lean, smooth(stride/.25)


def _air_weight(p):
    if 'air_pose' in p:
        return clamp(p['air_pose'])
    # Older snapshots lack the animation channel. Velocity alone goes to
    # zero at the apex, even though the actor is still well above the floor.
    if 'y' in p and 'x' in p and 'z' in p and not p.get('witness'):
        return smooth((p['y']-floor_height(p['x'],p['z']))/.94)
    return smooth(abs(p.get('vy',0.))/4.)


def _jump(p, feet, hands, width, air):
    """Knee drive rises into a suspended apex, then uncurls for contact."""
    rise = smooth(.5+p.get('vy',0.)/13.)
    for side in (-1,1):
        lead = side==-1
        up = (side*width,.68 if lead else .35,.34 if lead else -.32)
        down = (side*width,.32 if lead else .21,.21 if lead else -.12)
        feet[side] = mix(feet[side],mix(down,up,rise),air)
        extent = (side*(.85-.24*rise),2.02+.26*rise,.08+side*(.14-.35*rise))
        hands[side] = mix(hands[side],extent,air)


def _support_hips(hips,feet):
    """Keep the contact foot within leg reach without stretching either bone."""
    limit = hips
    for side,(x,y,z) in feet.items():
        # Leave a little knee flex at full extension. Limit the adjustment on
        # sharp ledges, where one foot may hang clear of the lower surface.
        height = math.sqrt(max(0.,1.105**2-(x-side*.20)**2-z*z))
        limit = min(limit,y+height)
    return max(hips-.20,limit)


class BendingAnimator:
    @staticmethod
    def sample(p,t):
        el = p['character']['element']
        width = STANCE_WIDTH[el]
        hands,feet,hips_y,bob,twist,lean,walking = _locomotion(p,t,el,width)
        gliding = p.get('gliding',False)
        air = _air_weight(p)
        # Compose the underlying pose first. A cast then has one continuous
        # path from these hands to the release and back, even during a jump.
        if air:
            _jump(p,feet,hands,width,air)
            lean += (.08-lean)*air
            twist *= 1.-air
            bob *= 1.-air
        base_bob,base_twist,base_lean = bob,twist,lean
        root_pitch = root_roll = spin = aura = influence = 0.
        duration = max(.01,p.get('anim_length',.5))
        active = p.get('anim',0)>0
        u = clamp(1-p.get('anim',0)/duration)
        action = p.get('action','idle') if active else 'idle'
        release_u = RELEASE[el].get(action,.12)/duration
        wind = smooth(u/max(.06,release_u*.8))
        strike = smooth((u-release_u+.12)/.16)
        recover = smooth((u-.52)/.48)
        power = strike*(1-recover)
        lead=1 if p.get('combo',1)%2 else -1
        base_hands=hands.copy();base_feet=feet.copy();base_hips=hips_y
        if action=='light':
            if el=='fire':
                ready=(lead*.47,2.04,-.12);extended=(lead*.25,2.16,.90)
                hands[lead]=mix(mix(hands[lead],ready,wind),extended,power);hands[-lead]=(-lead*.40,2.04,.32);twist=lead*(-.25*wind+.65*power);lean=.10*power
                feet[lead]=(lead*width,.17,.3*power)
            elif el=='water':
                angle=-1.1+u*3.3;hands[lead]=(lead*math.sin(angle)*.75,2.05+math.sin(u*math.pi)*.22,math.cos(angle)*.73)
                hands[-lead]=(-lead*math.sin(angle)*.48,1.85,math.cos(angle)*.35);twist=lead*.24*math.sin(u*math.pi*2)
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
                hands[1]=mix((.86,2.31,.14),(.13,2.15,.95),power);hands[-1]=mix((-.65,1.80,.10),(-.16,2.12,.90),power);twist=-.45*wind+.75*power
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
            # Enter from and release into the moving pose, even for an airborne cast.
            influence = smooth(u/min(.17,max(.10,release_u*.85)))*(1.-smooth((u-.61)/.39))
            arc = .25*math.sin(math.pi*influence) if action in ('heavy','ultimate') else 0.
            for side in (-1,1):
                # Route high sweeps in front of the shoulder instead of through
                # its pivot, where a two-bone elbow would suddenly flip over.
                hx,hy,hz = mix(base_hands[side],hands[side],influence)
                hands[side] = (hx,hy,hz+arc)
                feet[side] = mix(base_feet[side],feet[side],influence if action=='dodge' else influence*(1.-air))
            hips_y = base_hips+(hips_y-base_hips)*influence
            lean = base_lean+(lean-base_lean)*influence
            bob = base_bob+(bob-base_bob)*influence
            if el=='air' and action in ('heavy','ultimate','ability'):
                spin = twist
                twist += base_twist*(1.-influence)
            else:
                twist = base_twist+(twist-base_twist)*influence
            aura *= influence
        free = 1.-influence
        guard = clamp(p.get('guard_pose',float(bool(p.get('block')))))
        reach = clamp(p.get('reach',0.))*(1.-guard)*(1.-air)*free
        if guard:
            hands[-1] = mix(hands[-1],(-.32,2.38,.55),guard*free)
            hands[1] = mix(hands[1],(.32,2.25,.63),guard*free)
            hips_y -= .10*guard*free
            lean += (.07-lean)*guard*free
        if reach:
            hands[1] = mix(hands[1],(.33,2.07,.79),reach)
            hands[-1] = mix(hands[-1],(-.49,1.62,-.13),reach)
            hips_y -= .08*reach
            lean += .19*reach
            twist -= .16*reach
        if gliding:
            hands = {-1:(-.66,2.86,.12),1:(.66,2.86,.12)}
            feet = {-1:(-.18,.46,-.46),1:(.19,.43,-.49)}
            hips_y = 1.28
            root_pitch = -.19
            root_roll = -p.get('glide_bank',0.)*.36
            lean = twist = spin = bob = 0.
        else:
            root_roll = -.075*p.get('motion_turn',0.)*free
            # Load the knees quickly, then spend the rest of the landing
            # straightening up. A buffered second jump releases the crouch.
            elapsed = .23-p.get('landing',0.)
            compression = smooth(elapsed/.08)*smooth((.23-elapsed)/.15)*(1.-air)
            hips_y -= .16*compression
            lean += .13*compression
            if compression:
                for side in (-1,1):
                    hands[side] = mix(hands[side],(side*.59,1.71,.29),compression*free*(1.-guard)*(1.-reach))
        reaction = smooth(p.get('hit_react',0.)/.25)
        lean -= .16*reaction
        bob -= .06*reaction
        if p.get('hp',1)<=0:
            root_pitch = -1.1
            bob = -.50
            hands = {-1:(-.40,1.30,.40),1:(.40,1.30,.40)}
        contact = (1.-air)*(1.-smooth(abs(math.sin(.5*root_pitch))*3.))
        if not gliding and contact>0. and 'x' in p:
            yaw = p.get('yaw',0)
            cs,sn = math.cos(yaw),math.sin(yaw)
            ground = floor_height(p['x'],p['z'])
            for side in (-1,1):
                foot = feet[side]
                wx = p['x']+foot[0]*cs+foot[2]*sn
                wz = p['z']-foot[0]*sn+foot[2]*cs
                offset = clamp(floor_height(wx,wz)-ground,-.3,.3)*contact
                feet[side] = (foot[0],foot[1]+offset,foot[2])
        # The pelvis can settle independently under the jacket. Do not jerk
        # the shoulders down at each footfall or when stepping over an edge.
        shoulder_y = 2.24+(hips_y-1.27)
        if not gliding and contact>0. and walking:
            hips_y += (_support_hips(hips_y,feet)-hips_y)*contact*walking
        dash = action=='ability' and el in ('fire','air')
        joints={}
        for side in [-1,1]:
            shoulder=(side*.45,shoulder_y,0)
            # Sweep the elbows back before the wrists during a diving dash.
            pole = (side*.95,2.44,-.38) if dash else (side*.95,1.75,-.15)
            elbow_hint = ((side*.65,2.61,.50) if gliding else
                          mix((side*.57,1.85,-.30),pole,influence))
            elbow,hand=two_bone(shoulder,hands[side],.40,.36,elbow_hint)
            hip=(side*.20,hips_y,0);knee,ankle=two_bone(hip,feet[side],.56,.55,(side*.20,.65,.85))
            joints[side]={'shoulder':shoulder,'elbow':elbow,'hand':hand,'hip':hip,'knee':knee,'ankle':ankle}
        return Pose(joints,bob,root_pitch,root_roll,twist,lean,aura,spin)
