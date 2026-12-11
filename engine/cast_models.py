"""Personal sculpting, braided and swept hair, and the witnesses' work clothes."""
import math
import numpy as np
from engine.geometry import sphere, transformed


# The witnesses keep their story ids: 'sena' is Reijer, 'taro' is Naoufal and
# 'orin' is Ruben. (skin, hair, robe, trim)
COLOURS = {
    'sena': ((.80,.60,.49),(.80,.64,.38),(.12,.29,.33),(.78,.70,.47)),     # Reijer: fair, flat blond hair
    'taro': ((.64,.43,.30),(.115,.080,.062),(.25,.37,.255),(.79,.49,.18)),  # Naoufal: dark curls, goatee
    'orin': ((.75,.55,.42),(.64,.42,.25),(.38,.48,.405),(.82,.77,.57)),     # Ruben: ginger-blond waves, goatee
}
FACES=('sena','taro','orin','water','fire','earth','air')
GOATEE={'taro':(1.,1.,1.),'orin':(.84,.76,.70)}

# The scans share a grid. Four measured vertical landmarks align eye sockets,
# nostrils, lips and chin independently on each sculpt.
FACE_DYE="""
uniform sampler2D face_atlas;
const vec4 face_rows[7]=vec4[7](vec4(.382,.622,.739,.943),vec4(.374,.612,.716,.954),
 vec4(.381,.575,.706,.957),vec4(.414,.631,.750,.956),vec4(.397,.624,.739,.939),
 vec4(.374,.612,.716,.954),vec4(.382,.622,.739,.943));
vec3 paintedFace(vec3 fallback,vec3 p,float surface,float time) {
 int i=clamp(int(surface-30.+.5),0,6);
 vec4 anchors=face_rows[i];
 float u=.505+p.x*2.11;
 float y=p.y;
 float v;
 if(y>.097)v=mix(anchors.x,.025,clamp((y-.097)/.190,0.,1.));
 else if(y>-.012)v=mix(anchors.x,anchors.y,(.097-y)/.109);
 else if(y>-.064)v=mix(anchors.y,anchors.z,(-.012-y)/.052);
 else v=mix(anchors.z,anchors.w,clamp((-.064-y)/.102,0.,1.));
 vec2 tile=vec2(float(i%4),float(i/4));
 float mask=smoothstep(.035,.137,p.z)*(1.-smoothstep(.151,.185,abs(p.x)))
           *smoothstep(-.196,-.155,y)*(1.-smoothstep(.241,.302,y));
 vec3 paint=texture(face_atlas,(tile+clamp(vec2(u,v),.006,.994))/vec2(4.,2.)).rgb;
 float blink=1.-smoothstep(.020,.087,abs(mod(time+.62*float(i)+.28,4.7)-.12));
 vec2 iris=vec2((abs(p.x)-.073)/.040,(y-.097)/.017);
 float lid=blink*(1.-smoothstep(.74,1.16,length(iris)));
 vec3 skin=texture(face_atlas,(tile+vec2(u,anchors.x-.067))/vec2(4.,2.)).rgb;
 paint=mix(paint,skin*(1.-.36*exp(-iris.y*iris.y*49.)),lid);
 return mix(fallback,paint*1.13,mask);
}
"""


