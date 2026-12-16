"""Real-time sea, basalt ruins, spirit tethers and choreographed flight cameras."""
import math
import random

import moderngl
import numpy as np
from PIL import Image

from config import ELEMENTS, ROOT
from engine.camera import Camera, look_at, perspective
from engine.moonwake_shaders import OBJECT_FRAG, OBJECT_VERT, POST, SEA
from engine.shaders import QUADVERT
from world.moonwake import BREACH_TIME, INTRO_TIME, PEARLS, SPIRES, SQUALLS, squall_center


JADE = (.28,.91,.80)
AMBER = (1.,.65,.28)
BRONZE = (.67,.46,.24)
STONE = (.36,.40,.46)
WHITE = (1.,1.,1.)

RIBBON_VERT = """#version 330
in vec3 p,hue; in float edge,alpha; uniform mat4 vp;
out vec3 tint; out float band,fade;
void main(){gl_Position=vp*vec4(p,1.);tint=hue;band=edge;fade=alpha;}"""
RIBBON_FRAG = """#version 330
in vec3 tint;in float band,fade;out vec4 frag;
void main(){float k=1.-abs(band);frag=vec4(tint*(.48+2.6*k*k*k),fade*k);}"""
SPARK_VERT = """#version 330
in vec3 p,hue;in float size,alpha;uniform mat4 vp;uniform float focal;
out vec3 tint;out float fade;
void main(){gl_Position=vp*vec4(p,1.);gl_PointSize=clamp(size*focal/max(gl_Position.w,.1),1.,90.);tint=hue;fade=alpha;}"""
SPARK_FRAG = """#version 330
in vec3 tint;in float fade;out vec4 frag;
void main(){vec2 q=abs(gl_PointCoord*2.-1.);float r=dot(q,q);
float a=exp(-r*5.)*.36+exp(-r*40.)+.65*(exp(-q.x*32.-q.y*4.)+exp(-q.y*32.-q.x*4.));
frag=vec4(tint*2.5,a*fade*(1.-smoothstep(.72,1.,r)));}"""


def smooth(value):
    v = min(1.,max(0.,value))
    return v*v*(3.-2.*v)


