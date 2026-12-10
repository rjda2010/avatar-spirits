"""The shell on Haven's bank and the answering whales in its river."""
import math
import numpy as np
from engine.camera import look_at, perspective
from engine.geometry import triangle
from world.terrain import height
from world import tidesong

RIVER_LENGTH=8.
PEARL=(.78,.91,.85)
COPPER=(.76,.49,.25)
FOAM=(.46,.86,.81)


def shell_mesh():
    rows=[]
    def point(r,a,side):
        opening=1.+.055*math.cos(17*a)
        return (r*math.sin(a)*opening,r*math.cos(a)*opening,
                side*(.047+.24*math.sin(r*math.pi)+.045*r*math.cos(17*a)))
    for i in range(84):
        a=-1.24+2.48*i/84
        b=a+2.48/84
        for j in range(12):
            low,high=j/12,(j+1)/12
            for side in (-1,1):
                p,q,r,s=point(low,a,side),point(high,a,side),point(high,b,side),point(low,b,side)
                gleam=(1+math.cos(17*(a+b)/2))/2
                color=(.52+.42*gleam,.73+.18*gleam,.70+.26*gleam)
                triangle(rows,p,r,q,color);triangle(rows,p,s,r,color)
            if j==11:
                p,q,r,s=point(1,a,1),point(1,b,1),point(1,b,-1),point(1,a,-1)
                triangle(rows,p,q,r,PEARL);triangle(rows,p,r,s,PEARL)
    return np.asarray(rows,dtype='f4')


def shell(renderer,viewer,t):
    x,z=tidesong.SHELL;y=height(x,z);yaw=-1.85
    add=renderer.add
    add('basalt',(x,y+.16,z),(.64,.16,.59),(.34,.45,.44),.45)
    add('cylinder',(x,y+.37,z),(.34,.10,.34),COPPER)
    add('cylinder',(x,y+.53,z),(.13,.21,.13),COPPER)
    add('tide_shell',(x,y+.65,z),(.70,.77,.71),(1.,1.,1.),yaw,glow=.06)
    singing=viewer and tidesong.ANSWERED in viewer['character']['lore']
    if singing:
        for i in range(2):
            r=.34+((t*.24+i*.5)%1.)*1.1
            add('thin_ripple',(x+1.9,height(x+1.9,z)+.20,z),(r,.04,r*.69),FOAM,glow=.38)


def listening_stone(renderer):
    x,z=tidesong.STONE;y=height(x,z)
    renderer.add('basalt',(x,y+.47,z),(.66,.62,.48),(.75,.80,.71),.32,roll=.1)
    for i in range(3):
        renderer.add('thin_ripple',(x,y+1.11+i*.012,z),(.13+i*.11,.05,.10+i*.09),COPPER,glow=.22)


def river_positions(age):
    f=min(1.,max(0.,age/RIVER_LENGTH))
    z=10.-8.8*f;x=34.+8.*math.sin(z*.022)
    rise=math.sin(math.pi*f)
    mother=(x,height(x,z)-.48+2.62*rise,z)
    calf=(x-2.2+.49*math.sin(f*math.pi),height(x,z)+1.+.88*rise,z-3.1+.75*math.cos(f*math.pi))
    return mother,calf


class RiverCamera:
    hide_viewer=True
    portrait=False

    def __init__(self,age,aspect):
        mother,calf=river_positions(age)
        x,y,z=mother
        self.target=np.array((x-.3,height(x,z)+1.55,z+.12))
        self.eye=np.array((x-13.6+age*.18,height(x,z)+4.45,z-6.1+age*.22))
        self.distance=float(np.linalg.norm(self.eye-self.target))
        self.vp=perspective(math.radians(42.),aspect)@look_at(self.eye,self.target)


def homecoming(renderer,age):
    mother,calf=river_positions(age)
    x,y,z=mother
    renderer.add('leviathan',mother,(.365,)*3,(1.,1.,1.),.14,roll=.14*math.sin(age*.57))
    renderer.add('leviathan',calf,(.090,)*3,(1.,1.,1.),1.8+.26*math.sin(age*.73),roll=.19*math.cos(age))
    for j in range(5):
        r=.55+(age*.79+j*.7)%3.5
        renderer.add('thin_ripple',(x,height(x,z)+.20+j*.006,z),(r,.04,r*.77),FOAM,glow=.34)
    for j in range(18):
        a=2.4*j+age*.36
        r=.5+(j%5)*.49
        renderer.add('sphere',(x+r*math.cos(a),max(height(x,z)+.42,y)+.48+.85*math.sin(age*.77+j),
                               z-2+r*math.sin(a)),(.032,.050,.032),PEARL,glow=.63)