def strand(points, radii, color=(1.,1.,1.), sides=7, material=13.):
    """Sweep an elliptical lock or cord along a three-dimensional curve."""
    path=np.asarray(points,dtype=float)
    tangent=np.gradient(path,axis=0)
    tangent/=np.maximum(np.linalg.norm(tangent,axis=1,keepdims=True),1.e-8)
    ref=np.array([1.,0.,0.]) if abs(tangent[0,0])<.86 else np.array([0.,0.,1.])
    a=np.cross(tangent,np.broadcast_to(ref,tangent.shape))
    a/=np.maximum(np.linalg.norm(a,axis=1,keepdims=True),1.e-8)
    b=np.cross(tangent,a)
    angle=np.arange(sides)*math.tau/sides
    normals=a[:,None,:]*np.cos(angle)[None,:,None]+b[:,None,:]*np.sin(angle)[None,:,None]
    points=path[:,None,:]+normals*np.asarray(radii)[:,None,None]
    rows=np.zeros((len(path),sides,10),dtype='f4')
    rows[:,:,:3]=points
    rows[:,:,3:6]=normals
    rows[:,:,6:9]=np.array(color)[None,None,:]*(.94+.06*np.cos(angle*3))[None,:,None]
    rows[:,:,9]=material
    ix=np.arange((len(path)-1)*sides).reshape(-1,sides)
    nx=np.roll(ix,-1,axis=1)
    faces=np.stack((ix,nx,ix+sides,nx,nx+sides,ix+sides),axis=-1)
    return rows.reshape(-1,10)[faces.ravel()]


def sweep(start,control,end,thick,color):
    t=np.linspace(0,1,12)[:,None]
    p=(1-t)**2*np.array(start)+2*t*(1-t)*np.array(control)+t**2*np.array(end)
    return strand(p,thick*(.12+.88*np.sin(np.linspace(.21,math.pi,12))**.65),color)


def braid(start,end,width,colors):
    t=np.linspace(0,1,38)
    root=np.asarray(start);tip=np.asarray(end)
    spine=(1.-t[:,None])*root+t[:,None]*tip
    result=[]
    for i,col in enumerate(colors):
        a=t*math.tau*2.15+i*math.tau/3
        radius=width*(1.-.63*t)
        curve=spine+np.column_stack((np.cos(a)*radius,.1*np.sin(a)*radius,np.sin(a)*radius))
        result.append(strand(curve,radius*.92,col))
    return result


def haircut_mesh(style,cap):
    rng=np.random.default_rng(73)
    pieces=[cap.copy()]
    light=(1.15,1.14,1.12)
    if style=='plaits':
        for i in range(16):
            q=(i+.5)/16
            side=-1 if i%2 else 1
            pieces.append(sweep((-.021+q*.035,.361,.043+q*.10),
                                (side*(.27+.035*q),.403-.045*q,.174-q*.045),
                                (side*.158,.115-q*.086,-.130),.049,light))
        for side in (-1,1):
            pieces+=braid((side*.167,.228,-.081),(side*.264,-.43,.120),.056,(light,(.76,.79,.86),(1.,1.,1.)))
    elif style=='sena':
        # Reijer: short, straight hair lying flat, parted at the side and combed across.
        for j in range(26):
            u=j/25
            x=-.17+u*.36
            shade=(1.06+.14*math.sin(j*2.7),)*3
            pieces.append(sweep((-.055+.02*math.sin(j),.395-.02*abs(u-.3),-.10+.20*u*0),
                                (x*.9,.43-.06*abs(u-.5),.10),
                                (x*1.02,.262-.05*abs(u-.5)**2,.180-.07*abs(u-.5)),.040,shade))
        for j in range(18):
            u=j/17
            a=-1.45+u*2.9
            pieces.append(sweep((.0,.40,-.02),(math.sin(a)*.21,.37,math.cos(a)*.05-.10),
                                (math.sin(a)*.19,.20,-.17+.05*abs(math.sin(a))),.045,(1.,1.,1.)))
    elif style=='orin':
        # Ruben: loose waves and curls, bigger and softer than tight curls.
        curl=sphere(10,7)
        curl[:,9]=13.
        wavy=np.random.default_rng(91)
        for row,count in enumerate((26,25,22,18,12,6,2)):
            angle=1.64-row*.255
            for j in range(count):
                a=(j+.45*row)*math.tau/count+wavy.uniform(-.08,.08)
                wiggle=wavy.uniform(-.018,.018)
                x=(.196+wiggle)*math.sin(a)*math.sin(angle)
                z=-.012+.189*math.cos(a)*math.sin(angle)
                y=.214+.150*math.cos(angle)+.040*math.cos(a)*math.sin(angle)+wavy.uniform(-.01,.01)
                size=wavy.uniform(.036,.056)
                shade=wavy.uniform(.74,1.24)
                pieces.append(transformed(curl,(x,y,z),(size,size*.86,size*1.05),[shade]*3,a))
        for j in range(7):
            # A few loose waves fall onto the forehead.
            x=-.11+j*.036
            pieces.append(sweep((x,.36,.13),(x+.04*math.sin(j*1.9),.32,.205),(x+.025,.258+.012*math.sin(j*2.3),.192),.024,(1.1,)*3))
    elif style in ('taro','crop'):
        curl=sphere(10,7)
        curl[:,9]=13.
        for row,count in enumerate((24,23,20,16,9,4)):
            angle=1.62-row*.29
            for j in range(count):
                a=(j+.38*row)*math.tau/count
                wiggle=rng.uniform(-.012,.012)
                x=(.193+wiggle)*math.sin(a)*math.sin(angle)
                z=-.014+.187*math.cos(a)*math.sin(angle)
                y=.213+.146*math.cos(angle)+.042*math.cos(a)*math.sin(angle)
                size=rng.uniform(.038,.059)
                shade=rng.uniform(.83,1.20)
                pieces.append(transformed(curl,(x,y,z),(size,size*.92,size),[shade]*3))
    else:
        for j in range(21):
            u=j/20
            x=(u-.5)*.38
            end=(-.20+u*.27,.16+u*.09,-.191)
            pieces.append(sweep((x,.258+.066*math.sin(u*math.pi),.165-.065*abs(u-.5)),
                                (x+.073,.50-.045*abs(u-.5),.06),end,.047,(1.+.19*math.sin(j*2.3),)*3))
        if style=='knot':
            bun=sphere(18,12);bun[:,9]=13.
            pieces.append(transformed(bun,(.014,.400,-.117),(.122,.132,.129),light))
            pieces+=braid((0,.38,-.12),(.092,-.28,-.29),.046,(light,(.85,.83,.77),(1.,1.,1.)))
    if style in GOATEE:
        pieces+=goatee(GOATEE[style])
    return np.concatenate(pieces).astype('f4')


