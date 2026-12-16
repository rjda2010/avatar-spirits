"""Shaped garments and boots attached to the existing bending rig."""
import math

import numpy as np
from engine.geometry import triangle


# These meshes are authored in standing body coordinates, including the offset
# from the ground to the shoulders. Rotate them about the animated pelvis.
FITTED = frozenset(('jacket','coat_tail','sash','wrap_lapels','neck','neck_wrap',
                    'craft_apron','mantle_air','mantle_earth','mantle_water','mantle_fire'))


def torso_transform(pose):
    """Match Pose.point's yaw, lean and roll to the instancing shader's rotation order."""
    cr,sr = math.cos(pose.root_roll), math.sin(pose.root_roll)
    cp,sp = math.cos(pose.root_pitch+pose.lean), math.sin(pose.root_pitch+pose.lean)
    ct,st = math.cos(pose.twist), math.sin(pose.twist)
    roll = math.asin(max(-1.,min(1.,sr*ct+cr*sp*st)))
    yaw = math.atan2(cp*st,cr*ct-sr*sp*st)
    pitch = math.atan2(cr*sp*ct-sr*st,cr*cp)
    offset = (1.35*sr*cp,1.35*(1.-cr*cp)+pose.bob,-1.35*sp)
    return offset,yaw,pitch,roll


MANTLE_MOTION = """
vec3 mantlePosition(vec3 p,float t) {
    float loose=smoothstep(.10,1.34,2.44-p.y);
    float wave=t*2.1+p.y*3.7;
    p.x+=loose*(.079*sin(wave)+.028*sin(wave*1.7+p.x*4.));
    p.z-=loose*(.16+.066*cos(wave+p.x*6.)+.041*sin(wave*1.4-p.x*9.));
    return p;
}
"""

MANTLE_DYE = """
vec3 mantleDye(vec3 cloth,vec3 p,float surface) {
    vec2 q=vec2(p.x,(p.y-2.02)*.94)/.19;
    float a=atan(q.y,q.x),r=length(q);
    float border=(1.-smoothstep(.0,.055,abs(r-.95)))+.66*(1.-smoothstep(.0,.043,abs(r-.82)));
    float mark;
    if(surface<26.5) {
        mark=abs(length(q*vec2(1.55,.94)+vec2(.19*sin(q.y*3.7),.02))-.51);
    } else if(surface<27.5) {
        mark=min(abs(q.y-.22*sin(q.x*5.7)-.17),abs(q.y-.18*sin(q.x*5.7)+.24));
    } else if(surface<28.5) {
        vec2 box=abs(q*mat2(.707,.707,-.707,.707));
        mark=min(abs(max(box.x,box.y)-.39),abs(max(box.x,box.y)-.17));
    } else {
        mark=abs(sin(a+r*8.4))*.38+max(0.,.11-r);
    }
    float emblem=max(border,(1.-smoothstep(.021,.083,mark))*(1.-smoothstep(.49,.62,r)));
    float weave=sin(p.x*680.)*sin(p.y*722.)*(1.-smoothstep(.7,3.,fwidth(p.y*722.)));
    float curve=abs(p.x)*.58+.03*cos(p.x*39.);
    float hem=abs(p.y-1.36-curve);
    float stitch=1.-smoothstep(.006,.013,abs(hem-.035));
    float filigree=1.-smoothstep(.007,.017,abs(p.y-1.58-curve-.042*sin(p.x*49.)));
    float trim=max(stitch,filigree*.68);
    return mix(cloth*(.95+.045*weave),vec3(.94,.77,.45),clamp(emblem+trim,0.,1.)*.92);
}
"""


def travel_mantle():
    """A shoulder cape with a shaped collar, woven border and scalloped hem."""
    def point(u,v):
        shoulder=min(v/.21,1.)
        angle=u*(1.76-.57*v)
        fold=math.cos(u*14.+v*1.9)*(.008+.032*v)
        width=.143+.349*math.sin(shoulder*math.pi/2)+v**2*.134+fold
        depth=.156+.137*math.sin(shoulder*math.pi/2)+v*.082+fold
        hem=.14*math.cos(angle*2.4)-.085*math.sin(angle*2.1)+.046*math.sin(9.*u)
        y=2.485-1.28*v-hem*v**2
        return math.sin(angle)*width,y,-math.cos(angle)*depth-.038-v*.083

    # Share the tangent frame across the cloth panels, including the gold piping.
    grid=np.array([[point(i/18-1,j/24) for j in range(25)] for i in range(37)])
    across,down=np.gradient(grid,axis=(0,1))
    normals=np.cross(across,down)
    normals/=np.maximum(1.e-8,np.linalg.norm(normals,axis=-1,keepdims=True))
    surface=np.concatenate((grid,normals),axis=-1)
    panels=np.stack([surface[:-1,:-1],surface[1:,:-1],surface[1:,1:],surface[:-1,1:]],axis=2)
    mesh=np.zeros((36,24,6,10),dtype='f4')
    mesh[:,:,:,:6]=panels[:,:,[0,1,2,0,2,3]]
    mesh[:,:,:,6:9]=1.
    mesh[:,[1,21,23],:,6:9]=(1.55,1.27,.85)
    mesh[[0,-1],:,:,6:9]=(1.55,1.27,.85)
    return mesh.reshape(-1,10)


