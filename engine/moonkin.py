"""Rest mesh and swimming motion shared by the leviathan and its calf."""
import math
import numpy as np


# The fins, jaw filigree and eyes all pass through the same continuous spine.
# This works for a fifty-metre animal and its shoulder-sized offspring.
SWIM = """
vec3 swim(vec3 p, float t) {
    float tail = smoothstep(1.,19.,p.z);
    float fin = smoothstep(2.5,12.,abs(p.x))*(1.-smoothstep(8.,16.,p.z));
    float stroke = sin(t*1.28-p.z*.135);
    p.y += stroke*(.12+tail*3.2) + fin*(sin(t*.91-p.z*.15)*2.65-.24);
    p.x += sin(t*.77-p.z*.17)*(.08+1.30*tail);
    p.z += fin*.53*cos(t*.91-p.z*.15);
    return p;
}
"""


def _skin(points, colors, surface):
    """Triangulate a longitudinal array of closed cross sections."""
    tangent = np.gradient(points, axis=0)
    across = np.roll(points,-1,axis=1)-np.roll(points,1,axis=1)
    normals = np.cross(across,tangent)
    normals /= np.maximum(np.linalg.norm(normals,axis=2,keepdims=True), 1e-7)
    outward = points-points.mean(axis=1,keepdims=True)
    if np.sum(normals*outward) < 0:
        normals *= -1
    colors = np.broadcast_to(colors,points.shape)
    data = np.concatenate((points,normals,colors,np.full((*points.shape[:2],1),surface)),axis=2)
    b = np.roll(data,-1,axis=1)
    return np.stack((data[:-1],b[:-1],b[1:],data[:-1],b[1:],data[1:]),axis=2).reshape(-1,10).astype('f4')


def _tube(path, radius, color, surface):
    path = np.asarray(path)
    tangent = np.gradient(path,axis=0)
    tangent /= np.maximum(np.linalg.norm(tangent,axis=1,keepdims=True),1.e-6)
    u = np.cross(tangent, (0.,1.,0.))
    u /= np.maximum(np.linalg.norm(u,axis=1,keepdims=True),1.e-6)
    v = np.cross(tangent,u)
    a = np.arange(7)*math.tau/7
    circle = u[:,None,:]*np.cos(a)[None,:,None]+v[:,None,:]*np.sin(a)[None,:,None]
    return _skin(path[:,None,:]+np.asarray(radius).reshape(-1,1,1)*circle,color,surface)