def goatee(tone):
    """Moustache joined around the mouth to a short chin beard."""
    rng=np.random.default_rng(17)
    pieces=[]
    for j in range(13):
        # Moustache: short hairs on the upper lip, angled down and outwards.
        u=(j-6)/6
        x=u*.054
        pieces.append(sweep((x,-.031,.204-.03*u*u),(x*1.10,-.039,.209-.03*u*u),(x*1.18,-.049,.202-.035*u*u),.0075,tone))
    for j in range(15):
        # A short, rounded chin beard (the painted face carries the rest).
        u=(j-7)/7
        x=u*.038+rng.uniform(-.003,.003)
        length=.040+.016*(1-u*u)
        pieces.append(sweep((x,-.104,.203-.02*u*u),(x*1.04,-.104-length*.55,.207-.02*u*u),
                            (x*.85,-.104-length,.192-.03*u*u),.0095,tone))
    return pieces


def face_mesh(base,who):
    eye=sphere(20,12)
    eyes=[transformed(eye,(s*.073,.097,.168),(.038,.023,.031),(1.,1.,1.)) for s in (-1,1)]
    mesh=np.concatenate((base,*eyes))
    x,y,z=mesh[:,:3].copy().T
    def patch(cx,cy,wx,wy):
        return np.exp(-((x-cx)/wx)**2-((y-cy)/wy)**2)*np.clip((z-.06)*12.,0.,1.)
    def tint(mask,col):
        mesh[:,6:9]*=1.+mask[:,None]*(np.asarray(col)-1.)
    lower=np.exp(-((y+.13)/.14)**2)
    # Reijer, Naoufal and Ruben wear the jaw of the scan their face comes from.
    width={'sena':-.06,'taro':.09,'orin':.17,'earth':.09,'air':-.06,'water':-.033,'fire':.03}[who]
    mesh[:,0]*=1.+lower*width
    mesh[:,2]+=patch(0,.008,.038,.048)*(.017 if who=='fire' else -.006)
    # Pigment follows the lip contours and cheeks of the sculpt.
    tint(patch(0,-.064,.059,.017),(.88,.61,.64))
    for s in (-1,1):
        tint(patch(s*.113,.035,.064,.031),(.99,.88,.84))
        tint(patch(s*.079,.119,.051,.016),(.85,.78,.76))
        brow_y=.155-.19*(np.abs(x)-.061)-.50*(np.abs(x)-.061)**2
        strength=np.exp(-((x-s*.082)/.050)**4-((y-brow_y)/.009)**2)*np.clip((z-.10)*13.,0.,1.)
        # Blond (Reijer) and ginger (Ruben) brows stay light.
        tint(strength,{'sena':(.86,.78,.66),'orin':(.80,.66,.54)}.get(who,(.36,.34,.32)))
    mesh[:,9]=30.+FACES.index(who)
    return mesh


