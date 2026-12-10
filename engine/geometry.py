"""Original low-poly meshes. No downloaded or proprietary game assets."""
import math
import numpy as np

def triangle(out,a,b,c,color=(1,1,1)):
    a,b,c=map(lambda v:np.array(v,dtype=float),(a,b,c));n=np.cross(b-a,c-a);n/=max(np.linalg.norm(n),1e-8)
    for p in (a,b,c):out.append((*p,*n,*color,0.))

def cube():
    v=[(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)];out=[]
    for a,b,c,d in [(0,3,2,1),(4,5,6,7),(0,4,7,3),(1,2,6,5),(3,7,6,2),(0,1,5,4)]:
        triangle(out,v[a],v[b],v[c]);triangle(out,v[a],v[c],v[d])
    return np.array(out,dtype='f4')

def cone(sides=9,top=0):
    out=[]
    for i in range(sides):
        a=i*math.tau/sides;b=(i+1)*math.tau/sides
        p=(math.cos(a),-1,math.sin(a));q=(math.cos(b),-1,math.sin(b));r=(math.cos(b)*top,1,math.sin(b)*top);s=(math.cos(a)*top,1,math.sin(a)*top)
        triangle(out,p,r,q);triangle(out,p,s,r);triangle(out,(0,-1,0),p,q)
        if top:triangle(out,(0,1,0),r,s)
    return np.array(out,dtype='f4')

def sphere(n=10,m=6):
    out=[]
    def p(i,j):
        a=math.tau*i/n;b=math.pi*j/m
        return math.sin(b)*math.cos(a),math.cos(b),math.sin(b)*math.sin(a)
    for j in range(m):
        for i in range(n):triangle(out,p(i,j),p(i+1,j+1),p(i+1,j));triangle(out,p(i,j),p(i,j+1),p(i+1,j+1))
    a=np.array(out,dtype='f4');a[:,3:6]=a[:,:3]
    return a

def ring():
    out=[]
    # Torus in X/Y plane. A vertical portal, or lay flat with a baked mesh.
    def p(i,j):
        a=math.tau*i/40;b=math.tau*j/6;r=1+.065*math.cos(b)
        return r*math.cos(a),r*math.sin(a),.065*math.sin(b)
    for i in range(40):
        for j in range(6):triangle(out,p(i,j),p(i+1,j),p(i+1,j+1));triangle(out,p(i,j),p(i+1,j+1),p(i,j+1))
    return np.array(out,dtype='f4')

def transformed(mesh,pos,scale,color,yaw=0):
    a=mesh.copy();a[:,:3]*=np.array(scale);a[:,3:6]/=np.maximum(np.abs(scale),.001);cs,sn=math.cos(yaw),math.sin(yaw)
    for start in (0,3):
        x=a[:,start].copy();z=a[:,start+2].copy();a[:,start]=x*cs+z*sn;a[:,start+2]=-x*sn+z*cs
    a[:,:3]+=np.array(pos);a[:,6:9]*=color
    return a