def silkwing_mesh():
    """A curved sail with alternating cloth panels and a dark bound edge."""
    rows=[]
    spans,chords=40,13
    def point(u,v):
        edge=abs(u)
        leading=1.58-2.39*edge**.88
        trailing=-1.54-.47*edge+.15*math.sin(edge*math.tau*2)
        height=.43*math.sin(math.pi*v)*(1.-.65*edge)-.35*edge**2+.09*math.sin(u*math.pi*7)*v**3
        return 3.22*u,height,leading+(trailing-leading)*v
    for ix in range(spans):
        a,b=ix*2/spans-1,(ix+1)*2/spans-1
        u=(a+b)*.5
        for j in range(chords):
            c,d=j/chords,(j+1)/chords
            seam=j in (0,chords-1) or ix in (0,spans-1)
            if seam:
                color=(.44,.55,.52)
            elif abs(u)<.10 or .57<abs(u)<.72:
                color=(.49,.68,.64)
            else:
                brightness=.89+.11*math.sin(ix*1.4)**2
                color=(brightness,brightness*.95,brightness*.85)
            p,q,r,s=point(a,c),point(b,c),point(b,d),point(a,d)
            triangle(rows,p,q,r,color)
            triangle(rows,p,r,s,color)
    sail=np.array(rows,dtype='f4')
    sail[:,9]=18.
    return sail


def garment(profile, folds, surface=5):
    """Sweep an elliptical cloth profile with seam and fold detail."""
    sides = 32
    points = []
    colors = []
    for y, radius_x, radius_z, center_z in profile:
        for index in range(sides):
            angle = index*math.tau/sides
            wave = math.sin(angle*folds+y*3.5)*.034 + math.cos(angle*3-y*7.1)*.015
            scale = 1+wave
            points.append((radius_x*math.cos(angle)*scale,y,center_z+radius_z*math.sin(angle)*scale))
            crease = .94+.05*math.sin(angle*folds+y*4.)
            colors.append((crease,crease,crease))
    faces = []
    for row in range(len(profile)-1):
        for i in range(sides):
            a = row*sides+i
            b = row*sides+(i+1)%sides
            faces.extend(((a,b+sides,b),(a,a+sides,b+sides)))
    vertices = np.array(points,dtype='f4')
    faces = np.array(faces)
    triangles = vertices[faces]
    normals = np.cross(triangles[:,1]-triangles[:,0],triangles[:,2]-triangles[:,0])
    smooth = np.zeros_like(vertices)
    for i in range(3):
        np.add.at(smooth,faces[:,i],normals)
    smooth /= np.maximum(1.e-6,np.linalg.norm(smooth,axis=1,keepdims=True))
    mesh = np.column_stack((vertices,smooth,colors,np.full(len(vertices),surface)))
    return mesh[faces.reshape(-1)].astype('f4')