def portrait_meshes(head,cap):
    meshes={'face_'+k:face_mesh(head,k) for k in FACES}
    for style in ('sena','taro','orin','knot','crop','plaits','sweep'):
        meshes['locks_'+style]=haircut_mesh(style,cap)
    return meshes


def details(part,who,el,trim):
    brass=(.73,.51,.255);bone=(.86,.79,.63)
    if who=='sena':
        for i in range(3):
            part('sphere',(i-1)*.104,2.286+.038*abs(i-1),.214,(.048,.080,.024),bone,roll=(i-1)*.26)
        part('cylinder',-.27,2.25,.166,(.042,.021,.042),brass,-5)
    elif who=='taro':
        part('neck_wrap',0,.018,0,(1.10,1.,1.11),(.69,.46,.219))
        for side in (-1,1):
            part('sphere',side*.09,2.962,.195,(.077,.067,.021),(.31,.225,.105),-5)
            part('sphere',side*.09,2.963,.213,(.059,.052,.014),(.195,.36,.34),-5)
            part('ring',side*.09,2.963,.230,(.064,.056,.048),brass,-5)
            part('sphere',side*.09-.015,2.978,.228,(.028,.005,.002),(.57,.72,.66),roll=-.28)
        part('cube',0,2.964,.211,(.033,.009,.008),brass,-5)
        part('craft_apron',0,0,0,(1.,1.,1.),(.39,.225,.12))
        for side in (-1,1):
            part('sleeve',side*.18,2.254,.190,(.029,.147,.021),(.36,.20,.105),roll=-side*.30)
            part('sphere',side*.153,2.146,.250,(.018,.018,.010),brass,-5)
    elif who=='orin':
        part('neck_wrap',0,0,0,(1.,1.,1.),bone)
        part('sleeve',.21,2.045,.226,(.082,.315,.025),bone,roll=.27)
        for i in range(3):
            part('cylinder',-.16+.047*i,2.118+.021*(i%2),.223,(.016,.095-i*.01,.018),brass,-5)
    elif el=='air':
        part('neck_wrap',0,0,0,(1.,1.,1.),(.83,.76,.57))
        part('sleeve',.235,2.095,.211,(.066,.278,.030),(.77,.69,.49),roll=.34)
        part('ring',-.188,2.744,.012,(.031,.041,.035),brass,-5)
    elif el=='fire':
        for i in range(3):
            part('sleeve',-.223+i*.045,2.172+i*.024,.238,(.011,.081,.012),brass,-5,roll=-.75)
    elif el=='water':
        part('neck_wrap',0,0,0,(1.,1.,1.),(.56,.65,.64))
        part('sphere',0,2.226,.253,(.064,.086,.023),(.36,.63,.64),-5)
    else:
        for i in range(3):
            part('cube',.27,2.19-i*.071,.167,(.101,.030,.035),trim,-5,roll=-.14)
