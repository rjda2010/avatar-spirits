"""Folding wings, brass orrery and the southern observatory."""
import math
import numpy as np
from engine.geometry import triangle
from engine.camera import look_at, perspective
from world import starfall as story, story as route
from world.terrain import height

GOLD = (1., .68, .21)
AQUA = (.22, .91, 1.)
INDIGO = (.11, .16, .29)
COPPER = (.72, .42, .17)
PEARL = (1., .94, .68)


class LetterCamera:
    hide_viewer = True

    def __init__(self, step, age, aspect):
        # Frame the subject in the upper part of the shot, above the letter.
        if step == story.DONE:
            eye, target = (1.,8.,-6.), (0.,3.8,12.)
        elif step > story.DONE:
            eye, target = (-45.,15.4,155.), (-45.,13.,172.)
        elif step == story.CHOICE:
            eye, target = (-45.,18.5,160.), (-45.,10.4,179.)
        elif step == story.FIRST_FALL:
            eye, target = (-42.,26.,149.), (-45.,7.,167.)
        elif step == story.FIRST_RUN:
            eye, target = (-8.,9.,73.), (-28.,.5,98.)
        else:
            eye, target = (-11.,4.7,56.), (-16.,height(*story.DESK)+2.1,62.)
        self.eye = np.array(eye)
        self.eye[0] += 1.8*(1.-math.exp(-age*.25))
        self.target = np.array(target)
        self.distance = float(np.linalg.norm(self.eye-self.target))
        self.vp = perspective(math.radians(49.),aspect) @ look_at(self.eye,self.target)


def wing():
    # A ridged forewing and a tapered swallowtail share a hinge at the thorax.
    out = []
    outline = [(.04,0,.2), (.52,.18,.52), (1.2,.09,.62), (1.05,.05,.22),
               (.78,.02,-.03), (.92,.04,-.29), (.61,.01,-1.02), (.45,.01,-.53), (.04,0,-.2)]
    hub = (.38,.14,.01)
    for i, (a,b) in enumerate(zip(outline, outline[1:]+outline[:1])):
        inner_a, inner_b = [(np.array(v)*.81+np.array(hub)*.19) for v in (a,b)]
        color = (.43,.9,1.) if i%2 else (.95,.94,.71)
        triangle(out,hub,inner_b,inner_a,color)
        triangle(out,a,b,inner_a,(.95,.49,.16))
        triangle(out,b,inner_b,inner_a,(.95,.65,.26))
    return np.array(out, dtype='f4')


def moth(add, x, y, z, t, yaw, size=1.):
    y += .15*math.sin(3*t)
    flap = .32+.72*math.sin(t*8)
    for side in (-1,1):
        add('moth_wing',(x,y,z),(side*size,size,size),PEARL,yaw,glow=.67,roll=side*flap)
    add('sphere',(x,y,z),(.105*size,.12*size,.39*size),GOLD,yaw,glow=.92)
    for i in range(7):
        a = (i/7+t*.85)%1
        radius = size*(1-a)*.06
        add('sphere',(x-1.6*a*math.sin(yaw),y-.33*a+.09*math.sin(17*a),z-1.6*a*math.cos(yaw)),
            (radius,)*3,AQUA,glow=1.)


def star(add, x, y, z, radius, color, t):
    for direction in (1,-1):
        add('cone',(x,y+direction*radius*.65,z),(radius*.72,radius*.68,radius*.72),
            color,t,glow=.87,roll=math.pi if direction < 0 else 0.)


def orrery(add, x, y, z, t, size):
    for i in range(3):
        scale = (1-i*.20)*size
        add('ring',(x,y,z),(scale,scale,scale*.46),COPPER,t*(i+1)*.27,
            glow=.24,pitch=.34+i*.52)
    star(add,x,y,z,size*.39,PEARL,t)