class MoonwakeScene:
    CHASE_DISTANCE = 14.

    def __init__(self, renderer):
        self.base = renderer
        ctx = self.ctx = renderer.ctx
        self.camera = Camera()
        self.reset_look()
        quad = ctx.buffer(np.array((-1,-1,1,-1,-1,1,1,1),dtype='f4').tobytes())
        self.sea = ctx.program(vertex_shader=QUADVERT,fragment_shader=SEA)
        self.sea_vao = ctx.vertex_array(self.sea,[(quad,'2f','pos')])
        self.post = ctx.program(vertex_shader=QUADVERT,fragment_shader=POST)
        self.post_vao = ctx.vertex_array(self.post,[(quad,'2f','pos')])
        self.objects = ctx.program(vertex_shader=OBJECT_VERT,fragment_shader=OBJECT_FRAG)
        self.ribbons = ctx.program(vertex_shader=RIBBON_VERT,fragment_shader=RIBBON_FRAG)
        self.sparks = ctx.program(vertex_shader=SPARK_VERT,fragment_shader=SPARK_FRAG)
        self.ribbon_vbo = ctx.buffer(reserve=400_000,dynamic=True)
        self.spark_vbo = ctx.buffer(reserve=120_000,dynamic=True)
        self.ribbon_vao = ctx.vertex_array(self.ribbons,[(self.ribbon_vbo,'3f 3f 1f 1f','p','hue','edge','alpha')])
        self.spark_vao = ctx.vertex_array(self.sparks,[(self.spark_vbo,'3f 3f 1f 1f','p','hue','size','alpha')])
        with Image.open(ROOT/'assets'/'textures'/'moonwake_horizon.png') as source:
            background=source.convert('RGB')
        self.plate=ctx.texture(background.size,3,background.tobytes())
        self.plate.repeat_x=self.plate.repeat_y=False
        self.plate.build_mipmaps()
        self.sea['horizon']=0
        self.sea['mirrored']=6
        size=(renderer.w//2,renderer.h//2)
        self.mirror=ctx.texture(size,4,dtype='f2')
        self.mirror.repeat_x=self.mirror.repeat_y=False
        self.mirror.filter=(moderngl.LINEAR,moderngl.LINEAR)
        self.mirror_fbo=ctx.framebuffer([self.mirror],ctx.depth_renderbuffer(size))
        self.objects['stone']=4
        self.objects['rock_normal']=5
        self.objects['skin_map']=13
        self.objects['face_atlas']=14
        self.object_maps=[(tex,unit) for tex,unit in renderer.material_textures if unit in (4,5,13,14)]
        self.mesh_vaos={}
        self.rays=[]
        self.dust=[]
        self.islands=self.build_islands()
        self.foam_rng=np.random.default_rng(34).random((130,4))

    def reset_look(self):
        self.camera.yaw = self.camera.pitch = 0.
        self.camera.distance = self.CHASE_DISTANCE

    def settle_look(self, dt, seconds_since_input):
        # Keep the pilot in shot and ease the view back to the course after a glance.
        camera = self.camera
        yaw = (camera.yaw + math.pi) % math.tau - math.pi
        camera.yaw = max(-1.2, min(1.2, yaw))
        camera.pitch = max(-.34, min(.49, camera.pitch))
        if seconds_since_input > .9:
            decay = math.exp(-3.2 * dt)
            camera.yaw *= decay
            camera.pitch *= decay

    def build_islands(self):
        """Hexagonal tide stacks. Their bases and crests vary by shore and depth."""
        rng=random.Random(827)
        groups=[]
        for side in (-1,1):
            for index,d in enumerate(range(-55,1240,52)):
                deep=rng.random()<.42
                x=side*rng.uniform(135 if deep else 66,245 if deep else 112)
                z=-d+rng.uniform(-11,11)
                height=rng.uniform(9,26)*(1.35 if deep else 1.)
                width=rng.uniform(1.45,2.40)
                parts=[]
                for q in range(-5,6):
                    for r in range(-3,4):
                        dx,dz=q*1.51,r*1.743+(q%2)*.87
                        distance=math.hypot(dx*.14,dz*.20)
                        if distance>1.04:continue
                        fault=.65+.38*math.sin(q*.49+index*.73)+.16*math.cos(r*.74-q*.51)
                        h=max(.7,height*max(.04,1.-distance**2)**.38*fault+rng.uniform(-1.3,1.3))
                        px,pz=x+dx*width,z+dz*width
                        tone=rng.uniform(.79,1.08)
                        parts.append(('basalt',(px,h*.5-.40,pz),(width,h*.5+.41,width),
                                      tuple(c*tone for c in STONE),.015*rng.random(),-2))
                        if h>6 and rng.random()<.09:
                            s=rng.uniform(.8,1.6)
                            parts.append(('shore_pine',(px,h,pz),(s,s*1.35,s),WHITE,rng.random()*6))
                for _ in range(6):
                    off=rng.uniform(-15,15)
                    parts.append(('sea_crag',(x+off,.4,z+rng.uniform(-10,10)),
                                  (rng.uniform(3,7),rng.uniform(1.5,3.6),rng.uniform(3,6)),STONE,rng.random()*6,-2))
                if (side<0 and index%8==2) or (side>0 and index%9==6):
                    span=rng.uniform(8.,12.)
                    for arch in (-1,1):
                        px=x+arch*span
                        parts.append(('tide_arch',(px,height+1.,z),(span,span*1.22,1.15),STONE,0.,-2))
                    for pier in (-2,0,2):
                        parts.append(('basalt',(x+pier*span,height*.5,z),(2.,height*.52,1.90),STONE,0.,-2))
                groups.append((d,parts))
        return groups

    def prepare(self, flight, t):
        """Compose the shot before projecting world-space prompts into the HUD."""
        select=flight is None
        d=0. if select else flight.distance
        x=0. if select else flight.x
        y=14. if select else flight.y
        catalog_eye=np.array((-1.4+math.sin(t*.13)*1.35,22.3,37.))
        catalog_look=np.array((.4,21.5,-34.))
        eye=np.array((x*.95,y+6.5,-d+13.8))
        look=np.array((x*.82,y+4.9,-d-32.))
        fov=55.
        roll=0.
        if select or flight.phase=='intro':
            follow=0. if select else smooth((flight.age-2.2)/(INTRO_TIME-2.2))
            eye=catalog_eye*(1.-follow)+eye*follow
            look=catalog_look*(1.-follow)+look*follow
            fov=45.+10.*follow
        elif flight.phase in ('breach','complete'):
            u=min(1.,flight.age/BREACH_TIME) if flight.phase=='breach' else 1.
            cut=smooth(u*3.5)
            eye=eye*(1.-cut)+np.array((-22.+4.*u,15.+5.*u,-d+29.))*cut
            look=look*(1.-cut)+np.array((4.,23.+7.*math.sin(u*math.pi),-d-27.))*cut
            fov=55.-8.*cut
        else:
            if self.camera.motion:
                roll=flight.vx*.0017
                fov+=max(0.,flight.speed-18.)*.35
                knock=max(0.,1.-(flight.time-flight.hurt_at)*2.6)
                eye[0]+=.16*knock*math.sin(t*49.)
            pivot=np.array((x,y+2.,-d))
            yaw,pitch=self.camera.yaw,self.camera.pitch
            cy,sy=math.cos(yaw),math.sin(yaw)
            cp,sp=math.cos(pitch),math.sin(pitch)
            yaw_rotation=np.array(((cy,0,sy),(0,1,0),(-sy,0,cy)))
            pitch_rotation=np.array(((1,0,0),(0,cp,sp),(0,-sp,cp)))
            rotation=yaw_rotation@pitch_rotation
            eye=pivot+rotation@(eye-pivot)*(self.camera.distance/self.CHASE_DISTANCE)
            look=pivot+rotation@(look-pivot)
        self.camera.eye=eye
        self.camera.target=look
        tilt=np.eye(4,dtype='f4')
        tilt[0,:2]=(math.cos(roll),-math.sin(roll))
        tilt[1,:2]=(math.sin(roll), math.cos(roll))
        self.camera.vp=perspective(math.radians(fov),self.base.w/self.base.h,.20,1400.)@tilt@look_at(eye,look)
        self.focal=self.base.rh/(2*math.tan(math.radians(fov/2)))

    def animal_pose(self, flight, t):
        hero=np.array((13.+math.sin(t*.18)*1.6,24.+1.45*math.sin(t*.52),-33.+2.*math.cos(t*.29)))
        if flight is None:
            return hero,1.97+math.sin(t*.21)*.10,.065*math.cos(t*.5),-.10
        d=flight.distance
        fly=np.array((flight.x*.54+13.*math.cos(t*.155),flight.y+8.+2.5*math.sin(t*.66),-d-53.-4.*math.sin(t*.28)))
        yaw=.63*math.sin(t*.155)+.15
        pitch=.10*math.cos(t*.66)
        roll=.20*math.sin(t*.34)
        if flight.phase=='intro':
            m=smooth((flight.age-2.0)/(INTRO_TIME-2.))
            return hero*(1-m)+fly*m,1.97*(1-m)+yaw*m,pitch,roll
        if flight.phase in ('breach','complete'):
            u=min(1.,flight.age/BREACH_TIME) if flight.phase=='breach' else 1.
            launch=smooth(u*3.)
            lift=math.sin(math.pi*u)
            breach=np.array((20.-35.*u,22.+20.*lift,-d-24.-15.*u))
            return fly*(1-launch)+breach*launch,yaw*(1-launch)+(1.58+.45*u)*launch, pitch*(1-launch)+(.60-1.10*u)*launch, -.47*lift
        return fly,yaw,pitch,roll

    def ribbon(self,path,width,color,alpha=1.):
        path=np.asarray(path)
        side=np.cross(np.gradient(path,axis=0), self.camera.eye-path)
        side/=np.maximum(1.e-5,np.linalg.norm(side,axis=1,keepdims=True))
        u=np.linspace(0.,1.,len(path))[:,None]
        taper=np.minimum(1.,np.minimum(u*10+.035,(1.-u)*10+.035))
        offset=side*width*taper
        hue=np.broadcast_to(color,path.shape)
        edge=np.ones_like(u)
        a=np.hstack((path-offset,hue,-edge,alpha*taper))
        b=np.hstack((path+offset,hue,edge,alpha*taper))
        self.rays.append(np.stack((a[:-1],b[:-1],b[1:],a[:-1],b[1:],a[1:]),axis=1).reshape(-1,8))

    def spark(self,pos,color,size,alpha=1.):
        self.dust.append((*pos,*color,size,alpha))

    def tower(self,index,flight,t):
        spire=SPIRES[index]
        x,y,z=spire.x,spire.y,-spire.distance
        lit=bool(flight and index<flight.freed)
        active=bool(flight and index==flight.freed)
        hue=JADE if lit else AMBER if active else (.51,.48,.70)
        add=self.base.add
        # Three vaulted buttresses enclose a hollow astronomical instrument.
        add('sea_crag',(x,-2.6,z),(11.,6.5,10.),STONE,.6,glow=-2)
        for k in range(7):
            a=k*math.tau/7
            h=y*(.56+.16*math.sin(k*1.85))
            add('basalt',(x+5.6*math.cos(a),h*.46,z+5.6*math.sin(a)),(1.62,h*.54,1.62),STONE,a,glow=-2)
        add('basalt',(x,(y-3)*.45,z),(4.2,(y-3)*.55,4.2),STONE,.3,glow=-2)
        for k in range(2):
            a=k*math.pi/2+.18
            add('tide_arch',(x,y-.39,z),(4.9,6.2,.74),STONE,a,glow=-2)
            for side in (-1,1):
                px,pz=x+side*4.89*math.cos(a),z-side*4.89*math.sin(a)
                add('basalt',(px,(y-.3)*.52,pz),(.84,y*.50,.84),STONE,a,glow=-2)
                add('basalt',(px,y-.16,pz),(1.03,.26,1.03),BRONZE,a,glow=-5)
                add('sphere',(px,y+.25,pz),(.23,.45,.23),hue,glow=.53)
        for level in (y*.34,y*.58,y-3.4):
            add('flat_ring',(x,level,z),(4.31,.32,4.31),BRONZE,glow=-5)
        add('ring',(x,y,z),(3.16,3.16,2.65),BRONZE,.12+t*.19,glow=-5,roll=.31)
        add('ring',(x,y,z),(2.74,2.74,2.2),hue,-.8-t*.24,glow=.35,roll=-.54)
        size=.72+.09*math.cos(t*3)
        add('cone',(x,y+size*.70,z),(size,size*.87,size),hue,t*.6,glow=1.)
        add('cone',(x,y-size*.71,z),(size,size*.87,size),hue,-t*.6,glow=1.,pitch=math.pi)
        self.spark((x,y,z),hue,5.8 if active else 3.2,.84)

    def spirit(self,flight,t):
        pos,yaw,pitch,roll=self.animal_pose(flight,t)
        size=1.47
        self.base.add('leviathan',pos,(size,)*3,WHITE,yaw,pitch=pitch,roll=roll)
        u=np.linspace(0.,1.,30)
        for side in (-1,1):
            # Wisps peel from both tips and trail behind the sweeping tail.
            along=12.+u*25.
            lateral=side*(6.2+2.6*np.sin(u*math.pi))+u*np.sin(u*8-t*.7)*2.
            xx=pos[0]+lateral*math.cos(yaw)+along*math.sin(yaw)
            zz=pos[2]-lateral*math.sin(yaw)+along*math.cos(yaw)
            yy=pos[1]-1.+np.sin(t*1.21-u*5)*1.4-u*4.
            self.ribbon(np.column_stack((xx,yy,zz)),.21,JADE,.42)
            for k in range(1,29,3):
                self.spark((xx[k]+math.sin(t+k),yy[k]+.5*math.cos(t+k),zz[k]),JADE,.48,.6)
        if flight and flight.phase in ('breach','complete'):
            for i in range(2):
                offset=np.array((5.+i*4, -5.-i, 5.+i*4))
                self.base.add('leviathan',pos+offset,(.28-i*.065,)*3,WHITE,yaw+.2,pitch=pitch,roll=-roll)
            if flight.phase=='breach':self.starfall(flight)
        return pos

    def starfall(self,flight):
        # The released calls rise out of the sea in a fan around the family.
        for i in range(23):
            age=flight.age-1.25-(i%8)*.29
            if not 0.<age<5.6:continue
            angle=i*2.399
            along=np.linspace(max(0.,age-.69),age,10)
            radius=27.+(i%5)*7.+along*1.9
            x=math.cos(angle)*radius+along*2.1
            z=-flight.distance-58.+math.sin(angle)*radius+along*.9
            y=along*(7.9+(i%4)*1.45)+.58*along*along
            path=np.column_stack((x,y,z))
            shade=AMBER if i%4==0 else JADE
            fade=smooth(min(age,5.6-age)*1.5)
            self.ribbon(path,.095,shade,fade*.82)
            self.spark(path[-1],shade,1.16,fade)

    def binding(self,start,spire,t):
        u=np.linspace(0.,1.,55)
        end=np.array((spire.x,spire.y,-spire.distance))
        for thread in (0,1):
            points=start+(end-start)*u[:,None]
            fall=np.sin(u*math.pi)
            points[:,1]-=fall*min(10.,np.linalg.norm(end-start)*.09)
            phase=u*17.-t*1.7+thread*math.pi
            points[:,0]+=.61*fall*np.sin(phase)
            points[:,1]+=.61*fall*np.cos(phase)
            self.ribbon(points,.13 if thread else .26,(.83,.46,.23) if thread else (.48,.29,.62),.76)
            if not thread:
                for k in (int((t*10)%50)+2,int((t*10+25)%50)+2):
                    self.spark(points[k],AMBER,.95)

    def pilot(self,flight,profile,t):
        x,y,z=flight.x,flight.y,-flight.distance
        if flight.phase in ('breach','complete'):
            u=min(1.,flight.age/BREACH_TIME) if flight.phase=='breach' else 1.
            glide=smooth(u*2.7)
            x=x*(1.-glide)+(8.+6.*u)*glide
            y=y*(1.-glide)+(14.+6.*u)*glide
            z-=21.*glide
        pose={'x':x,'y':y,'z':z,'yaw':math.pi-flight.vx*.009,'character':profile,
              'gliding':True,'glide_bank':flight.vx*.018,'vy':flight.vy}
        self.base.person(pose,t,on_terrain=False)
        hue=np.asarray(ELEMENTS[profile['element']]['color'])/255.
        if len(flight.trail)>2 and flight.phase=='flight':
            samples=np.asarray(flight.trail)
            for side in (-1,1):
                path=samples[:,1:4].copy()
                path[:,0]+=side*3.1
                path[:,1]+=3.13-side*np.sin(samples[:,4]*.018)*3.05
                path[:,2]+=1.
                self.ribbon(path,.14 if flight.surging else .075,hue,.84 if flight.surging else .46)
        return hue

    def pickups_and_weather(self,flight,t):
        d=flight.distance
        for i,(x,y,along) in enumerate(PEARLS):
            if i in flight.pearls or not -8<along-d<182:continue
            pos=(x,y+.25*math.sin(t*2+i),-along)
            self.base.add('sphere',pos,(.43,)*3,(.99,.83,.55),glow=1.1)
            self.base.add('ring',pos,(.91,.91,.45),AMBER,t*.7+i,glow=.37,roll=.38)
            self.spark(pos,AMBER,4.,.78)
        u=np.linspace(0.,1.,53)
        for i in range(len(SQUALLS)):
            x,y,along=squall_center(i,t)
            if not -13<along-d<145:continue
            for j in range(3):
                angle=u*math.tau*1.58+j*math.tau/3-t*1.7
                r=2.3+u*5.25
                path=np.column_stack((x+np.cos(angle)*r,y+(u-.52)*15,-along+np.sin(angle)*r))
                self.ribbon(path,.28 if j else .64,(.52,.37,.70) if j else (.70,.44,.72),.72)
                for k in range(4,48,10):
                    self.spark(path[k],(.70,.53,.84),.82,.8)
        if flight.last_cast:
            when,origin,spire,hit=flight.last_cast
            age=t-when
            if 0<=age<1.55:
                end=np.array((spire.x,spire.y,-spire.distance) if hit else (origin[0],origin[1]+1.,origin[2]-31.))
                begin=np.array(origin)
                hue=self.pulse_color
                if age<.62:
                    along=np.linspace(max(0.,age*2.9-.57),min(1.,age*3.+.1),30)
                    if along[-1]>along[0]:
                        path=begin+(end-begin)*along[:,None]
                        path[:,1]+=np.sin(along*math.pi)*2.9
                        self.ribbon(path,.43,hue)
                        self.spark(path[-1],hue,3.)
                if hit and age>.27:
                    f=(age-.27)/1.28
                    self.base.add('ring',end,(1.+f*9.,1.+f*9.,.11),hue,glow=.90*(1.-f))
                    for i in range(24):
                        a=i*2.399
                        p=end+np.array((math.cos(a)*f*11.,math.sin(a)*f*10.-3.*f*f,math.sin(i*4.2)*f*7.))
                        self.spark(p,hue,.85,1.-f)

    def upload_objects(self):
        draws=[]
        for kind,items in self.base.batches.items():
            if not items:continue
            vbo=self.base.buffers[kind]
            if kind not in self.mesh_vaos:
                self.mesh_vaos[kind]=self.ctx.vertex_array(self.objects,[
                    (self.base.vertex_buffers[kind],'3f 3f 3f 1f','in_pos','in_normal','in_color','in_surface'),
                    (vbo,'3f 3f 1f 1f 1f 3f 1f 1f /i','i_pos','i_scale','i_yaw','i_pitch','i_roll','i_color','i_glow','i_alpha')
                ])
            data=np.asarray(items,dtype='f4')
            if data.nbytes>vbo.size:vbo.orphan(data.nbytes)
            vbo.write(data.tobytes())
            draws.append((self.mesh_vaos[kind],len(items)))
            items.clear()
        return draws

    def render(self,flight,profile,t,ui):
        ctx=self.ctx
        base=self.base
        cam=self.camera
        vp=cam.vp.T.astype('f4').tobytes()
        freedom=flight.freed/3 if flight else .6
        depth=flight.distance if flight else 0.
        ctx.viewport=(0,0,base.rw,base.rh)
        ctx.enable(moderngl.DEPTH_TEST)
        ctx.disable(moderngl.BLEND)
        for tex,unit in self.object_maps:tex.use(unit)
        self.objects['clock']=t
        self.objects['freedom']=freedom
        for along,parts in self.islands:
            if -35.<along-depth<490.:
                for part in parts:base.add(*part)
        for i,spire in enumerate(SPIRES):
            if -50<spire.distance-depth<440:self.tower(i,flight,t)
        spirit=self.spirit(flight,t)
        if flight:
            self.pulse_color=self.pilot(flight,profile,t)
            if flight.target and flight.target.distance-depth<172:
                self.binding(spirit,flight.target,t)
            self.pickups_and_weather(flight,t)
        # Drifts have stable world positions, so they stream past the glider.
        for a,b,c,k in self.foam_rng:
            along=(c*148.-depth)%148.-8.
            x=(a-.5)*88.
            y=4.+b*42.+.55*math.sin(t*.71+c*20)
            self.spark((x,y,-depth-along),(.56,.84,.81),.09+.29*k,.35+.38*k)
        draws=self.upload_objects()
        self.mirror_fbo.use()
        ctx.viewport=(0,0,self.mirror.width,self.mirror.height)
        ctx.clear(0.,0.,0.,0.,depth=1.)
        if base.quality in ('high','ultra'):
            flip=np.diag((1.,-1.,1.,1.))
            self.objects['vp'].write((cam.vp@flip).T.astype('f4').tobytes())
            self.objects['eye'].value=tuple(cam.eye*(1.,-1.,1.))
            for vao,count in draws:vao.render(instances=count)
        base.scene.use()
        ctx.viewport=(0,0,base.rw,base.rh)
        ctx.clear(0.,0.,0.,depth=1.)
        ctx.depth_func='<='
        self.plate.use(0)
        self.mirror.use(6)
        self.sea['eye'].value=tuple(cam.eye)
        self.sea['clock']=t
        self.sea['freedom']=freedom
        echoes=flight.released_at if flight else ()
        self.sea['tethers'].write(np.asarray([(s.x,-s.distance,t-echoes[i] if i<len(echoes) else -1.)
                                             for i,s in enumerate(SPIRES)],dtype='f4').tobytes())
        self.sea['vp'].write(vp)
        self.sea['inv_vp'].write(np.linalg.inv(cam.vp).T.astype('f4').tobytes())
        self.sea_vao.render(moderngl.TRIANGLE_STRIP)
        ctx.depth_func='<'
        self.objects['vp'].write(vp)
        self.objects['eye'].value=tuple(cam.eye)
        for vao,count in draws:vao.render(instances=count)
        ctx.enable(moderngl.BLEND|moderngl.PROGRAM_POINT_SIZE)
        ctx.blend_func=moderngl.SRC_ALPHA,moderngl.ONE
        base.scene.depth_mask=False
        if self.rays:
            data=np.concatenate(self.rays).astype('f4')
            self.rays.clear()
            if self.ribbon_vbo.size<data.nbytes:self.ribbon_vbo.orphan(data.nbytes)
            self.ribbon_vbo.write(data.tobytes())
            self.ribbons['vp'].write(vp)
            self.ribbon_vao.render(vertices=len(data))
        stars=np.asarray(self.dust,dtype='f4')
        self.dust.clear()
        self.spark_vbo.write(stars.tobytes())
        self.sparks['vp'].write(vp)
        self.sparks['focal']=self.focal
        self.spark_vao.render(moderngl.POINTS,vertices=len(stars))
        base.scene.depth_mask=True
        ctx.disable(moderngl.DEPTH_TEST|moderngl.BLEND|moderngl.PROGRAM_POINT_SIZE)
        base.final_frame.use()
        ctx.viewport=(0,0,base.w,base.h)
        self.post['scene']=0
        self.post['pixel']=(1./base.rw,1./base.rh)
        self.post['surge']=min(1.,max(0.,(flight.speed-18.)/17.)) if flight and self.camera.motion else 0.
        base.hdr.use(0)
        self.post_vao.render(moderngl.TRIANGLE_STRIP)
        base.draw_ui(ui)