def leviathan():
    stations = [0,.025,.07,.15,.26,.38,.52,.65,.77,.88,1.]
    widths = [.045,1.62,2.85,3.48,3.66,3.40,2.93,2.29,1.46,.77,.32]
    depths = [.05,1.10,1.92,2.50,2.85,2.85,2.53,2.04,1.41,.82,.38]
    def anatomy(u):
        return (np.interp(u,stations,widths), np.interp(u,stations,depths),
                .46*np.sin(u*4.2)-.25, -13.5+30.5*u)

    u = np.linspace(0,1,92)[:,None]
    a = np.arange(68)[None,:]*math.tau/68
    width,depth,spine,z = anatomy(u)
    side,top = np.sin(a),np.cos(a)
    pleats = .048*np.cos(a*38+u*5)*np.clip(-top,0,1)*np.exp(-((u-.27)/.24)**2)
    points = np.stack((width*side*(1+pleats),spine+depth*top*(1+pleats),
                       np.broadcast_to(z,pleats.shape)),axis=-1)
    belly = np.clip((-top+.20*np.sin(u*7)-.03)*2.1,0,1)[...,None]
    color = np.array((.13,.34,.40))*(1-belly)+np.array((.71,.78,.67))*belly
    parts = [_skin(points,color,21)]

    span = np.linspace(0,1,38)[:,None]
    angle = np.arange(26)[None,:]*math.tau/26
    def fin(side, base_x, base_z, base_y, length, sweep, chord, rise, fluke=False):
        width = chord*np.maximum(.009,(1-span)**.52)*(.68+.48*np.sin(span*3.15))
        edge = np.cos(angle)
        x = side*(base_x+length*span)+np.zeros_like(edge)
        y = base_y+rise*span**1.45+(1-span)*chord*.16*np.sin(angle)
        y = y+.33*(1-edge*edge)*np.sin(span*math.pi)
        blade = .18*np.sin(span*math.pi*(7 if fluke else 9))*np.maximum(edge,0)
        z = base_z+sweep*span**1.35+width*edge+blade
        ribs = (.5+.5*np.cos(span*math.pi*14+edge*1.4))**12
        border = np.clip((abs(edge)-.83)*5.,0.,1.)
        lit = np.clip(ribs*.40+border*.70+.07,0,1)[...,None]
        hue = np.array((.12,.31,.36))*(1-lit)+np.array((.48,.83,.75))*lit
        return _skin(np.stack((x,y,z),axis=-1),hue,22)

    for s in (-1,1):
        parts.append(fin(s,2.55,-4.35,-.65,9.9,7.8,2.55,-1.76))
        parts.append(fin(s,.15,15.6,-.44,5.8,4.25,1.85,.72,True))
        # The mouth sweeps back under the eye. A second line follows the brow.
        for brow in (False,True):
            t=np.linspace(.012,.34 if brow else .44,43)
            w,h,center,along=anatomy(t)
            theta=(1.29+.11*np.cos(t*17)) if brow else (1.78+.17*np.sin(t*10))
            path=np.column_stack((s*w*np.sin(theta)*1.018,center+h*np.cos(theta),along))
            parts.append(_tube(path,.025+.048*np.sin(np.linspace(0,math.pi,len(t))),
                               (.70,.92,.76) if brow else (.095,.20,.23),23 if brow else 21))
        # Long sensory barbels trail from the lower jaw in two shallow arcs.
        for j in range(2):
            u=np.linspace(0.,1.,41)
            path=np.column_stack((s*(2.45+(1.8+j*.86)*u+.65*np.sin(u*4.8)), 
                                  -.81-1.06*u-(1.1+.65*j)*np.sin(u*math.pi),
                                  -10.46+j*.67+u*(8.5+j*1.3)))
            parts.append(_tube(path,.021+.107*(1-u)**.66,(.42,.72,.66),22))
        # A dark almond eye, a raised gold iris and its bright pupil glint.
        w,h,mid,along=anatomy(.176)
        for offset,sizes,hue,surf in ((0.,(.17,.267,.53),(.027,.075,.083),25),
                                     (.14,(.11,.154,.177),(.88,.69,.32),24),
                                     (.223,(.05,.094,.065),(.029,.10,.10),25),
                                     (.26,(.035,.033,.042),(.86,1.,.93),23)):
            theta=np.linspace(.015,math.pi-.015,13)[:,None]
            phi=np.arange(24)[None,:]*math.tau/24
            px=s*(w+.015+offset)+sizes[0]*np.sin(theta)*np.cos(phi)
            py=mid+.25+sizes[1]*np.cos(theta)+np.zeros_like(phi)
            pz=along+sizes[2]*np.sin(theta)*np.sin(phi)
            parts.append(_skin(np.stack((px,py,pz),axis=-1),hue,surf))
        # Small pearl organs along each cheek read even at a distance.
        for i in range(8):
            t=.083+i*.035
            w,h,c,along=anatomy(t)
            theta=1.57+.10*math.sin(i*.67)
            start=(s*w*math.sin(theta)*1.012,c+h*math.cos(theta),along)
            end=(start[0]+s*.02,start[1]+.02,along+.13+i*.014)
            parts.append(_tube(np.linspace(start,end,4),.047+(i%3)*.019,(.63,1.,.84),23))

    # A swept dorsal keel grows from the back between the flippers and flukes.
    y=2.02+2.76*span+np.zeros_like(angle)
    x=.38*(1.-span+.01)*np.sin(angle)
    z=3.50+2.6*span+(1-span+.012)*1.8*np.cos(angle)
    parts.append(_skin(np.stack((x,y,z),axis=-1),(.23,.46,.46),22))
    return np.concatenate(parts)