def draw(renderer, p, now, near, lights, snapshot, portrait=False):
    if not p:
        return
    c = p['character']
    step = story.stage(c)
    add = renderer.add
    x,z = story.DESK
    if near(x,z,76):
        y = height(x,z)
        add('cylinder',(x,y+.2,z),(1.4,.27,1.4),INDIGO)
        add('cylinder',(x,y+.76,z),(.57,.48,.57),COPPER)
        add('dock_plank',(x,y+1.31,z),(1.23,.1,.76),INDIGO,pitch=-.18)
        add('cube',(x,y+1.45,z-.16),(.51,.025,.32),PEARL,.16,glow=.28,pitch=-.18)
        if step == 0 or p['z'] <= z+1 or abs(p['x']-x)>3.:
            orrery(add,x,y+3.46,z,now,1.48)
        lights.append((x,y+2,z,7.,GOLD))
        for i,(dx,dz) in enumerate(story.DIALS):
            dy = height(dx,dz)
            on = step >= story.FIRST_RUN or c.get('star_dials',2) & (1<<i)
            color = GOLD if on else AQUA
            add('cylinder',(dx,dy+.25,dz),(1.45,.29,1.45),INDIGO)
            add('flat_ring',(dx,dy+.57,dz),(1.21,.17,1.21),color,glow=.57)
            add('ring',(dx,dy+2.35,dz),(1.38,1.38,.67),COPPER,glow=.22)
            if on:
                star(add,dx,dy+2.35,dz,.66,GOLD,now)
                lights.append((dx,dy+2,dz,6.,GOLD))
            else:
                add('ring',(dx,dy+2.35,dz),(.53,.53,.42),AQUA,glow=.41)
    active = 'star_until' in p
    if near(-33.,117.,122):
        for i,(gx,gz) in enumerate(story.GATES):
            gy = height(gx,gz)
            target = step-story.FIRST_RUN+int(active and step < story.FIRST_FALL)
            lit = i == target and step <= story.FIRST_FALL and not (step == story.FIRST_FALL and active)
            color = GOLD if lit else (.13,.47,.54)
            for sign in (-1,1):
                px = gx+sign*3.35
                add('cylinder',(px,gy+1.6,gz),(.24,2.1,.24),INDIGO)
                for h in (.56,3.54):
                    add('cylinder',(px,gy+h,gz),(.35,.15,.35),COPPER)
                add('cone',(px,gy+4.4,gz),(.41,.78,.41),color,glow=.38)
            add('ring',(gx,gy+2.85,gz),(3.36,3.36,.98),COPPER)
            add('ring',(gx,gy+2.85,gz),(3.04,3.04,.45),color,glow=.87 if lit else .09)
            if lit:
                star(add,gx,gy+6.48,gz,.56,GOLD,now)
                lights.append((gx,gy+2,gz,9.,GOLD))
    if near(*story.COURT,90):
        observatory(add,p,step,now,lights,snapshot['time'])
        if snapshot['quest'].get('campaign') and route.unlocked(snapshot, c, 'echo'):
            echo_gate(renderer, now, lights, 'echo_aren' in c['lore'])
    guiding = step >= story.DONE and not c.get('lio_resting')
    following = 0 < step < story.DONE and story.close(p, (-33.,119.),76)
    if (guiding or following) and not portrait and not p.get('gliding'):
        goal = story.objective(c,active)[1] if following else snapshot.get('lio_target')
        yaw, reach = p['yaw'], .23
        if goal:
            dx,dz = goal[0]-p['x'], goal[1]-p['z']
            if math.hypot(dx,dz)>2.:
                yaw = math.atan2(dx,dz)
                reach = min(3.9, math.hypot(dx,dz)*.7)
        if active and goal and reach > .5:
            distance = math.hypot(dx,dz)
            for i in range(16):
                progress = ((i/16.+now*.36)%1.)
                along = .7+progress*max(.1,distance-.7)
                offset = .37*math.sin(11*progress-now*2.)
                sx = p['x']+along*math.sin(yaw)+offset*math.cos(yaw)
                sz = p['z']+along*math.cos(yaw)-offset*math.sin(yaw)
                radius = .072*math.sin(math.pi*progress)
                add('sphere',(sx,height(sx,sz)+.5+.25*math.sin(progress*8+now),sz),
                    (radius,)*3,GOLD,glow=.94)
        side = -1.55 if guiding else 1.55
        mx = p['x']+reach*math.sin(yaw)+side*math.cos(yaw)
        mz = p['z']+reach*math.cos(yaw)-side*math.sin(yaw)
        my = max(height(mx,mz)+2.25,p['y']+2.8)
        moth(add,mx,my,mz,now,yaw,.63)
    if step == story.DONE and near(0,10,57):
        for row in (-1,1):
            for i in range(9):
                add('paper_lantern',(row*5.,6.5+.05*(i-4)**2+.15*math.sin(now+i),i*2.7),
                    (.26,.4,.26),GOLD,glow=.95)


