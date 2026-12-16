import math,random
import numpy as np
import moderngl
import pygame
from config import ELEMENTS,ROOT
from world.archive import KEEPER_ID, can_wear_mantle, inside_hazard
from world.combat import NOVA_INNER_RADIUS, NOVA_OUTER_RADIUS, impact_radius, windup_duration, danger_shapes, windup_progress, in_perfect_window
from world.grove import GUARDIAN_ID
from world.flight import COURSES, GATE_RADIUS, UPDRAFTS
from world.terrain import collectible_available,height,biome,PROPS,LANDMARKS,ATLAS_LANDMARKS,ARCHIVE,ARCHIVE_BELLS,ARCHIVE_CACHE,ARCHIVE_LEVEL,archive_distance,ferry_channel
from world.terrain import (ARCHIVE_COLUMNS, HAVEN_TOWER,HAVEN_WELL,HAVEN_NORTH_GATE,GROVE_GATE,
                           GROVE_TREES,GROVE_STONES,GROVE_CENTER,GROVE_APPROACH,ROUTE_LANTERNS,gate_posts)
from effects.sprites import SpriteRenderer
from player.animation import BendingAnimator, DURATIONS, RELEASE
from engine.camera import look_at
from engine.character_models import garments, silkwing_mesh
from engine.cast_models import COLOURS, details, portrait_meshes
from engine.ferry_scene import ferry_mesh, remembered_ferry, waterfront
from engine.lantern_scene import waypost_meshes, wayposts
from engine.tide_scene import shell_mesh, shell, listening_stone, homecoming
from config import ELEMENT_HAIR
from world import crossing, tidesong, story
from engine.character_models import FITTED, torso_transform
from engine.geometry import cube,cone,sphere,ring,transformed,triangle
from engine.moonkin import leviathan
from engine.scenery import tide_arch, shore_pine
from engine import beacon_scene, element_fx, valley, star_scene, weather, garden_scene, spirits, echo_scene
from world.moonwake import MOONCALF
from engine.scenery import archive_stones, crag_mesh, flat_annulus, grass_mesh, leaf_texture, terrain_mesh, tiled_roof, trail_distance, tree_mesh, water_court

from engine.shaders import VERT, FRAG, QUADVERT, SKY, UIFRAG, POST, VOLUME

SUN_DIRECTION = np.array([.715, .324, .620], dtype='f4')
SUN_DIRECTION /= np.linalg.norm(SUN_DIRECTION)
# Graphics presets, from best looking to lightest. 'scale' is the 3D render
# resolution (the interface always stays sharp); shadow 0 disables shadow maps.
QUALITY_ORDER = ('high', 'medium', 'low', 'minimal', 'ultra')
QUALITY_PRESETS = {
    'high':    {'label': 'Hoog', 'scale': 1.0, 'shadow': 2560, 'shadow_radius': 48, 'grass': 53, 'grass_step': 1,
                'reflections': True, 'fog': .85, 'bloom': 1., 'indirect': .8, 'simple_post': False,
                'effects': 1., 'draw_distance': None},
    'medium':  {'label': 'Middel', 'scale': .85, 'shadow': 1536, 'shadow_radius': 44, 'grass': 38, 'grass_step': 2,
                'reflections': False, 'fog': .5, 'bloom': .7, 'indirect': .5, 'simple_post': False,
                'effects': .8, 'draw_distance': None},
    'low':     {'label': 'Laag', 'scale': .7, 'shadow': 1024, 'shadow_radius': 40, 'grass': 24, 'grass_step': 3,
                'reflections': False, 'fog': 0., 'bloom': .35, 'indirect': 0., 'simple_post': True,
                'effects': .6, 'draw_distance': 330},
    'minimal': {'label': 'Zeer laag', 'scale': .5, 'shadow': 0, 'shadow_radius': 40, 'grass': 0, 'grass_step': 4,
                'reflections': False, 'fog': 0., 'bloom': 0., 'indirect': 0., 'simple_post': True,
                'effects': .4, 'draw_distance': 230},
}
QUALITY_PRESETS['ultra'] = dict(QUALITY_PRESETS['high'], label='Ultra', scale=1.5,
                                shadow=4096, grass=62, effects=1.2)
QUALITY_DESCRIPTIONS = {
    'ultra': '150% van de schermresolutie met extra scherpe schaduwen, meer gras en meer deeltjes. Voor krachtige videokaarten.',
    'high': 'Waterreflecties, zachte schaduwen, dichte grasvelden, dieptemist en lichtgloed.',
    'medium': 'Iets lagere resolutie en schaduwen, minder gras. Goede balans voor de meeste laptops.',
    'low': 'Lagere 3D-resolutie, simpele nabewerking, weinig gras. Voor oudere of zwakke pc\'s.',
    'minimal': 'Halve resolutie, geen schaduwen, geen gras of mist. Voor heel zwakke pc\'s en onboard graphics.',
}


def quality_key(value):
    """Map saved values, including the old 'High/Performance' choice, to a preset."""
    return value if isinstance(value, str) and value in QUALITY_PRESETS else 'high'
ROBES = {
    'fire': ((.43,.19,.14),(.69,.42,.22)),
    'water': ((.16,.26,.36),(.47,.58,.61)),
    'earth': ((.27,.35,.20),(.60,.48,.25)),
    'air': ((.53,.38,.22),(.66,.60,.44)),
}
DYES = {
    2: ((.085,.41,.35), (.87,.70,.38)),
    3: ((.72,.24,.13), (.98,.73,.32)),
    4: ((.21,.19,.41), (.74,.71,.96)),
    5: ((.86,.79,.64), (.34,.55,.57)),
}
SHRINE_DECKS = [(lm['x'],lm['z'],height(lm['x'],lm['z'])) for lm in LANDMARKS if lm['kind']!='village']


def standing_height(x,z,y):
    for cx,cz,base in SHRINE_DECKS:
        distance = math.hypot(x-cx,z-cz)
        if distance < 4.82:
            return max(y,base+.72)
        if distance < 6.74:
            return max(y,base+.55)
    return y