def garments():
    mantle=travel_mantle()
    versions={}
    for i,element in enumerate(('fire','water','earth','air')):
        cloth=mantle.copy()
        cloth[:,9]=26.+i
        versions['mantle_'+element]=cloth
    return {
        **versions,
        'neck_wrap': garment([(2.327,.209,.164,.008),(2.354,.196,.175,.012),
                              (2.380,.172,.154,.010),(2.405,.178,.153,.004),
                              (2.454,.150,.135,.004),(2.482,.135,.126,.0)],6),
        'craft_apron': apron(),
        'wrap_lapels': wrap_lapels(),
        'paper_lantern': garment([(-1.,.51,.51,0.),(-.88,.69,.69,0.),(-.61,.86,.86,0.),
                                  (-.36,.96,.96,0.),(.0,1.,1.,0.),(.36,.96,.96,0.),
                                  (.61,.86,.86,0.),(.88,.69,.69,0.),(1.,.51,.51,0.)],8,37),
        'neck': garment([(2.355,.143,.128,-.013),(2.410,.125,.133,-.017),
                         (2.465,.112,.139,-.023),(2.529,.120,.145,-.034),
                         (2.574,.133,.149,-.031),(2.616,.139,.140,-.017)],2,6),
        'harbor_bell': garment([(-.99,.91,.91,0.),(-.96,1.,1.,0.),(-.89,.99,.99,0.),
                                (-.82,.87,.87,0.),(-.73,.90,.90,0.),(-.67,.83,.83,0.),
                                (-.38,.70,.70,0.),(.20,.55,.55,0.),(.53,.51,.51,0.),
                                (.60,.55,.55,0.),(.68,.49,.49,0.),(.78,.41,.41,0.),
                                (.92,.19,.19,0.),(1.,.09,.09,0.)],0,7),
        'jacket': garment([
            (1.25,.34,.23,.01),(1.37,.36,.24,.01),(1.53,.30,.22,.01),
            (1.65,.295,.215,.02),(1.80,.31,.235,.033),(1.96,.36,.23,.025),
            (2.13,.408,.22,.02),(2.24,.435,.185,.007),
            (2.32,.32,.15,.0),(2.40,.137,.13,.004),(2.435,.125,.12,.004),
        ],7),
        'coat_tail': garment([
            (.96,.425,.30,.016),(1.01,.425,.31,.008),(1.18,.41,.30,0.),
            (1.35,.355,.25,0.),(1.52,.31,.227,0.),(1.63,.285,.218,0.),
        ],9),
        'sash': garment([
            (1.51,.326,.248,.012),(1.54,.328,.251,.012),(1.62,.321,.247,.012),
            (1.675,.316,.242,.012),
        ],4),
        'sleeve': garment([
            (-1.16,.69,.69,0.),(-1.05,.88,.88,0.),(-.71,1.02,.99,0.),(-.25,1.10,1.025,0.),
            (.22,1.07,1.0,0.),(.71,.96,.90,0.),(1.09,.83,.81,0.),(1.15,.63,.63,0.),
        ],5),
        'boot': garment([
            (-1.,0.,0.,.15),(-.96,.86,.83,.20),(-.83,.96,1.,.17),(-.45,1.,.99,.13),
            (-.12,.91,.80,.02),(.25,.82,.63,-.15),(.80,.80,.58,-.19),(1.,.78,.59,-.18),
        ],4,14),
        'veil': garment([
            (-1.,.03,.02,.12),(-.84,.19,.16,.055),(-.52,.46,.32,-.07),(-.05,.60,.44,0.),
            (.24,.86,.56,.03),(.57,1.05,.60,.06),(.75,.72,.48,0.),(.91,.29,.22,0.),
        ],7,15),
        'spirit_mask': garment([
            (-1.,.07,.05,.31),(-.77,.39,.28,.16),(-.43,.53,.46,.12),(-.1,.63,.63,.07),
            (.24,.77,.70,.06),(.53,.74,.66,.03),(.83,.53,.46,.01),(1.,.18,.14,0.),
        ],5,4),
    }


def apron():
    rows=[]
    profile=((.92,.295,.27),(1.06,.337,.291),(1.40,.312,.258),(1.62,.27,.257),
             (1.92,.197,.266),(2.12,.171,.257),(2.155,.147,.238))
    for (low,w1,d1),(high,w2,d2) in zip(profile,profile[1:]):
        for i in range(16):
            def point(index,y,width,depth):
                u=index/8.-1.
                return u*width,y,depth-.062*u*u+.006*math.cos(u*10.)
            a,b=point(i,low,w1,d1),point(i+1,low,w1,d1)
            c,d=point(i+1,high,w2,d2),point(i,high,w2,d2)
            color=(1.30,1.23,1.1) if i in (0,15) or low==.92 else (1.,1.,1.)
            triangle(rows,a,b,c,color);triangle(rows,a,c,d,color)
    mesh=np.array(rows,dtype='f4');mesh[:,9]=14.
    return mesh


def wrap_lapels():
    """Two crossing bias-cut panels following the curved front of the jacket."""
    rows=[]
    for side in (-1,1):
        def at(t,u):
            if side<0:
                x=.128-.409*t
                y=2.418-.802*t
            else:
                x=-.130+.235*t
                y=2.418-.328*t
            depth=np.interp(y,[1.61,1.79,1.98,2.14,2.27,2.42],[.242,.264,.268,.251,.206,.126])
            width=.042+.011*math.sin(math.pi*t)
            x+=u*width
            depth*=math.sqrt(max(.10,1.-(x/.435)**2))
            return x,y,depth+.019+(side<0)*.009+.006*(1.-u*u)
        for j in range(25):
            for k in range(8):
                a,b,c,d=at(j/25,k/4-1),at(j/25,(k+1)/4-1),at((j+1)/25,(k+1)/4-1),at((j+1)/25,k/4-1)
                shade=(1.25,1.11,.83) if k in (0,7) else ((.45,.50,.49) if k in (1,6) else (.72,.76,.71))
                triangle(rows,a,c,b,shade);triangle(rows,a,d,c,shade)
    mesh=np.asarray(rows,dtype='f4');mesh[:,9]=5.
    return mesh