def observatory(add,p,step,t,lights,sim_time):
    for i,(x,z) in enumerate(story.PADS):
        y = height(x,z)
        active = ('star_until' in p and story.FIRST_FALL <= step < story.CHOICE
                  and story.FALLS[step-story.FIRST_FALL] == i)
        color = GOLD if active else AQUA
        add('flat_ring',(x,y+.24,z),(3.14,.28,3.14),color,glow=.85)
        for k in range(12):
            angle = k*math.tau/12
            sx,sz = x+3.14*math.cos(angle),z+3.14*math.sin(angle)
            add('cone',(sx,height(sx,sz)+.34,sz),(.14,.37,.14),color,glow=.7)
        if active:
            fraction = max(0.,(p['star_until']-sim_time)/story.FALL_TIME)
            radius = .14+fraction*2.9
            add('flat_ring',(x,y+.34,z),(radius,.15,radius),PEARL,glow=.94)
            star(add,x,y+1.+fraction*10,z,.7,GOLD,t)
            lights.append((x,y+2.,z,10.,GOLD))
    for i,(x,z) in enumerate(story.ALTARS):
        y = height(x,z)
        color = (GOLD,AQUA)[i]
        add('cylinder',(x,y+.6,z),(1.16,.77,1.16),INDIGO)
        add('flat_ring',(x,y+1.41,z),(1.14,.19,1.14),COPPER)
        add('ring',(x,y+3.4,z),(1.74,1.74,.47),color,glow=.53)
        if i:
            add('ring',(x,y+3.4,z),(.91,.91,.9),color,glow=.86)
        else:
            star(add,x,y+3.4,z,.88,GOLD,t)
    for i in range(11):
        a = (i-5)*.27
        x,z = -45+21*math.sin(a),165+21*math.cos(a)
        y = height(x,z)
        h = 4+4*math.cos(a)**6
        add('cylinder',(x,y+h/2,z),(.68,h/2,.68),INDIGO)
        add('cylinder',(x,y+h,z),(.91,.23,.91),COPPER)
        star(add,x,y+h+1.1,z,.59,AQUA,t)
    orrery(add,-45,height(-45,186)+12.,186,t,5.)
    if step == story.DONE+1:
        for i in range(9):
            moth(add,-45+10*math.cos(t*.25+i*.7),15+2*math.sin(t+i),171+5*math.sin(t*.25+i*.7),t+i,-t*.25-i*.7,.92)


def echo_gate(renderer, t, lights, freed):
    """Two moving rings meet above the last waypoint at the observatory."""
    x,z = route.FINALE
    y = height(x,z)
    color = AQUA if freed else GOLD
    add = renderer.add
    add('flat_ring',(x,y+.2,z),(3.8,.12,3.8),color,glow=.85)
    for i, tone in enumerate((COPPER, color, PEARL)):
        radius = 3.34-i*.22
        add('ring',(x,y+3.4,z+1.8),(radius,radius,.65-i*.23),tone,
            yaw=(i-1)*.25*math.sin(t),glow=.4+i*.25)
    for i in range(12):
        a = i*math.tau/12+t*.17
        px,py = x+3.35*math.cos(a),y+3.4+3.35*math.sin(a)
        star(add,px,py,z+1.8,.32 if i%3==0 else .16,PEARL,a)
    for i in range(40):
        age = (t*.24+i*.23)%1
        a = i*2.4+t*.7
        r = 2.85*(1.-age*.72)
        renderer.sprites.add((x+r*math.cos(a),y+.3+age*6,z+1.8+r*math.sin(a)),
                             (.11,.26),color,4,math.sin(age*math.pi)*.86)
    lights.append((x,y+2.,z+1.,9.,color))