class Renderer:
    def __init__(self,w,h,quality='high'):
        self.cycle_light = True
        self.weather_enabled = True
        self.weather = weather.Weather()
        self.ctx=moderngl.create_context(require=330);self.ctx.enable(moderngl.DEPTH_TEST)
        # Keep the completed frame readable after SDL swaps the window buffers.
        self.final_color = self.ctx.texture((w,h),4)
        self.final_color.repeat_x = self.final_color.repeat_y = False
        self.final_frame = self.ctx.framebuffer(self.final_color)
        self.w=w;self.h=h;self.count=0;self.sky_region=(1.,1.,0.,0.)
        self.quality=quality_key(quality);self.preset=QUALITY_PRESETS[self.quality]
        self.rw=max(320,int(w*self.preset['scale']));self.rh=max(200,int(h*self.preset['scale']))
        self.prog=self.ctx.program(vertex_shader=VERT,fragment_shader=FRAG);self.sprites=SpriteRenderer(self.ctx)
        self.meshes={'cube':cube(),'grass':grass_mesh(),'cone':cone(),'cylinder':cone(sides=14,top=1),'sphere':sphere(24,14),'ring':ring(),'water_pool':cone(sides=48,top=1)}
        self.meshes['water_pool'][:,9] = 38.
        self.meshes.update(meadow=valley.meadow(), blossom=valley.blossom(), small_orb=sphere(10,6))
        self.meshes['moth_wing'] = star_scene.wing()
        self.meshes.update(garments())
        self.meshes.update(garden_scene.meshes())
        self.meshes.update(echo_scene.meshes())
        self.meshes.update(spirits.meshes())
        self.meshes['wind_ribbon']=element_fx.wind_ribbon()
        self.meshes.update(waypost_meshes())
        self.meshes['unlit_lantern'] = self.meshes['paper_lantern'].copy()
        self.meshes['unlit_lantern'][:, 9] = 0.
        self.meshes['ferry_hull']=ferry_mesh()
        self.meshes['tide_shell']=shell_mesh()
        self.meshes['thin_ripple']=flat_annulus(.988)
        self.meshes['dock_plank']=self.meshes['cube'].copy()
        self.meshes['dock_post']=self.meshes['cylinder'].copy()
        for kind in ('dock_plank','dock_post'):self.meshes[kind][:,9]=2.
        self.meshes['silkwing']=silkwing_mesh()
        self.meshes.update(leviathan=leviathan(),basalt=cone(6,.985),sea_crag=crag_mesh(924),
                           tide_arch=tide_arch(),shore_pine=shore_pine())
        self.meshes.update(archive_water=water_court(),warning_disc=flat_annulus(0.),warning_ring=flat_annulus(6./14.))
        # Element art: a thrown boulder, rock spikes and ice shards use the stone shading (surface 4).
        boulder=crag_mesh(173);boulder[:,1]-=.1;boulder[:,9]=4.
        spike=cone(7);spike[:,9]=4.
        self.meshes.update(boulder=boulder,rock_spike=spike,shard=cone(5))
        with np.load(ROOT/'assets'/'models'/'bender_head.npz') as model:
            self.meshes.update(portrait_meshes(model['head'],model['hair']))
        river=[]
        for z in range(-202,200,2):
            def edge(zz,side):
                width=3.8+.68*math.sin(zz*.073)+.31*math.cos(zz*.16)
                x=34+8*math.sin(zz*.022)+side*width
                return (x,height(x,zz)+.14,zz)
            a,b,c,d=edge(z,-1),edge(z,1),edge(z+2,1),edge(z+2,-1)
            triangle(river,a,c,b);triangle(river,a,d,c)
        self.meshes['river']=np.array(river,dtype='f4')
        flat=self.meshes['ring'].copy();flat[:,[1,2]]=flat[:,[2,1]];flat[:,[4,5]]=flat[:,[5,4]];self.meshes['flat_ring']=flat
        self.buffers={};self.vaos={};self.batches={};self.vertex_buffers={}
        for name,mesh in self.meshes.items():
            vbo=self.ctx.buffer(mesh.tobytes());ibo=self.ctx.buffer(reserve=64*14*4);self.buffers[name]=ibo
            self.vertex_buffers[name]=vbo
            self.vaos[name]=self.ctx.vertex_array(self.prog,[(vbo,'3f 3f 3f 1f','in_pos','in_normal','in_color','in_surface'),(ibo,'3f 3f 1f 1f 1f 3f 1f 1f /i','i_pos','i_scale','i_yaw','i_pitch','i_roll','i_color','i_glow','i_alpha')]);self.batches[name]=[]
        self.static_vao=None
        quad=self.ctx.buffer(np.array([-1,-1,1,-1,-1,1,1,1],dtype='f4').tobytes())
        self.sky=self.ctx.program(vertex_shader=QUADVERT,fragment_shader=SKY);self.skyvao=self.ctx.vertex_array(self.sky,[(quad,'2f','pos')])
        self.uip=self.ctx.program(vertex_shader=QUADVERT,fragment_shader=UIFRAG);self.uivao=self.ctx.vertex_array(self.uip,[(quad,'2f','pos')]);self.texture=self.ctx.texture((w,h),4);self.texture.filter=(moderngl.LINEAR,moderngl.LINEAR)
        self.post=self.ctx.program(vertex_shader=QUADVERT,fragment_shader=POST);self.postvao=self.ctx.vertex_array(self.post,[(quad,'2f','pos')])
        self.volumetric_program=self.ctx.program(vertex_shader=QUADVERT,fragment_shader=VOLUME);self.volumetric_vao=self.ctx.vertex_array(self.volumetric_program,[(quad,'2f','pos')])
        self.prog['reflected_scene']=6;self.prog['opaque_depth']=7;self.prog['reflections']=False
        self.hdr=None;self.shadow=None
        self.build_targets()
        # Detached depth sampler for the pass that writes to the real shadow map.
        self.empty_shadow = self.ctx.depth_texture((1,1))
        self.cloud_map = weather.cloud_texture(self.ctx)
        self.sky['cloud_map'] = 0
        self.precipitation = weather.Precipitation(self.ctx)
        self.material_textures=[]
        self.load_materials()
        self.prog['trail_ends'].write(np.array([(place['x'],place['z']-12) for place in ATLAS_LANDMARKS[1:]],dtype='f4').tobytes())
        self.prog['archive_land'].value=(ARCHIVE['x'],ARCHIVE_LEVEL,ARCHIVE['z'])
        columns = [(x,z,r+.27) for x,z,r,_ in ARCHIVE_COLUMNS]
        self.prog['water_columns'].write(np.array(columns,dtype='f4').tobytes())
        for program in (self.prog,self.sky,self.volumetric_program):
            program['sun_dir'].value=tuple(SUN_DIRECTION)

    def static_layer(self,mesh):
        triangles=mesh.reshape(-1,3,10)
        # Keep neighbouring triangles in contiguous GPU ranges for both cameras.
        cells=np.floor(triangles[:,:,(0,2)].mean(axis=1)/52.).astype('i4')
        keys=cells[:,0]*(int(np.ptp(cells[:,1]))+1)+cells[:,1]
        order=np.argsort(keys,kind='stable')
        static=triangles[order].reshape(-1,10)
        starts=np.r_[0,np.flatnonzero(np.diff(keys[order]))+1]*3
        low=np.minimum.reduceat(static[:,:3],starts,axis=0)
        high=np.maximum.reduceat(static[:,:3],starts,axis=0)
        vbo=self.ctx.buffer(static.tobytes())
        vao=self.ctx.vertex_array(self.prog,[(vbo,'3f 3f 3f 1f','in_pos','in_normal','in_color','in_surface'),(self.static_dummy,'3f 3f 1f 1f 1f 3f 1f 1f /i','i_pos','i_scale','i_yaw','i_pitch','i_roll','i_color','i_glow','i_alpha')])
        return {'vbo':vbo,'vao':vao,'offsets':np.append(starts,len(static)),'centers':(low+high)*.5,'extents':(high-low)*.5+.28}

    def prepare_world(self):
        if self.static_vao is not None:
            return
        terrain,main,detail=self.build_world()
        self.static_dummy=self.ctx.buffer(np.zeros(14,dtype='f4').tobytes())
        self.layers={'terrain':self.static_layer(terrain),'main':self.static_layer(main),'detail':self.static_layer(detail)}
        self.static_vao=self.layers['main']['vao'];self.static_vbo=self.layers['main']['vbo']
        from engine.ground_cover import GroundCover
        self.ground_cover = GroundCover()
        # Pre-cache static light/prop heights so render() does not recompute terrain trig every frame.
        self._haven_lamps=tuple((x,height(x,z),z) for x,z in ((-5,3),(5,6),(-6,20),(7,30),(-20,21)))
        self._route_lamps=tuple((x,height(x,z),z) for x,z in ROUTE_LANTERNS)
        self._tower_pos=(HAVEN_TOWER[0],height(*HAVEN_TOWER),HAVEN_TOWER[1])
        self._gate_lamps=tuple((px,height(px,pz),pz,is_grove) for gate,is_grove in ((HAVEN_NORTH_GATE,False),(GROVE_GATE,True))
                               for px,pz in gate_posts(gate,span=2.45))
        self._grove_runes=tuple((x,height(x,z),z,a,2.4+.6*math.sin(i*1.9)) for i,(x,z,a) in enumerate(GROVE_STONES))
        self._landmark_y={lm['id']:height(lm['x'],lm['z']) for lm in LANDMARKS}
        self._bell_y={b['id']:height(b['x'],b['z']) for b in ARCHIVE_BELLS}

    def draw_static(self,view_projection,eye=None,shadow=False):
        # The visible world needs the terrain mesh. The shadow pass only draws props.
        if not shadow:
            self.draw_layer(self.layers['terrain'],view_projection,eye)
        detail=self.quality in ('high','ultra') or (self.quality=='medium' and not shadow)
        for name in (('main','detail') if detail else ('main',)):
            self.draw_layer(self.layers[name],view_projection,eye)

    def draw_layer(self,layer,view_projection,eye=None):
        # An AABB entirely outside any clip plane can cast no pixels in that pass.
        m=view_projection
        centers,extents=layer['centers'],layer['extents']
        planes=np.stack((m[3]+m[0],m[3]-m[0],m[3]+m[1],m[3]-m[1],m[3]+m[2],m[3]-m[2]))
        axes=planes[:,:3].T
        visible=np.all(centers@axes+planes[:,3]+extents@np.abs(axes)>=0.,axis=1)
        far=self.preset['draw_distance']
        if far and eye is not None:
            # Light presets skip whole world cells far behind the haze.
            offset=np.maximum(np.abs(centers[:,(0,2)]-np.array((eye[0],eye[2])))-extents[:,(0,2)],0.)
            visible&=np.einsum('ij,ij->i',offset,offset)<far*far
        marks=np.r_[False,visible,False]
        runs=np.flatnonzero(marks[1:]!=marks[:-1]).reshape(-1,2)
        for start,end in layer['offsets'][runs]:
            layer['vao'].render(first=int(start),vertices=int(end-start))

    def load_materials(self):
        from PIL import Image
        materials=ROOT/'assets'/'textures'
        for unit,name,uniform in [(2,'grass_path_3_color.jpg','ground_color'),(3,'grass_path_3_normal.jpg','ground_normal'),(4,'rock_face_03_color.jpg','rock_color'),(5,'rock_face_03_normal.jpg','rock_normal')]:
            with Image.open(materials/name) as image:
                im=image.convert('RGB')
            texture=self.ctx.texture(im.size,3,im.tobytes())
            texture.build_mipmaps();texture.anisotropy=min(8.,self.ctx.max_anisotropy)
            self.prog[uniform]=unit
            self.material_textures.append((texture,unit))
        layers=('forest_floor','tree_bark','clay_tiles','snow','archive_wall')
        for unit,kind in ((9,'color'),(10,'normal')):
            maps=[]
            for layer in layers:
                with Image.open(materials/f'{layer}_{kind}.jpg') as image:
                    maps.append(image.convert('RGB').resize((1024,1024)).tobytes())
            texture=self.ctx.texture_array((1024,1024,len(layers)),3,b''.join(maps))
            texture.build_mipmaps();texture.anisotropy=min(8.,self.ctx.max_anisotropy)
            self.prog['material_'+kind]=unit
            self.material_textures.append((texture,unit))
        with np.load(materials/'afternoon_sky.npz') as asset:
            radiance=asset['radiance']
        sky=self.ctx.texture((radiance.shape[1],radiance.shape[0]),3,radiance.tobytes(),dtype='f2')
        sky.repeat_y=False
        sky.build_mipmaps()
        self.prog['sky_radiance']=11
        self.sky['sky_radiance']=11
        self.material_textures.append((sky,11))
        leaves=leaf_texture()
        leaf_map=self.ctx.texture(leaves.size,4,leaves.tobytes())
        leaf_map.build_mipmaps()
        leaf_map.repeat_x=False;leaf_map.repeat_y=False
        self.prog['leaf_map']=12
        self.material_textures.append((leaf_map,12))
        with Image.open(materials/'moonwake_skin.jpg') as source:
            pigments=source.convert('RGB')
        skin=self.ctx.texture(pigments.size,3,pigments.tobytes())
        skin.repeat_x=skin.repeat_y=False
        skin.build_mipmaps()
        self.prog['moonkin_skin']=13
        self.material_textures.append((skin,13))
        with Image.open(materials/'crossing_faces.png') as atlas:
            paint=atlas.convert('RGB')
        faces=self.ctx.texture(paint.size,3,paint.tobytes())
        faces.repeat_x=faces.repeat_y=False
        faces.build_mipmaps()
        self.prog['face_atlas']=14
        self.material_textures.append((faces,14))
        with Image.open(materials/'crossing_witnesses.png') as art:
            swatches=art.convert('RGB')
        textiles=self.ctx.texture(swatches.size,3,swatches.tobytes())
        textiles.repeat_x=textiles.repeat_y=False
        textiles.build_mipmaps()
        self.prog['wardrobe_art']=15
        self.material_textures.append((textiles,15))

    def build_targets(self):
        """(Re)create the off-screen buffers that depend on the quality preset."""
        rw,rh=self.rw,self.rh
        if self.hdr is None or self.hdr.size!=(rw,rh):
            if self.hdr is not None:
                for item in (self.scene,self.reflection_fbo,self.volumetric_fbo,self.hdr,self.depth,
                             self.reflection_color,self.reflection_depth,self.volumetric):
                    item.release()
            self.hdr=self.ctx.texture((rw,rh),4,dtype='f2');self.hdr.filter=(moderngl.LINEAR,moderngl.LINEAR);self.hdr.repeat_x=False;self.hdr.repeat_y=False
            self.depth=self.ctx.depth_renderbuffer((rw,rh));self.scene=self.ctx.framebuffer([self.hdr],self.depth)
            self.reflection_color=self.ctx.texture((rw,rh),4,dtype='f2');self.reflection_color.filter=(moderngl.LINEAR,moderngl.LINEAR)
            self.reflection_color.repeat_x = self.reflection_color.repeat_y = False
            self.reflection_depth=self.ctx.depth_texture((rw,rh));self.reflection_depth.compare_func='';self.reflection_depth.repeat_x=False;self.reflection_depth.repeat_y=False
            self.reflection_fbo=self.ctx.framebuffer([self.reflection_color],self.reflection_depth)
            self.volumetric=self.ctx.texture((max(1,rw//4),max(1,rh//4)),4,dtype='f2');self.volumetric.filter=(moderngl.LINEAR,moderngl.LINEAR)
            self.volumetric.repeat_x = self.volumetric.repeat_y = False
            self.volumetric_fbo=self.ctx.framebuffer([self.volumetric])
        # Without fog the atmosphere buffer is simply black, so clear it once.
        self.volumetric_fbo.use();self.ctx.clear(0.,0.,0.,0.)
        size=self.preset['shadow'] or 16
        if self.shadow is None or self.shadow.width!=size:
            if self.shadow is not None:
                self.shadowfbo.release();self.shadow.release()
            self.shadow = self.ctx.depth_texture((size,size))
            self.shadow.compare_func = '<='
            self.shadow.filter = (moderngl.LINEAR,moderngl.LINEAR)
            self.shadow.repeat_x = self.shadow.repeat_y = False
            self.shadowfbo=self.ctx.framebuffer(depth_attachment=self.shadow)
            self.shadowfbo.use();self.ctx.clear(depth=1.)
        self.reflection_color.use(6);self.reflection_depth.use(7)
        self.ctx.screen.use()

    @property
    def aspect(self):
        return self.w / self.h

    def resize_output(self, size):
        if size == (self.w, self.h):
            return
        self.ctx.screen.use()
        self.final_frame.release()
        self.final_color.release()
        self.w, self.h = size
        self.final_color = self.ctx.texture(size, 4)
        self.final_color.repeat_x = self.final_color.repeat_y = False
        self.final_frame = self.ctx.framebuffer(self.final_color)
        self.set_quality(self.quality)

    def set_quality(self,quality):
        self.quality=quality_key(quality);self.preset=QUALITY_PRESETS[self.quality]
        self.rw=max(320,int(self.w*self.preset['scale']));self.rh=max(200,int(self.h*self.preset['scale']))
        self.build_targets()

    def resize(self,w,h):
        self.resize_output((max(640,int(w)),max(400,int(h))))

    def build_world(self):
        from engine.scenery import trail_verges

        env_meshes={**self.meshes,'sphere':sphere(12,8),**{f'crag{i}':crag_mesh(156+i) for i in range(4)}}
        terrain=terrain_mesh();pieces=[];detail=[]
        def add(kind,x,y,z,s,col,yaw=0,material=0,into=None):
            mesh=transformed(env_meshes[kind],(x,y,z),s,col,yaw)
            mesh[:,9]=material;(pieces if into is None else into).append(mesh)
        pieces.append(archive_stones(add))
        for course in COURSES.values():
            x,z=course.launch;y=height(x,z)
            add('cylinder',x,y-.04,z,(2.52,.18,2.52),(.77,.85,.81),material=17)
            add('cylinder',x,y+.09,z,(1.87,.052,1.87),(.55,.50,.35),material=7)
            for side in (-1,1):
                angle=course.heading+side*math.pi/2
                px,pz=x+math.sin(angle)*2.07,z+math.cos(angle)*2.07
                add('cylinder',px,y+.46,pz,(.12,.53,.12),(.53,.46,.32),material=7)
                add('sphere',px,y+1.00,pz,(.21,.17,.21),(.57,.76,.68))
        for i,(kind,x,z,s,angle) in enumerate(PROPS):
            if i%32==0:pygame.event.pump()
            y=height(x,z);b=biome(x,z)
            if kind in ('tree','maple'):
                tree = tree_mesh(x,z,s,angle,b in ('water','air'))
                if kind == 'maple':
                    tree[tree[:,9]==10,8] *= -1
                pieces.append(tree)
                if b == 'water':
                    add('shore_pine',x,y,z,(s*2.7,s*3.1,s*2.7),(.86,1.,1.),angle)
            else:
                add(f'crag{i%4}',x,y+.39*s,z,(1.50*s,.92*s,1.30*s),(.82,.80,.77),angle,4)
                if b == 'fire' and i % 3 == 0:
                    for j in range(4):
                        tall = (.62 + .61*math.cos(j*2.4)**2)*s
                        add('basalt',x+.49*s*math.cos(j*2.4),y+tall-.3,z+.49*s*math.sin(j*2.4),
                            (.39*s,tall,.39*s),(.54,.44,.39),angle,4)
        for hx,hz in [(-12,15),(12,23),(-13,29)]:
            y=height(hx,hz)
            add('cube',hx,y+.12,hz,(3.10,.32,2.77),(.83,.82,.78),material=4)
            add('cube',hx,y+1.8,hz,(3,1.8,2.7),(.78,.70,.58),material=8)
            add('cube',hx,y+1.6,hz-2.73,(.7,1.3,.08),(.39,.30,.21),material=2)
            pieces.append(tiled_roof(hx,y+3.56,hz))
            wood=(.51,.42,.34)
            bronze=(.78,.49,.21)
            add('cube',hx,y+5.02,hz,(2.75,.115,.15),wood,material=2)
            for side in (-1,1):
                add('cube',hx+side*2.7,y+5.12,hz,(.17,.16,.18),bronze,material=7)
                for corner in (-1,1):
                    add('sphere',hx+side*3.71,y+4.22,hz+corner*3.44,
                        (.125,.145,.125),bronze,material=7)
                for beam in (-2.85,-1.9,-.95,0,.95,1.9,2.85):
                    add('cube',hx+beam,y+3.42,hz+side*3.02,(.09,.11,.39),wood,material=2)
                    add('cube',hx+beam,y+3.42,hz+side*3.42,(.085,.08,.025),bronze,material=7)
            for sx in (-2.93,-.81,.81,2.93):
                for side in (-1,1):
                    add('cube',hx+sx,y+1.8,hz+side*2.75,(.10,1.72,.12),wood,material=2)
            for level in (.43,2.97,3.48):
                for side in (-1,1):
                    add('cube',hx,y+level,hz+side*2.73,(3.09,.085,.13),wood,material=2)
                    add('cube',hx+side*3.04,y+level,hz,(.13,.085,2.72),wood,material=2)
        for lm in LANDMARKS:
            x,z=lm['x'],lm['z'];y=height(x,z);col=ELEMENTS[lm['nation']]['robe']
            if lm['kind']=='village':continue
            add('cylinder',x,y+.2,z,(7,.35,7),(.79,.77,.70),material=4)
            add('cylinder',x,y+.57,z,(5,.15,5),(.91,.88,.79),material=4)
            for s in [-1,1]:
                add('cube',x+s*4.5,y+3.2,z,(.42,2.8,.48),(.84,.80,.75),material=4)
                add('cube',x+s*4.5,y+6,z,(.75,.22,.72),col)
            add('cube',x,y+6.4,z,(5.5,.35,.7),col);add('cube',x,y+6.9,z,(6,.18,.85),(.24,.29,.29))
            if lm['kind']=='cave':
                for s in [-1,1]:add('crag0' if s<0 else 'crag2',x+s*5,y+2.3,z+3,(4,4,4),(.70,.73,.67),material=4)
                add('crag3',x,y+6,z+3,(5,2.2,4),(.73,.76,.71),material=4)
            if lm['kind']=='temple':
                for j in range(5):add('cube',x,y+1+j*.65,z+5,(5-j*.6,.3,3.5-j*.3),(.65,.65,.53))
        for hx,hz in [(-12,15),(12,23),(-13,29)]:
            y=height(hx,hz)
            for side in [-1,1]:
                add('cube',hx+side*1.9,y+2,hz-2.78,(.55,.6,.04),(.25,.40,.39))
                for off in [-.4,0,.4]:add('cube',hx+side*1.9+off,y+2,hz-2.83,(.035,.62,.035),(.48,.34,.20))
                add('cube',hx+side*1.9,y+2,hz-2.84,(.56,.035,.035),(.48,.34,.20))
            for off in [-.5,0,.5]:add('cube',hx+off,y+1.6,hz-2.85,(.026,1.3,.03),(.43,.32,.20))
        # Cedar lantern frames and the basin around the Haven waypoint.
        for x,z in [(-5,3),(5,6),(-6,20),(7,30),(-20,21)]:
            y=height(x,z)
            add('cube',x,y+1.86,z,(.083,1.96,.083),(.38,.33,.27),material=2)
            add('cube',x,y+4.16,z,(.36,.05,.36),(.36,.28,.18))
            add('cube',x,y+3.48,z,(.31,.055,.31),(.40,.31,.20))
            for dx in (-.24,.24):
                for dz in (-.24,.24):
                    add('cube',x+dx,y+3.82,z+dz,(.033,.31,.033),(.31,.24,.16))
        for i in range(22):
            angle=i*math.tau/22
            x,z=math.cos(angle)*2.55,12+math.sin(angle)*2.55
            add('cube',x,height(0,12)+.20,z,(.26,.22,.39),(.91,.83,.70),-angle,4)
        # Dramatic karst spires frame the playable valley in atmospheric layers.
        rng=random.Random(51)
        for i in range(44):
            angle=i*math.tau/44;r=rng.uniform(235,300);x=math.sin(angle)*r;z=math.cos(angle)*r
            tall=rng.uniform(25,65);wide=rng.uniform(15,30)
            add(f'crag{i%4}',x,tall*.25-10,z,(wide,tall*.9,wide*.85),(.80,.80,.78),angle,4)
            # Irregular subordinate crags make each silhouette different.
            for j in range(3):
                dx=math.sin(angle+j*2)*wide*.5;dz=math.cos(angle+j*2)*wide*.5
                add(f'crag{(i+j+1)%4}',x+dx,tall*.28-8,z+dz,(wide*.60,tall*(.55+j*.10),wide*.58),(.77,.80,.77),angle+j,4)
        for i in range(650):
            x,z=rng.uniform(-165,165),rng.uniform(-145,165)
            if biome(x,z)!='earth' or trail_distance(x,z)<1.5:continue
            y=height(x,z)
            width=rng.uniform(.08,.55)
            add(f'crag{i%4}',x,y+.11,z,(width,width*.61,width*.87),(.81,.79,.73),rng.random()*math.tau,4,into=detail)
        for i in range(110):
            x,z=rng.uniform(64,195),rng.uniform(-24,193)
            if trail_distance(x,z)<2.1:
                continue
            width=rng.uniform(.18,.86)
            rotation=rng.random()*math.tau
            if not ferry_channel(x,z):
                add(f'crag{i%4}',x,height(x,z)+.09,z,(width,width*.62,width*.83),(.47,.44,.42),rotation,4,into=detail)
        # A low, chipped profile reads as gravel without creating new obstacles.
        env_meshes['pebble']=cone(7,top=.54)
        for x,z in trail_verges():
            for size in (.24,.14,.08):
                px,pz=x+rng.uniform(-.39,.39),z+rng.uniform(-.39,.39)
                add('pebble',px,height(px,pz),pz,(size,size*.47,size*.74),
                    (.85,.79,.69),rng.random()*math.tau,4,into=detail)
        # Hanging lanterns, wood overhangs and stone thresholds.
        for hx,hz in [(-12,15),(12,23),(-13,29)]:
            y=height(hx,hz)
            for side in [-1,1]:
                add('cube',hx+side*3.53,y+3.65,hz,(.10,.09,3.42),(.48,.39,.30),material=2)
                add('cylinder',hx+side*2.8,y+2.6,hz-3.,(.19,.27,.19),(.91,.58,.23))
            for j in range(5):add('cube',hx,y+.12,hz-3-j*.8,(1.,.12,.35),(.84,.82,.73),material=4)
        self.build_landmarks(add,pieces,detail)
        return terrain,np.concatenate(pieces),np.concatenate(detail)

    def build_landmarks(self,add,pieces,detail):
        """1.9 landmarks, baked once: Haven's lantern tower, well, entrance gates, close-up courtyard
        details, the stone lanterns along the Grove road, and the Grove's ancient trees and monoliths."""
        wood=(.46,.36,.27);dark=(.27,.22,.18);stone=(.78,.76,.70);paper=(.95,.78,.52);tile=(.56,.26,.19)
        def build_gate(gate,mossy=False):
            cx,cz,yaw=gate;cs,sn=math.cos(yaw),math.sin(yaw);span=3.1
            y0=max(height(px,pz) for px,pz in gate_posts(gate,span))
            pillar_col=(.56,.60,.52) if mossy else wood
            mat=4 if mossy else 2
            for side in (-1,1):
                px,pz=cx+side*cs*span,cz-side*sn*span
                py=height(px,pz)
                add('cylinder',px,py+.35,pz,(.58,.38,.58),stone,material=4)
                add('cylinder',px,y0+2.55,pz,(.26,2.55,.26),pillar_col,material=mat)
                # Lantern bracket arms jutting inward from each post.
                bx,bz=cx+side*cs*(span-.65),cz-side*sn*(span-.65)
                add('cube',bx,y0+4.15,bz,(.55,.08,.09),dark,yaw,material=2)
            # Twin crossbeams and curved tiled lintel cap.
            add('cube',cx,y0+4.55,cz,(span+.75,.18,.22),wood,yaw,material=2)
            add('cube',cx,y0+5.18,cz,(span+1.15,.22,.32),(.42,.46,.36) if mossy else tile,yaw,material=4 if mossy else 9)
            add('cube',cx,y0+5.44,cz,(span+1.30,.09,.44),(.26,.30,.28),yaw,material=9)
            for s in (-1.3,0.,1.3):
                add('cube',cx+s*cs,y0+4.86,cz-s*sn,(.11,.28,.12),dark,yaw,material=2)
        build_gate(HAVEN_NORTH_GATE,mossy=False)
        build_gate(GROVE_GATE,mossy=True)
        # Haven Lantern Tower: tall skyline beacon visible from spawn and from the Grove road.
        tx,tz=HAVEN_TOWER;ty=height(tx,tz)
        add('cylinder',tx,ty+.30,tz,(2.15,.30,2.15),stone,material=4)
        add('cylinder',tx,ty+.66,tz,(1.72,.14,1.72),(.85,.82,.74),material=4)
        for sx in (-1,1):
            for sz in (-1,1):
                add('cylinder',tx+sx*1.05,ty+5.0,tz+sz*1.05,(.17,4.8,.17),wood,material=2)
                add('cube',tx+sx*1.05,ty+2.4,tz,(.07,.07,1.05),dark,material=2)
                add('cube',tx,ty+2.4,tz+sz*1.05,(1.05,.07,.07),dark,material=2)
                add('cube',tx+sx*1.05,ty+5.3,tz,(.07,.07,1.05),dark,material=2)
                add('cube',tx,ty+5.3,tz+sz*1.05,(1.05,.07,.07),dark,material=2)
        for level in (3.8,7.6):
            add('cube',tx,ty+level,tz,(1.55,.11,1.55),wood,material=2)
        for side in (-1,1):
            add('cube',tx+side*1.52,ty+8.08,tz,(.05,.44,1.52),dark,material=2)
            add('cube',tx,ty+8.08,tz+side*1.52,(1.52,.44,.05),dark,material=2)
        add('cone',tx,ty+10.35,tz,(2.15,1.15,2.15),tile,.785,material=9)
        # Open lantern cage (four corner mullions + sill/lintel) so the glowing beacon shines out clearly.
        for sx in (-1,1):
            for sz in (-1,1):
                add('cube',tx+sx*.56,ty+8.75,tz+sz*.56,(.055,.64,.055),dark,material=2)
        for dy in (8.16,9.34):
            add('cube',tx,ty+dy,tz,(.64,.06,.64),dark,material=2)
        for i in range(6):
            angle=i*math.tau/6
            add('cube',tx+math.sin(angle)*1.82,ty+.62,tz+math.cos(angle)*1.82,(.35,.3,.28),(.70,.68,.62),angle,4,into=detail)
        # Haven Stone Well: close-up village craftsmanship right beside the plaza.
        wx,wz=HAVEN_WELL;wy=height(wx,wz)
        add('cylinder',wx,wy+.44,wz,(.96,.44,.96),(.74,.71,.65),material=4)
        add('cylinder',wx,wy+.88,wz,(1.04,.07,1.04),(.84,.81,.74),material=4)
        add('cylinder',wx,wy+.84,wz,(.78,.04,.78),(.14,.32,.38))
        for side in (-1,1):add('cube',wx+side*.86,wy+1.45,wz,(.08,1.05,.08),wood,material=2)
        # Pitched clay-tile shelter roof over the well.
        add('cube',wx,wy+2.42,wz,(1.26,.08,.82),tile,material=9)
        add('cube',wx,wy+2.56,wz,(1.20,.09,.56),tile,material=9)
        add('cube',wx,wy+2.70,wz,(1.16,.09,.28),(.44,.22,.17),material=9)
        add('cube',wx,wy+2.80,wz,(1.22,.05,.10),dark,material=9)
        add('cylinder',wx,wy+1.98,wz,(.12,.82,.12),(.58,.46,.30),math.pi/2,material=2)
        add('cylinder',wx+.22,wy+1.42,wz,(.17,.22,.17),(.45,.34,.22),material=2,into=detail)
        # Close-up Haven plaza details: cedar benches, stepping flagstones, workshop crates, trail signpost.
        for bx,bz,byaw in ((-3.8,15.0,.45),(3.8,10.2,-.55)):
            by=height(bx,bz)
            add('cube',bx,by+.50,bz,(.88,.07,.32),wood,byaw,material=2,into=detail)
            for s in (-.62,.62):
                add('cube',bx+s*math.cos(byaw),by+.25,bz-s*math.sin(byaw),(.08,.25,.26),dark,byaw,material=2,into=detail)
        for sx,sz in ((-1.8,6.8),(0.4,7.4),(2.2,8.4),(-2.6,17.2),(1.9,16.8)):
            add('cylinder',sx,height(sx,sz)+.04,sz,(.55,.05,.48),(.82,.79,.71),sx,4,into=detail)
        for cx,cz,cs in ((9.2,17.5,.42),(10.1,17.9,.34),(9.6,18.4,.36)):
            cy=height(cx,cz)
            add('cube',cx,cy+cs,cz,(cs,cs,cs),(.50,.39,.26),cx,2,into=detail)
        # Wooden signpost pointing toward the Whispering Grove.
        px,pz=-7.6,12.2;py=height(px,pz)
        add('cylinder',px,py+1.25,pz,(.09,1.25,.09),dark,material=2,into=detail)
        add('cube',px-.28,py+2.10,pz+.16,(.65,.14,.05),wood,GROVE_APPROACH+math.pi/2,material=2,into=detail)
        # Stone trail lanterns along the Grove road (open carved window so the warm core shines out).
        for lx,lz in ROUTE_LANTERNS:
            ly=height(lx,lz)
            add('cube',lx,ly+.18,lz,(.42,.18,.42),stone,material=4)
            add('cylinder',lx,ly+.75,lz,(.16,.58,.16),stone,material=4)
            add('cube',lx,ly+1.42,lz,(.36,.08,.36),stone,material=4)
            for sx in (-.23,.23):
                for sz in (-.23,.23):
                    add('cube',lx+sx,ly+1.70,lz+sz,(.04,.22,.04),stone,material=4)
            add('cone',lx,ly+2.14,lz,(.50,.24,.50),(.64,.62,.57),.785,material=4)
        # The Whispering Grove: ancient tree ring, mossy monoliths and gnarled mossy roots.
        for x,z,s,a in GROVE_TREES:
            pieces.append(tree_mesh(x,z,s,a,False))
        for i,(x,z,a) in enumerate(GROVE_STONES):
            y=height(x,z);tall=2.4+.6*math.sin(i*1.9)
            add(f'crag{i%4}',x,y+tall*.45,z,(.95,tall,.75),(.68,.73,.62),a,4)
        gx,gz=GROVE_CENTER
        for i in range(9):
            a=i*math.tau/9+.35
            for k in range(5):
                r=7.2+k*1.35;ang=a+math.sin(k*.9+i)*.08
                x,z=gx+math.sin(ang)*r,gz+math.cos(ang)*r
                taper=1.-k*.16
                add('cube',x,height(x,z)+.06*taper,z,(.24*taper,.16*taper,.86),(.40,.34,.24),ang,2,into=detail)

    def add(self,kind,pos,scale,color,yaw=0,glow=0,alpha=1,pitch=0,roll=0):
        if kind=='sphere' and max(scale)<.12:
            kind='small_orb'
        self.batches[kind].append((*pos,*scale,yaw,pitch,roll,*color,glow,alpha))
    def upload_instances(self):
        draws = []
        for kind, instances in self.batches.items():
            if len(instances):
                data = np.ascontiguousarray(instances, dtype='f4')
                buffer = self.buffers[kind]
                if data.nbytes > buffer.size:
                    buffer.orphan(1 << (data.nbytes-1).bit_length())
                buffer.write(data)
                draws.append((kind, self.vaos[kind], len(data)))
            self.batches[kind] = []
        return draws

    def draw_instances(self, draws, *, shadow=False):
        self.prog['instanced'] = True
        for kind, vao, count in draws:
            if shadow and kind in ('blossom','meadow'):
                continue
            if shadow and kind == 'grass' and self.quality not in ('high','ultra'):
                continue
            vao.render(instances=count)

    def flush(self):
        self.draw_instances(self.upload_instances())

    def person(self,p,t,npc=False,*,on_terrain=True):
        c=p['character'];el=c['element'];x,y,z=p['x'],p['y'],p['z'];yaw=p['yaw'];robe,trim=ROBES[el]
        dye = c.get('trim',0)
        if dye == 1:
            robe=tuple(v*.72 for v in robe)
        elif dye in DYES:
            robe,trim = DYES[dye]
        archive_robe = c.get('archive_mantle') is True and can_wear_mantle(c)
        if archive_robe:
            robe,trim=(.14,.29,.287),(.81,.63,.34)
        skin=(.72,.54,.42) if el in ('water','earth') else (.77,.59,.49)
        who=p.get('witness')
        hair={'air':(.205,.164,.128),'water':(.138,.123,.119),'fire':(.171,.119,.103),'earth':(.174,.132,.088)}[el]
        if who:skin,hair,robe,trim=COLOURS[who]
        dark=(.19,.19,.17);pose=BendingAnimator.sample(p,t)
        if on_terrain:y=standing_height(x,z,y)
        offset,twist,lean,tilt = torso_transform(pose)
        cs,sn=math.cos(yaw),math.sin(yaw)
        def part(kind,lx,ly,lz,scale,col,glow=0,pitch=0,roll=0,raw=False):
            angle = yaw
            if kind in FITTED:
                lx,ly,lz = lx+offset[0],ly+offset[1],lz+offset[2]
                angle += twist
                pitch += lean
                roll += tilt
            elif not raw:
                if ly>1.5:
                    angle += twist
                    pitch += lean
                    roll += tilt
                else:
                    angle += pose.spin
                    pitch += pose.root_pitch
                    roll += pose.root_roll
                lx,ly,lz = pose.point((lx,ly,lz))
            if glow==0:
                if col==skin:glow=-4
                elif col==robe or col==trim:glow=-3
                elif col==hair:glow=-11
            self.add(kind,(x+lx*cs+lz*sn,y+ly,z-lx*sn+lz*cs),scale,col,angle,glow,pitch=pitch,roll=roll)
        def bone(a,b,width,col,glow=0):
            ax,ay,az = pose.point(a)
            bx,by,bz = pose.point(b)
            dx,dy,dz = bx-ax,by-ay,bz-az
            length = math.hypot(dx,dy,dz)
            center = ((ax+bx)*.5,(ay+by)*.5,(az+bz)*.5)
            pitch = math.asin(dz/max(.0001,length))
            roll = math.atan2(-dx,dy)
            part('sleeve',*center,(width,length*.5,width),col,glow,pitch=pitch,roll=roll,raw=True)
        for side in [-1,1]:
            joints=pose.joints[side];hip,knee,ankle=joints['hip'],joints['knee'],joints['ankle']
            bone(hip,knee,.168,dark);bone(knee,ankle,.133,dark)
            part('boot',ankle[0],ankle[1]+.05,ankle[2]+.055,(.148,.208,.208),(.22,.16,.11))
        part('jacket',0,0,0,(1.,1.,1.),robe)
        cloak=(.12,.34,.33) if archive_robe else {
            'air':(.36,.43,.38),'fire':(.43,.16,.13),'water':(.13,.29,.44),'earth':(.22,.36,.24)
        }[el]
        if dye and not archive_robe:
            cloak = tuple(v*.86 for v in robe)
        part('mantle_'+el,0,0,0,(1.,1.,1.),cloak)
        if archive_robe:
            part('sphere',0,2.23,-.208,(.126,.135,.032),trim,glow=-5)
            part('ring',0,2.23,-.242,(.076,.079,.055),(.45,.87,.81),glow=.26)
        flutter=math.sin(t*7)*.08+abs(math.sin(p.get('gait',0)))*.10 if p.get('moving') else math.sin(t*2)*.025
        part('coat_tail',0,0,0,(1.,1.,1.),robe,roll=flutter*.35)
        part('sash',0,0,0,(1.,1.,1.),trim)
        part('sphere',-.30,1.49,-.086,(.083,.14,.092),(.37,.28,.21),glow=-12)
        if crossing.stage(c)=='done':
            part('sleeve',.29,1.49,-.116,(.012,.094,.012),(.39,.32,.19),roll=-.16)
            if crossing.ending(c)=='watch':
                part('ring',.31,1.39,-.14,(.068,.070,.052),(.82,.59,.30),-5)
            else:
                part('sphere',.31,1.39,-.14,(.046,.046,.046),(.30,.66,.81),.14)
        if c.get('mistbaken') == 4:
            part('paper_lantern',.285,1.40,.12,(.083,.116,.083),(1.,.72,.35),glow=.85)
        part('wrap_lapels',0,0,0,(1.,1.,1.),trim)
        if el in ('earth','fire'):
            for side in [-1,1]:
                part('sphere',side*.385,2.22,-.012,(.206,.111,.221),(.33,.32,.26) if el=='earth' else (.36,.24,.16),glow=-5)
        accent=ELEMENTS[el]['accent']
        for side in [-1,1]:
            j=pose.joints[side]
            bone(j['shoulder'],j['elbow'],.155,robe);bone(j['elbow'],j['hand'],.112,robe)
            part('sphere',*j['elbow'],(.122,.107,.111),robe)
            cuff=tuple(j['elbow'][i]*.20+j['hand'][i]*.80 for i in range(3))
            if not npc:
                brace=tuple(j['elbow'][i]*.58+j['hand'][i]*.42 for i in range(3))
                bone(brace,cuff,.131,(.32,.19,.12),glow=-12)
                bone(cuff,j['hand'],.127,(.86,.58,.29),glow=-5)
            else:
                bone(cuff,j['hand'],.116,trim)
            hand=j['hand'];part('sphere',hand[0],hand[1]-.043,hand[2]+.01,(.076,.096,.064),skin)
            part('sphere',hand[0]-side*.053,hand[1]-.04,hand[2]+.040,(.028,.061,.032),skin,roll=side*.40)
            if not npc and not p.get('gliding') and p.get('hp',1)>0:
                # Set a jewel on each outer wrist. The fragments lift away on release.
                power=pose.aura
                part('sphere',cuff[0]+side*.12,cuff[1],cuff[2]-.028,
                     (.055,.07,.07),accent,glow=.34+.54*power)
                if power>.05 or (side==1 and not p.get('moving')):
                    for i in range(3):
                        phase=t*2.7+side*i*math.tau/3.
                        orbit=.13+.22*power
                        px=hand[0]+side*.21+math.cos(phase)*orbit
                        py=hand[1]+.08+math.sin(phase)*orbit
                        pz=hand[2]+.36*power+.09*math.cos(phase)
                        size=.027+.04*power
                        part('shard',px,py,pz,(size,2.2*size,size),accent,
                             glow=.46+.47*power,roll=phase)
            if pose.aura>.05:
                size=.07+pose.aura*.10
                if el=='fire':part('cone',hand[0],hand[1],hand[2]+.10,(size,size*1.7,size),trim,1)
                elif el=='water':part('sphere',hand[0],hand[1],hand[2]+.10,(size*1.2,size,size*1.2),(.45,.80,1.),.45)
                elif el=='earth':
                    # Pebbles circle the fists instead of a glowing ball.
                    for k in range(3):
                        a=t*6+k*2.09
                        part('boulder',hand[0]+math.cos(a)*.14,hand[1]+math.sin(a)*.10,hand[2]+.10,(.05,.04,.05),(.62,.55,.44),pitch=a)
                else:part('ring',hand[0],hand[1],hand[2]+.10,(size*1.6,size*1.6,size),(.90,1.,.95),.5,roll=t*12)
        if el=='earth' and p.get('action')=='light' and p.get('anim',0)>0 and not npc:
            # The boulder is torn out of the ground in front of the bender, then thrown.
            u=1-p['anim']/max(.01,p.get('anim_length',DURATIONS['light']))
            release=RELEASE['earth']['light']/DURATIONS['light']
            if u<release+.03:
                rise=min(1.,u/release);rise=rise*rise*(3-2*rise)
                hands=[pose.joints[s]['hand'] for s in (-1,1)]
                hx=(hands[0][0]+hands[1][0])*.5;hy=(hands[0][1]+hands[1][1])*.5+.12;hz=(hands[0][2]+hands[1][2])*.5+.42
                lx,ly,lz=hx*rise,-.35+(hy+.35)*rise,1.05+(hz-1.05)*rise
                size=.30+.22*rise
                part('boulder',lx,ly,lz,(size,size*.82,size*.9),(.74,.66,.54),pitch=rise*1.3,roll=rise*.6)
        part('neck',0,0,0,(1.,1.,1.),skin)
        style=who or c.get('haircut',ELEMENT_HAIR[el])
        part('face_'+(who or el),0,2.739,0,(1.,1.,1.),skin,-20 if p.get('speaking') else -4)
        part('locks_'+style,0,2.739,0,(1.,1.,1.),hair)
        details(part,who,el,trim)
        if p.get('shield',0)>0 or p.get('block'):self.guard(el,x,y,z,yaw,t,trim)
        if p.get('gliding'):self.glider(p,t)

    def guard(self,el,x,y,z,yaw,t,trim):
        """Shield and block: stone plates, a water bubble, a fire wall or a wind cocoon."""
        if el=='earth':
            for i in range(7):
                a=t*.9+i*math.tau/7
                h=y+.55+(i%3)*.62
                self.add('boulder',(x+math.sin(a)*.78,h,z+math.cos(a)*.78),(.30,.24,.10),(.70,.62,.50),a,pitch=.15,roll=.1*math.sin(t+i))
        elif el=='water':
            for k in range(3):
                self.add('ring',(x,y+1.45,z),(1.25,1.45,1.25),(.45,.82,1.),t*(1.4+k*.6)+k*1.05,.42)
            for i in range(10):
                a=t*3+i*math.tau/10
                self.sprites.add((x+math.sin(a)*1.15,y+.8+math.sin(a*2+t*4)*.7,z+math.cos(a)*1.15),(.13,.2),(.55,.85,1.),2,.85)
        elif el=='fire':
            cs,sn=math.cos(yaw),math.sin(yaw)
            for i in range(9):
                side=(i-4)*.32
                px,pz=x+math.sin(yaw)*1.0+cs*side,z+math.cos(yaw)*1.0-sn*side
                flick=.85+.25*math.sin(t*17+i*2.3)
                self.sprites.add((px,y+.7+abs(side)*.15,pz),(.42,1.25*flick),(1.,.4,.05),0,.9)
        else:
            for k in range(3):
                self.sprites.add((x,y+.7+k*.75,z),(2.0,1.1),(.9,1.,.96),6,.35)
            for i in range(8):
                a=t*9+i*math.tau/8
                self.sprites.add((x+math.sin(a)*1.05,y+.5+i*.25,z+math.cos(a)*1.05),(.6,.1),(.9,1.,.96),3,.6)

    def glider(self,p,t):
        x,y,z=p['x'],p['y'],p['z']
        yaw=p['yaw']
        roll=p['glide_bank']+.038*math.sin(t*2.7+x*.1)
        fabric=(.86,.76,.55)
        brass=(.45,.36,.22)
        self.add('silkwing',(x,y+3.44,z),(1.,1.,1.),fabric,yaw,roll=roll)
        cs,sn=math.cos(yaw),math.sin(yaw)
        cr,sr=math.cos(roll),math.sin(roll)

        def point(lx,ly,lz):
            u=lx*cr-ly*sr
            return np.array((x+u*cs+lz*sn,y+3.44+ly*cr+lx*sr,z-u*sn+lz*cs))

        def strut(start,end,width,color):
            a,b=point(*start),point(*end)
            d=b-a
            length=float(np.linalg.norm(d))
            d/=length
            pitch=math.asin(float(d[2]))
            angle=math.atan2(-float(d[0]),float(d[1]))
            self.add('cylinder',(a+b)*.5,(width,length*.5,width),color,pitch=pitch,roll=angle)

        strut((0.,-.06,1.50),(0.,-.03,-1.48),.040,brass)
        strut((-.68,-.55,.12),(.68,-.55,.12),.048,brass)
        for side in (-1,1):
            strut((side*3.20,-.33,-.79),(0.,-.07,1.52),.047,brass)
            strut((side*2.42,-.22,-.76),(side*.66,-.56,.12),.022,(.26,.26,.19))
            strut((side*.67,-.56,.12),(side*.60,-.045,-.50),.024,brass)

    def flight_details(self,snapshot,viewer_id,t,near):
        viewer=next((p for p in snapshot['players'] if p['id']==viewer_id),None)
        campaign = viewer and snapshot['quest'].get('campaign')
        if campaign and not story.unlocked(snapshot, viewer['character'], 'sky:haven'):
            return
        for course in COURSES.values():
            if campaign and not story.unlocked(snapshot, viewer['character'], 'sky:'+course.key):
                continue
            x,z=course.launch
            if near(x,z,90):
                y=height(x,z)+.16
                self.add('flat_ring',(x,y,z),(1.78,.13,1.78),(.43,.88,.77),glow=.51)
        for i,(x,z,radius,ceiling) in enumerate(UPDRAFTS):
            if not near(x,z,112):continue
            floor=height(x,z)
            for j in range(15):
                progress=(t*.48+j/15+i*.39)%1.
                angle=progress*math.tau*1.14+j*2.399
                spread=radius*(.28+.42*(j%4)/4)
                px,pz=x+math.cos(angle)*spread,z+math.sin(angle)*spread
                y=floor+.50+progress*ceiling*.82
                opacity=math.sin(progress*math.pi)*.57
                self.sprites.add((px,y,pz),(.38,.73),(.47,.87,.83),4,opacity)
            self.add('flat_ring',(x,floor+.15,z),(radius*.43,.09,radius*.43),(.26,.63,.61),glow=.30)
        run=viewer.get('sky_run') if viewer else None
        if not run:return
        course=COURSES[run['course']]
        index=run['gate']
        for num in range(index,min(index+3,len(course.gates))):
            x,y,z=course.gates[num]
            angle=course.gate_heading(num)
            active=num==index
            color=(1.,.78,.36) if active else (.38,.70,.66)
            radius=GATE_RADIUS*.94
            self.add('ring',(x,y,z),(radius,radius,.37),color,angle,glow=.78 if active else .34)
            if active:
                self.add('ring',(x,y,z),(radius*.92,radius*.92,.24),(.83,.93,.76),angle,glow=.34)
                for i in range(8):
                    a=i*math.tau/8+t*.85
                    h=math.cos(a)*radius
                    self.add('sphere',(x+math.cos(angle)*h,y+math.sin(a)*radius,z-math.sin(angle)*h),
                             (.105,.105,.105),color,glow=.87)

    def archive_props(self,archive,t):
        for i,bell in enumerate(ARCHIVE_BELLS):
            x,z=bell['x'],bell['z']
            y=height(x,z)+1.45
            lit=bell['id'] in archive['bells']
            color=(.45,.95,.84) if lit else (.77,.57,.32)
            self.add('sphere',(x,y-.22,z),(.15,.20,.15),color,glow=.95 if lit else .29)
            if lit:
                scale=1.+.15*math.sin(t*1.3+i)
                self.add('flat_ring',(x,y-1.20,z),(scale,.12,scale),color,glow=.65)
        if archive['completed']:
            x,z=ARCHIVE_CACHE
            self.add('ring',(x,ARCHIVE_LEVEL+1.36,z),(.32,.40,.40),(.67,1.,.89),t*.4,.87)
            self.add('sphere',(x,ARCHIVE_LEVEL+1.36,z),(.12,.19,.12),(.73,1.,.86),glow=1)
        for i in range(24):
            angle=t*.10+i*2.399
            radius=17.+5*math.sin(i*2.85)
            x,z=ARCHIVE['x']+math.cos(angle)*radius,ARCHIVE['z']+math.sin(angle)*radius
            y=ARCHIVE_LEVEL+.29+.32*math.sin(i+t*.86)**2
            self.add('sphere',(x,y,z),(.055,.061,.055),(.29,.74,.66),glow=.60)

    def archive_keeper(self,enemy,t):
        x,z=enemy['x'],enemy['z']
        yaw=enemy['yaw']
        phase=enemy['phase']
        glow=((.32,.92,.82),(.40,.74,1.),(1.,.62,.34))[phase-1]
        bronze=(.67,.49,.28)
        base=height(x,z)+.28*math.sin(t*2.)
        sn,cs=math.sin(yaw),math.cos(yaw)
        def part(mesh,lx,y,lz,scale,color,light=0.,roll=0.):
            self.add(mesh,(x+lx*cs+lz*sn,base+y,z-lx*sn+lz*cs),scale,color,yaw,light,roll=roll)
        color=(.56,.55,.49) if enemy['flash']>0 else (.15,.32,.34)
        part('veil',0,2.45,0,(2.15,2.55,1.64),color)
        part('spirit_mask',0,4.28,.65,(1.14,1.18,.63),(.87,.77,.62))
        part('ring',0,3.21,1.03,(.88,.87,.40),bronze,-5)
        part('ring',0,3.21,1.06,(.73,.72,.26),glow,.47)
        part('sphere',0,3.18,1.13,(.32,.32,.22),glow,.95)
        for side in (-1,1):
            part('sphere',side*.34,4.47,1.07,(.14,.051,.12),glow,.95,side*.20)
            part('cone',side*.86,5.22,.40,(.31,.97,.24),bronze,-5,side*.39)
            part('spirit_mask',side*1.75,3.28,.07,(.97,.65,.84),(.62,.58,.48),0.,side*.40)
            part('veil',side*(2.03+.17*math.sin(t*2.+side)),2.15,.30,(.72,1.17,.61),color)
        orbit=3 if phase<3 else 6
        for i in range(orbit):
            angle=t*(.6+phase*.35)+i*math.tau/orbit
            part('cone',math.sin(angle)*2.7,2.7+.53*math.sin(angle*2.),math.cos(angle)*2.7,
                 (.19,.53,.25),glow,.75,math.sin(angle)*.42)
        if enemy['state']=='phase_change':
            part('flat_ring',0,.15,0,(4.4,.16,4.4),glow,.91)

    def threat_marker(self,e,x,y,z,t,s):
        """A glowing diamond over an attacking spirit; it turns white-hot when it is time to dodge."""
        hot=in_perfect_window(e)
        k=.9 if e['kind'] in ('boss','final') else .62
        pulse=1.+(.22*math.sin(t*26.) if hot else .08*math.sin(t*8.))
        color=(1.,.97,.86) if hot else (1.,.50,.12)
        self.add('sphere',(x,y+.12*math.sin(t*5.),z),(.15*k*pulse,.36*k*pulse,.15*k*pulse),color,glow=1.)
        self.add('ring',(x,y,z),(.42*k,.42*k,.42*k),color,t*3.,glow=.9,pitch=math.pi/2)

    def grove_guardian(self,e,t):
        """The Whispering Grove's corrupted guardian: a hunched tree spirit with antler branches."""
        x,z,yaw=e['x'],e['z'],e['yaw']
        y=standing_height(x,z,height(x,z))
        state=e['state'];phase=e['phase']
        charge=windup_progress(e) if state=='windup' else 0.
        sag=1. if state in ('recover','stagger') else 0.
        wobble=math.sin(t*14.)*.12 if state=='stagger' else 0.
        sn,cs=math.sin(yaw),math.cos(yaw)
        bark=(.56,.52,.46) if e['flash']>0 else ((.20,.17,.20) if phase==1 else (.24,.13,.22))
        moss=(.23,.34,.20)
        eye=(1.,.95,.8) if in_perfect_window(e) else ((.62,1.,.55) if phase==1 else (.95,.45,1.))
        lean=-.25*charge+.35*sag
        def part(mesh,lx,ly,lz,scale,color,glow=0.,roll=0.,pitch=0.):
            ly2=ly-lz*lean*.3;lz2=lz+ly*lean*.18
            self.add(mesh,(x+lx*cs+lz2*sn,y+ly2,z-lx*sn+lz2*cs),scale,color,yaw+wobble,glow,pitch=pitch+lean*.5,roll=roll)
        breathe=1.+.03*math.sin(t*1.7)
        part('veil',0,2.5,0,(2.3*breathe,2.7*(1.-.08*sag),1.9),bark)
        part('veil',0,1.2,-.2,(2.6,1.5,2.2),moss)
        part('spirit_mask',0,4.55-.4*sag,.75,(1.25,1.2,.75),(.66,.62,.52))
        for side in (-1,1):
            part('sphere',side*.38,4.75-.4*sag,1.18,(.15,.06,.12),eye,glow=1.,roll=side*.2)
            antler='antler_left' if side<0 else 'antler_right'
            part(antler,side*.54,5.08-.4*sag,.52,(1.,1.+.18*charge,1.),(.55,.41,.25),
                 roll=side*(.18*charge-.10*sag))
            part('ring',side*.54,5.08-.4*sag,.52,(.30,.30,.67),(.84,.59,.31),
                 glow=-5,pitch=math.pi/2,roll=-side*.50)
            # Root arms sweep forward while charging.
            reach=.6+charge*1.4
            part('veil',side*2.25,2.4+charge*.9,reach,(.7,1.4,.6),bark,roll=side*(.35+charge*.5))
            for f in range(3):
                part('cone',side*(2.25+(f-1)*.25),1.0+charge*.9,reach+.35,(.08,.55,.08),(.30,.24,.18),pitch=math.pi)
        core=(.95,.85,.40) if e.get('vulnerable') else ((.45,.95,.55) if phase==1 else (.85,.40,.95))
        part('sphere',0,2.9,1.15,(.42,.42,.3),core,glow=1. if e.get('vulnerable') else .7)
        leaves=4 if phase==1 else 9
        for i in range(leaves):
            a=t*(.8+phase*.5)+i*math.tau/leaves
            part('cone',math.sin(a)*3.2,3.3+math.sin(a*2.)*.7,math.cos(a)*3.2,(.12,.35,.22),(.40,.75,.35) if phase==1 else (.70,.35,.80),
                 glow=.55,roll=a)
        if state=='phase_change':
            part('flat_ring',0,.15,0,(5.,.16,5.),core,glow=.95)

    def danger_pass(self,enemies,viewer,t):
        """Ground warnings for every windup, drawn translucent over the scene.

        Shape = what will be hit (circle, lane, ring); the fill grows with the
        windup; amber turns white-hot in the perfect-dodge window; outlines
        follow the terrain and pulse brighter when the viewer stands inside.
        """
        if not enemies:return
        vx,vz=(viewer['x'],viewer['z']) if viewer else (1e9,1e9)
        def floor(x,z,archive):
            y=height(x,z)
            return (max(y,ARCHIVE_LEVEL) if archive else standing_height(x,z,y))+.12
        for e in enemies:
            shapes=danger_shapes(e)
            if not shapes:continue
            progress=windup_progress(e);hot=in_perfect_window(e);archive=e['id']==KEEPER_ID
            fill=(1.,.86,.70) if hot else (1.,.42,.12)
            edge=(1.,1.,.94) if hot else (1.,.24,.15)
            for h in shapes:
                inside=inside_hazard(vx,vz,h)
                beat=.5+.5*math.sin(t*(24. if hot else 10.))
                edge_glow=1. if inside else .85
                edge_alpha=min(1.,(.75+.25*beat) if inside else .72)
                fill_alpha=min(.62,(.10+.30*progress)*(1.35 if inside else 1.))
                x,z=h['x'],h['z'];y=floor(x,z,archive)
                if h['shape']=='lane':
                    angle,width,length=h['angle'],h['width'],h['length']
                    cs,sn=math.cos(angle),math.sin(angle)
                    self.add('cube',(x,y,z),(width,.01,length),fill,angle,glow=.35,alpha=fill_alpha)
                    self.add('cube',(x,y+.02,z),(width*.16,.012,length*progress),edge,angle,glow=.9,alpha=.7)
                    steps=max(6,int(length*2/1.1))
                    for side in (-1,1):
                        for i in range(steps):
                            u=-1+(2*i+1)/steps
                            px=x+side*width*cs+math.sin(angle)*u*length;pz=z-side*width*sn+math.cos(angle)*u*length
                            self.add('cube',(px,floor(px,pz,archive)+.03,pz),(.06,.05,length/steps*.7),edge,angle,glow=edge_glow,alpha=edge_alpha)
                    continue
                radius=h['r'];inner=h.get('inner',0.)
                if not inner:
                    self.add('warning_disc',(x,y,z),(radius,1.,radius),fill,glow=.37,alpha=fill_alpha)
                elif abs(inner/radius-6./14.)<.06:
                    self.add('warning_ring',(x,y,z),(radius,1.,radius),fill,glow=.37,alpha=fill_alpha)
                if inner:
                    # Annulus: fill a band between the safe centre and the outer edge.
                    band=inner+(radius-inner)*progress
                    self.add('flat_ring',(x,y+.03,z),(band/1.065,.12,band/1.065),fill,glow=.8,alpha=.7)
                elif progress>.04:
                    r=radius*progress
                    self.add('flat_ring',(x,y+.03,z),(r/1.065,.12,r/1.065),fill,glow=.85,alpha=.75)
                for boundary in ((radius,inner) if inner else (radius,)):
                    count=max(16,min(72,int(math.tau*boundary/.95)))
                    for i in range(count):
                        a=math.tau*i/count
                        px,pz=x+math.sin(a)*boundary,z+math.cos(a)*boundary
                        self.add('cube',(px,floor(px,pz,archive)+.03,pz),(boundary*math.pi/count*.72,.05,.06),edge,a,
                                 glow=edge_glow,alpha=edge_alpha)
        self.ctx.enable(moderngl.BLEND)
        self.ctx.blend_func=moderngl.SRC_ALPHA,moderngl.ONE_MINUS_SRC_ALPHA
        self.scene.depth_mask=False
        self.prog['transparent_pass'] = True
        self.flush()
        self.prog['transparent_pass'] = False
        self.scene.depth_mask=True
        self.ctx.disable(moderngl.BLEND)

    def update_weather(self,snapshot,camera):
        self.weather = weather.climate(snapshot['day_time'], *camera.target[::2],
                                       self.weather_enabled and 'echo' not in snapshot)

    def render(self,snapshot,camera,effects,ui,t,dt,viewer_id=None):
        self.prepare_world()
        ctx=self.ctx
        viewer=next((pl for pl in snapshot['players'] if pl['id']==viewer_id),None)
        if viewer is None and snapshot['players']:viewer=snapshot['players'][0]
        current=crossing.stage(viewer['character']) if viewer else 'sena'
        day_time = snapshot['day_time']
        self.update_weather(snapshot,camera)
        sky = self.weather
        sun = weather.sun_direction(day_time) if self.cycle_light else SUN_DIRECTION
        for program in (self.prog,self.sky,self.volumetric_program):
            program['sun_dir'].value = tuple(sun)
        self.prog['weather'] = (sky.cloud,sky.rain,sky.mist)
        self.prog['wind'] = sky.wind
        self.prog['grass_view'] = (float(camera.target[0]), float(camera.target[2]), self.preset['grass'])
        self.prog['wake'] = (viewer['x'],viewer['z'],min(1.,viewer.get('speed',0.)/6.)) if viewer else (0.,0.,0.)
        self.sky['cover'] = sky.cloud
        self.cloud_map.use(0)
        daylight = .5 - .5*math.cos(day_time*math.tau/540.)
        dusk = .90*daylight**2 if self.cycle_light else 0.
        if viewer and current in ('signal','choice','home','done'):
            distance=math.hypot(viewer['x']-23.,viewer['z']-16.)
            fraction=max(0.,min(1.,(56.-distance)/24.))
            dusk=max(dusk,(.76 if current=='signal' else 1.)*fraction)
        if viewer and -86. < viewer['x'] < 17. and viewer['z'] > 44.:
            fade = min(17.-viewer['x'], viewer['x']+86., viewer['z']-44.)
            dusk = max(dusk, .95*min(1.,fade/18.))
        arena = snapshot.get('echo')
        if arena:
            dusk = .82
        shadows = np.zeros((12,4),dtype='f4')
        actors = [(p['x'], p['z'], p['y'], .85) for p in snapshot['players'] if not p.get('moon_flying') and not p.get('echo_active')]
        if viewer and math.hypot(viewer['x']-120., viewer['z']-142.)<70.:
            from world.gardens import resident
            for merchant in (True,False):
                x,z = resident(day_time,merchant)
                actors.append((x,z,height(x,z),.75))
        actors.extend((npc['x'],npc['z'],height(npc['x'],npc['z']),.75)
                      for npc in crossing.cast(viewer['character'] if viewer else {}))
        actors.extend((e['x'],e['z'],height(e['x'],e['z']),2.2 if e['kind'] in ('boss','final') else 1.)
                      for e in snapshot['enemies'] if e['hp']>0)
        actors.sort(key=lambda a: (a[0]-camera.target[0])**2 + (a[1]-camera.target[2])**2)
        for i,actor in enumerate(actors[:len(shadows)]):
            shadows[i] = actor
        self.prog['contact'].write(shadows.tobytes())
        if arena and arena.get('eclipse'):
            dusk = 1.
        self.prog['dusk']=dusk
        self.sky['dusk']=dusk
        self.sky['clock']=t
        self.post['portrait_lens']=bool(getattr(camera,'portrait',False))
        for texture,unit in self.material_textures:texture.use(unit)
        self.scene.use();ctx.viewport=(0,0,self.rw,self.rh);ctx.clear(.2,.3,.4)
        inverse_view=np.linalg.inv(camera.vp).T.astype('f4').tobytes()
        ctx.disable(moderngl.DEPTH_TEST)
        self.sky['inv_vp'].write(inverse_view);self.sky['eye'].value=tuple(camera.eye)
        self.skyvao.render(moderngl.TRIANGLE_STRIP)
        ctx.enable(moderngl.DEPTH_TEST)
        candidates=[]
        def near(x,z,r=120):return (x-camera.target[0])**2+(z-camera.target[2])**2<r*r
        progress = (story.INDEX[story.current(snapshot,viewer['character'])]
                    if viewer and snapshot['quest'].get('campaign') else len(story.ORDER))
        wayposts(self,viewer,t,near,candidates)
        if arena:
            echo_scene.draw(self, arena, t, candidates, eye=camera.eye)
        elif progress >= story.INDEX['starfall']:
            star_scene.draw(self,viewer,t,near,candidates,snapshot,
                            portrait=getattr(camera,'portrait',False))
        beacon_scene.draw(self,viewer,snapshot['time'],near,candidates)
        garden_scene.draw(self,viewer,snapshot,t,near,candidates,getattr(camera,'speaker',None))
        element_fx.fields(self,snapshot,t,near,candidates)
        if viewer and 'pilot_target' in snapshot:
            beacon_scene.guide(self,viewer,snapshot['pilot_target'],t)
        if dusk:
            for lx,lz in (crossing.LANDING,crossing.FAR_BANK):
                candidates.append((lx,height(lx,lz)+2.5,lz,7.,(.97,.51,.20)))
        # Soft portrait fill is attached to the dialogue camera like bounced daylight.
        if getattr(camera,'portrait',False):
            eye=camera.eye
            candidates.append((eye[0]+.72,eye[1]+.63,eye[2]-.38,5.1,(.94,.87,.79)))
        # A fourth color component marks lanterns with a downward pool of light.
        lamp_color = (1.42,.61,.18,1.)
        for x,y,z in self._haven_lamps:
            candidates.append((x,y+3.8,z,9.,lamp_color))
        tx,ty,tz=self._tower_pos
        candidates.append((tx,ty+8.75,tz,19.,(1.,.64,.26)))
        for lx,ly,lz in self._route_lamps:
            if near(lx,lz,65):candidates.append((lx,ly+1.7,lz,6.,lamp_color))
        grove_restored='grove' in snapshot['quest']['seals']
        for gx,gy,gz,is_grove in self._gate_lamps:
            if near(gx,gz,65):
                col=(.40,.92,.72) if (is_grove and grove_restored) else ((.68,.32,.92) if is_grove else (1.,.55,.20))
                candidates.append((gx,gy+3.65,gz,9.,(*col,1.)))
        for lm in LANDMARKS:
            ly=self._landmark_y[lm['id']]
            candidates.append((lm['x'],ly+2.7,lm['z'],12.,(.55,.28,.85) if lm['id'] not in snapshot['quest']['seals'] and lm['kind']!='village' else (1.,.70,.30)))
        archive=snapshot['archive']
        for bell in ARCHIVE_BELLS:
            x,z=bell['x'],bell['z']
            lit=bell['id'] in archive['bells']
            candidates.append((x,self._bell_y[bell['id']]+1.35,z,10.,(.25,.86,.76) if lit else (.63,.37,.15)))
        for projectile in snapshot['projectiles']:
            if projectile['element'] in ('water','fire','air','earth'):
                color = ELEMENTS[projectile['element']]['accent']
                candidates.append((projectile['x'],projectile['y'],projectile['z'],5.5,tuple(v*2.6 for v in color)))
        for spell in effects.spells[-8:]:
            if spell.get('element') in ('water','air','earth') and spell['kind']=='nova':
                color = ELEMENTS[spell['element']]['accent']
                power = min(1., spell['life']*2.7)
                candidates.append((spell['x'],height(spell['x'],spell['z'])+2.,spell['z'],8.,tuple(c*power*1.6 for c in color)))
            if spell.get('element')=='fire' and spell['kind'] not in ('hit','counterstrike','element_combo'):
                lightning=spell.get('art')=='ultimate'
                candidates.append((spell['x'],height(spell['x'],spell['z'])+(4. if lightning else 1.2),spell['z'],18. if lightning else 10.,(.45,.62,1.4) if lightning else (1.,.30,.045)))
        # Reserve two slots for nearby impacts so dense lantern groups cannot hide a hit.
        cx,cz = float(camera.target[0]),float(camera.target[2])
        def distance2(light):
            return (light[0]-cx)**2 + (light[2]-cz)**2
        flashes = [light for light in effects.impact_lights() if distance2(light)<24**2]
        lights = sorted(flashes,key=distance2)[:2]
        candidates.sort(key=distance2)
        lights.extend(candidates[:6-len(lights)])
        colors = [(*color,0.) if len(color)==3 else color for *_,color in lights]
        self.prog['local_lights'].write(np.array([light[:4] for light in lights],dtype='f4').tobytes())
        self.prog['light_colors'].write(np.array(colors,dtype='f4').tobytes())
        self.prog['camera_vp'].write(camera.vp.T.astype('f4').tobytes())
        self.prog['vp'].write(camera.vp.T.astype('f4').tobytes());self.prog['eye'].value=tuple(camera.eye);self.prog['clock']=t;self.prog['instanced']=False
        def lantern_mist(x,y,z,drop):
            if self.preset['fog'] and near(x,z,36):
                strength = (.075 + .16*dusk + .08*sky.mist)*self.preset['fog']
                self.sprites.add((x,y+drop*.5,z),(drop*.69,drop*.5),(1.,.52,.17),8,strength)
        for x,y,z in self._haven_lamps:
            if near(x,z):
                lantern_mist(x,y,z,3.8)
                self.add('sphere',(x,y+3.8,z),(.23,.35,.23),(1.,.60,.19),glow=1)
        if near(tx,tz,240):
            pulse=.95+.07*math.sin(t*2.4)
            self.add('sphere',(tx,ty+8.75,tz),(.52*pulse,.56*pulse,.52*pulse),(1.,.76,.34),glow=1)
        for lx,ly,lz in self._route_lamps:
            if near(lx,lz,160):
                lantern_mist(lx,ly,lz,1.7)
                self.add('sphere',(lx,ly+1.70,lz),(.20,.21,.20),(1.,.64,.22),glow=1)
        for gx,gy,gz,is_grove in self._gate_lamps:
            if near(gx,gz,140):
                sway=.08*math.sin(t*1.9+gx)
                col=(.46,.95,.76) if (is_grove and grove_restored) else ((.74,.38,.96) if is_grove else (1.,.62,.24))
                self.add('paper_lantern',(gx,gy+3.62,gz),(.26,.34,.26),col,glow=.95,roll=sway)
        if near(*GROVE_CENTER,125):
            rcol=(.48,.95,.70) if grove_restored else (.72,.34,.92)
            for rx,ry,rz,ra,tall in self._grove_runes:
                self.add('sphere',(rx-math.sin(ra)*.48,ry+tall*.58+.08*math.sin(t*2.2+rx),rz-math.cos(ra)*.48),
                         (.12,.26,.12),rcol,ra,glow=.92)
            # Gentle drifting spirit motes inside the Whispering Grove glade.
            gx,gz=GROVE_CENTER
            for i in range(12):
                a=t*.16+i*2.399;rad=5.5+10.5*((i*37%11)/11.)
                mx,mz=gx+math.cos(a)*rad,gz+math.sin(a)*rad
                self.add('sphere',(mx,height(mx,mz)+1.2+math.sin(t*1.4+i)*.65,mz),(.055,.055,.055),rcol,glow=.85)
        for lm in LANDMARKS:
            x,z=lm['x'],lm['z']
            if not near(x,z,190):continue
            y=self._landmark_y[lm['id']];col=ELEMENTS[lm['nation']]['accent'];active=lm['id'] in snapshot['quest']['seals'] or lm['kind'] in ('temple','village') or (lm['id']=='rift' and snapshot['quest']['finished'])
            if lm['kind']=='village':
                self.add('water_pool',(x,y+.15,z),(2.5,.15,2.5),(.30,.57,.61),glow=-2)
                self.add('ring',(x,y+1.8,z),(1.2,1.2,1.2),(.82,.77,.48),t*.15,.4)
            else:
                valley.shrine(self,lm,y,t,active)
                if not active:col=(.64,.27,.77)
                self.add('ring',(x,y+3.1,z),(2.2,2.2,2.2),col,0,1)
                self.add('ring',(x,y+3.1,z),(1.9,1.9,1.9),col,math.sin(t)*.12,1)
                for j in range(8):
                    a=t*.5+j*math.tau/8;self.add('sphere',(x+math.cos(a)*1.6,y+3+math.sin(a)*1.6,z),( .065,.065,.065),col,glow=1)
                self.add('flat_ring',(x,y+.8,z),(4,1,4),col,glow=.8)
        for item in snapshot['items']:
            if not near(item['x'],item['z'],85):continue
            if viewer and not collectible_available(item,snapshot['opened'],viewer['character']):continue
            valley.treasure(self,item,t)
        if near(*crossing.LANDING):waterfront(self,viewer,t,snapshot['time'],snapshot.get('ferry_chimes',{}))
        if progress >= story.INDEX['moonwake'] and near(*tidesong.SHELL):shell(self,viewer,t)
        if progress >= story.INDEX['rift'] and near(*tidesong.STONE):listening_stone(self)
        if 'tide_age' in snapshot:homecoming(self,snapshot['tide_age'])
        if 'ferry_memory' in snapshot:remembered_ferry(self,snapshot['ferry_memory'])
        for ally in snapshot['players']:
            pin = ally.get('shared_pin')
            if pin and near(*pin,100):
                x,z = pin
                y = height(x,z)
                color = ELEMENTS[ally['character']['element']]['accent']
                self.add('thin_ripple',(x,y+.19,z),(1.2,1.,1.2),color,glow=.8)
                self.add('cylinder',(x,y+1.6,z),(.026,1.56,.026),color,glow=.85)
                self.add('cube',(x,y+3.35+.14*math.sin(3*t),z),(.18,.18,.18),color,t,glow=.6,roll=.78)
        for npc in crossing.cast(viewer['character'] if viewer else {}):
            if not near(npc['x'],npc['z']):continue
            yaw=math.pi
            if viewer and math.hypot(viewer['x']-npc['x'],viewer['z']-npc['z'])<5.5:
                yaw=math.atan2(viewer['x']-npc['x'],viewer['z']-npc['z'])
            speaking=getattr(camera,'speaker',None)==npc['id']
            if speaking:yaw=camera.actor_yaw
            if 'ferry_memory' in snapshot and npc['id'] in ('sena','taro'):
                yaw=math.atan2(camera.target[0]-npc['x'],camera.target[2]-npc['z'])
            self.person({'character':{'element':npc['element']},'witness':npc['id'],'speaking':speaking,
                         'x':npc['x'],'z':npc['z'],'y':height(npc['x'],npc['z']),'yaw':yaw,'moving':False},t,True)
        for p in snapshot['players']:
            if p.get('moon_flying') or p.get('echo_active'):continue
            if getattr(camera,'portrait',False) and p is not viewer:continue
            if p is viewer and getattr(camera,'hide_viewer',False):continue
            if near(p['x'],p['z']):
                self.person(p,t)
                if MOONCALF in p['character'].get('lore',()):
                    orbit=.36*math.sin(t*.83)
                    side,back=1.80+orbit,-.80+.52*math.cos(t*.66)
                    cs,sn=math.cos(p['yaw']),math.sin(p['yaw'])
                    pos=(p['x']+side*cs+back*sn,p['y']+2.55+.31*math.sin(t*1.6),p['z']-side*sn+back*cs)
                    self.add('leviathan',pos,(.065,)*3,(1.,1.,1.),p['yaw']+math.pi+orbit,roll=orbit*.4)
        if near(ARCHIVE['x'],ARCHIVE['z']):
            self.archive_props(archive,t)
            self.add('archive_water',(0,0,0),(1,1,1),(.21,.60,.56),glow=-2)
        dangers=[]
        for e in snapshot['enemies']:
            if e['hp']<=0 or not near(e['x'],e['z']):continue
            if e['state']=='windup':dangers.append(e)
            if e['id']==KEEPER_ID:
                self.archive_keeper(e,t)
                continue
            if e['id']==GUARDIAN_ID:
                self.grove_guardian(e,t)
                continue
            x,z=e['x'],e['z'];y=standing_height(x,z,height(x,z));boss=e['kind'] in ('boss','final');s=2.2 if boss else (1.2 if e['kind']=='brute' else .8)
            wind=e['state']=='windup';charge=max(0.,1-e['timer']/windup_duration(e)) if wind else 0
            if e['flash']>0:x+=math.sin(t*75)*.12
            y-=charge*.20*s
            if boss and arena and arena.get('eclipse'):
                rune = arena['eclipse']
                charge = 1.-rune['time']/rune['limit']
            spirits.draw(self,e,x,y,z,s,t,charge,boss or near(x,z,48))
        element_fx.projectiles(self,snapshot['projectiles'],t)
        valley.animate(self,viewer,t,near,dusk)
        self.add('river',(0,0,0),(1,1,1),(.15,.62,.66),glow=-2)
        water_batches={kind:self.batches[kind][:] for kind in ('river','water_pool','archive_water','sora_stream')}
        for kind in water_batches:self.batches[kind].clear()
        self.prog['reflections']=False
        # Actual shadow maps, including animated characters and enemies.
        focus=camera.target.copy()
        lv=look_at(focus+sun*120,focus)
        shadow_radius=self.preset['shadow_radius']
        texel=2*shadow_radius/self.shadow.width
        self.prog['shadow_texel_world'] = texel
        lv[:2,3]=np.round(lv[:2,3]/texel)*texel
        ortho=np.eye(4,dtype='f4');ortho[0,0]=1/shadow_radius;ortho[1,1]=1/shadow_radius;ortho[2,2]=-2/250;ortho[2,3]=-1
        light_vp=ortho@lv;self.prog['light_vp'].write(light_vp.T.astype('f4').tobytes());self.prog['shadow_tex']=1
        shadows=bool(self.preset['shadow'])
        opaque_instances = self.upload_instances()
        opaque_instances.extend(self.ground_cover.upload(self,camera.target))
        if shadows:
            self.shadowfbo.use();ctx.viewport=(0,0,self.shadow.width,self.shadow.height);ctx.clear(depth=1.)
            self.prog['depth_only']=True;self.prog['shadow_on']=False;self.empty_shadow.use(1);self.prog['vp'].write(light_vp.T.astype('f4').tobytes())
            # Grass blades barely show in the shadow map; light presets skip them there.
            self.prog['instanced']=False;self.draw_static(light_vp,shadow=True);self.draw_instances(opaque_instances,shadow=True)
        self.scene.use();ctx.viewport=(0,0,self.rw,self.rh);self.prog['vp'].write(camera.vp.T.astype('f4').tobytes());self.prog['depth_only']=False;self.prog['shadow_on']=shadows;self.shadow.use(1)
        self.prog['instanced']=False;self.draw_static(camera.vp,camera.eye);self.draw_instances(opaque_instances)
        ctx.copy_framebuffer(self.reflection_fbo,self.scene);self.scene.use();ctx.viewport=(0,0,self.rw,self.rh)
        self.reflection_color.use(6);self.reflection_depth.use(7);self.prog['reflections']=self.preset['reflections']
        for kind,items in water_batches.items():self.batches[kind].extend(items)
        self.flush();self.prog['reflections']=False
        self.danger_pass(dangers,viewer,t)
        if not getattr(camera,'hide_viewer',False):self.flight_details(snapshot,viewer_id,t,near)
        # A nearby pickup must never obscure a speaking character or a close-up.
        if not getattr(camera,'portrait',False):
            element_fx.spells(self,effects.spells,t)
            element_fx.particles(self,effects.particles,t)
        self.flush()
        self.sprites.render(camera,t,self.scene)
        self.precipitation.draw(sky,camera,t,self.scene,self.preset['effects'],dusk)
        # Integrate real shadowed height fog at quarter resolution.
        ctx.disable(moderngl.DEPTH_TEST)
        self.reflection_depth.use(7);self.shadow.use(1)
        if self.preset['fog'] and shadows:
            self.volumetric_fbo.use();ctx.viewport=self.volumetric_fbo.viewport
            vp=self.volumetric_program;vp['depth_texture']=7;vp['shadow_map']=1;vp['inv_vp'].write(inverse_view);vp['light_vp'].write(light_vp.T.astype('f4').tobytes());vp['eye'].value=tuple(camera.eye);vp['strength']=self.preset['fog']*(1.+sky.mist*1.1)
            vp['dusk'] = dusk
            self.volumetric_vao.render(moderngl.TRIANGLE_STRIP)
        self.final_frame.use();ctx.viewport=(0,0,self.w,self.h);ctx.disable(moderngl.DEPTH_TEST)
        self.volumetric.use(8);self.post['atmosphere']=8;self.post['depth_texture']=7;self.post['focus']=camera.distance;self.post['indirect_strength']=self.preset['indirect'];self.post['post_region']=self.sky_region
        self.post['simple_post']=self.preset['simple_post']
        self.hdr.use(0);self.post['scene']=0;self.post['resolution']=(self.rw,self.rh);self.post['strength']=self.preset['bloom'];self.postvao.render(moderngl.TRIANGLE_STRIP)
        self.draw_ui(ui)

    def ui_bytes(self,ui):
        """Upload the interface without a full-screen pixel conversion every frame.

        pygame.image.tobytes reorders 4 MB of pixels on the CPU (about 20 ms on a
        laptop). Instead the surface memory is sent as-is and the GPU texture
        swizzle puts the channels in place.
        """
        if ui.get_bitsize()==32 and ui.get_pitch()==ui.get_width()*4 and ui.get_size()==self.texture.size:
            masks=ui.get_masks()
            if all(m in (0xff,0xff00,0xff0000,0xff000000) for m in masks) and len(set(masks))==4:
                order=['']*4
                for channel,mask in zip('RGBA',masks):order[(0xff,0xff00,0xff0000,0xff000000).index(mask)]=channel
                swizzle=''.join('RGBA'[order.index(channel)] for channel in 'RGBA')
                if self.texture.swizzle!=swizzle:self.texture.swizzle=swizzle
                return ui.get_buffer()
        if self.texture.swizzle!='RGBA':self.texture.swizzle='RGBA'
        return pygame.image.tobytes(ui,'RGBA')

    def draw_ui(self,ui):
        ctx=self.ctx
        if ui.get_size()!=self.texture.size:
            self.texture.release();self.texture=ctx.texture(ui.get_size(),4);self.texture.filter=(moderngl.LINEAR,moderngl.LINEAR)
        ctx.disable(moderngl.DEPTH_TEST);ctx.enable(moderngl.BLEND);ctx.blend_func=moderngl.SRC_ALPHA,moderngl.ONE_MINUS_SRC_ALPHA
        self.texture.write(self.ui_bytes(ui));self.texture.use();self.uip['tex']=0;self.uivao.render(moderngl.TRIANGLE_STRIP);ctx.disable(moderngl.BLEND)
        self.present()

    def present(self):
        ctx = self.ctx
        ctx.screen.use()
        ctx.viewport = self.display_rect()
        self.final_color.use(0)
        self.uip['present'] = True
        self.uivao.render(moderngl.TRIANGLE_STRIP)
        self.uip['present'] = False

    def display_rect(self):
        return (0, 0, *pygame.display.get_window_size())

    def pointer(self, pos):
        _, _, width, height = self.display_rect()
        ui_width, ui_height = self.texture.size
        return pos[0]*ui_width//width, pos[1]*ui_height//height

    def screenshot(self,path):
        from PIL import Image
        img=Image.frombytes('RGB',(self.w,self.h),self.final_frame.read(components=3));img.transpose(Image.Transpose.FLIP_TOP_BOTTOM).save(path)

    def capture_8k(self,snapshot,camera,effects,ui,t,path,viewer_id=None):
        """Render a 7680×4800 photo in tiles without an 8K gameplay framebuffer.

        Every tile is rasterized from the same 3D state; this is not image upscaling.
        """
        import copy
        from PIL import Image
        tiles=6;w,h=self.texture.size;full=Image.new('RGB',(w*tiles,h*tiles))
        full_ui=pygame.transform.smoothscale(ui,(w*tiles,h*tiles))
        photo_camera=copy.copy(camera);original_vp=camera.vp.copy()
        output_size = self.w, self.h
        render_size = self.rw, self.rh
        original_vp[0] *= self.aspect / (w / h)
        try:
            self.resize_output((w, h))
            if (self.rw, self.rh) != (w, h):
                self.rw, self.rh = w, h
                self.build_targets()
            for row in range(tiles):
                for col in range(tiles):
                    pygame.event.pump()
                    crop=np.eye(4,dtype='f4');crop[0,0]=tiles;crop[1,1]=tiles;crop[0,3]=tiles-1-2*col;crop[1,3]=-tiles+1+2*row
                    photo_camera.vp=crop@original_vp
                    self.sky_region=(1/tiles,1/tiles,col/tiles,(tiles-1-row)/tiles)
                    tile_ui=full_ui.subsurface((col*w,row*h,w,h))
                    self.render(snapshot,photo_camera,effects,tile_ui,t,0.,viewer_id=viewer_id)
                    tile=Image.frombytes('RGB',(w,h),self.final_frame.read(components=3)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
                    full.paste(tile,(col*w,row*h))
            full.save(path)
        finally:
            self.sky_region=(1.,1.,0.,0.)
            self.resize_output(output_size)
            if (self.rw, self.rh) != render_size:
                self.rw, self.rh = render_size
                self.build_targets()
            self.render(snapshot,camera,effects,ui,t,0.,viewer_id=viewer_id)
        return full.size
