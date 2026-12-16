"""Shared sky, precipitation and daylight for the 9-minute world clock."""
from dataclasses import dataclass
import math
import moderngl
import numpy as np


def smooth(value):
    u = min(1., max(0., value))
    return u*u*(3.-2.*u)


@dataclass(frozen=True)
class Weather:
    cloud: float = 0.
    rain: float = 0.
    snow: float = 0.
    mist: float = 0.
    wind: float = .24

    @property
    def label(self):
        if self.snow > .25:
            return 'Sneeuw'
        if self.rain > .22:
            return 'Regen'
        if self.mist > .57:
            return 'Nevel'
        return 'Bewolkt' if self.cloud > .50 else 'Helder'


# Smooth transitions across the midnight boundary, including when a room is resumed.
FRONTS = (
    (0, .13, 0., .18, .24),
    (48, .34, 0., .02, .38),
    (78, .93, .78, .38, .82),
    (106, .79, .58, .50, .59),
    (136, .36, 0., .74, .20),
    (176, .08, 0., .04, .37),
    (235, .31, 0., .17, .27),
    (286, .11, 0., .30, .32),
    (328, .54, .08, .38, .54),
    (360, 1., 1., .50, .94),
    (395, .82, .42, .62, .68),
    (420, .19, 0., .38, .25),
    (475, .43, 0., .80, .16),
    (540, .13, 0., .18, .24),
)


def climate(day_time, x, z, enabled=True):
    if not enabled:
        return Weather()
    t = day_time % 540.
    for left,right in zip(FRONTS, FRONTS[1:]):
        if t < right[0]:
            blend = smooth((t-left[0])/(right[0]-left[0]))
            cover, rain, fog, wind = (a+(b-a)*blend for a,b in zip(left[1:],right[1:]))
            break
    cold = smooth((-z-24.)/16.)*smooth((30.-x)/20.)
    dry = smooth((x-46.)/22.)*smooth((z+44.)/24.)
    dry *= smooth((math.hypot(x-120.,z-142.)-34.)/16.)
    # Rain fades at the mouth of the covered grotto.
    exposed = smooth((math.hypot(x-120.,z-170.)-3.5)/4.)
    return Weather(cover, rain*(1-cold)*(1-dry)*exposed, cold*rain, fog, wind)


def sun_direction(seconds):
    phase = seconds*math.tau/540.
    # An inclined orbit allows the moon to cast soft shadows on the opposite slope.
    angle = .671 + phase
    altitude = .34 + .29*math.sin(phase)**2
    radius = math.cos(altitude)
    return np.array((math.cos(angle)*radius,math.sin(altitude),math.sin(angle)*radius),dtype='f4')


def cloud_texture(ctx):
    """Tileable fractal density. Filtering happens once on the CPU, sampling on the GPU."""
    rng = np.random.default_rng(99)
    size = 256
    axis = np.arange(size)/size
    total = np.zeros((size,size))
    for octave in range(6):
        dim = 4 << octave
        grid = rng.normal(size=(dim,dim))
        x = axis*dim
        lo = x.astype(int)
        hi = (lo+1)%dim
        u = x-lo
        u = u*u*(3.-2.*u)
        row = grid[:,lo]*(1-u)+grid[:,hi]*u
        total += (row[lo,:]*(1-u[:,None])+row[hi,:]*u[:,None])*(.57**octave)
    data = np.clip(128+total*47, 0, 255).astype('u1')
    tex = ctx.texture((size,size),1,data.tobytes())
    tex.build_mipmaps()
    return tex


# The instance ID identifies a droplet in a wrapping world-space cell. One draw
# for a whole shower, with the terrain and moving characters providing depth.
DROP_VERT = """#version 330
uniform vec3 eye;
uniform mat4 vp;
uniform float time;
uniform float snow;
uniform vec3 right;
out vec2 uv;
out float opacity;
float seed(float i) {
    return fract(sin(i)*43758.54);
}
void main() {
    float i=float(gl_InstanceID)+1.;
    vec2 corner=vec2(gl_VertexID%2,gl_VertexID/2)*2.-1.;
    vec3 extent=vec3(42.,26.,42.);
    vec3 origin=extent*vec3(seed(i*7.7),seed(i*13.9),seed(i*3.1));
    float speed=mix(23.,2.8,snow)*(.84+.29*seed(i*11.25));
    vec3 motion=vec3(2.15*time,-speed*time,.77*time);
    motion.xz+=snow*vec2(sin(time+i),cos(.63*time+i))*.7;
    vec3 delta=mod(origin+motion-eye,extent)-extent*.5;
    float dist=length(delta);
    opacity=(1.-smoothstep(14.,21.,dist))*smoothstep(1.7,4.,dist);
    vec3 center=eye+delta;
    float size=mix(.009,.049,snow)*(.52+.65*seed(i*2.7));
    vec3 stretch=mix(vec3(-.040,.32,-.012),vec3(0.,size,0.),snow);
    gl_Position=vp*vec4(center+right*corner.x*size+stretch*corner.y,1.);
    uv=corner;
}
"""
DROP_FRAG = """#version 330
in vec2 uv;
in float opacity;
uniform float strength;
uniform float snow;
uniform float dusk;
out vec4 frag;
void main(){
    float falloff=max(0.,1.-dot(uv,uv));
    vec3 color=mix(vec3(.62,.85,.96),vec3(1.),snow)*(1.-dusk*.35);
    frag=vec4(color,opacity*strength*falloff*mix(.36,.86,snow));
}
"""


class Precipitation:
    def __init__(self, ctx):
        self.ctx = ctx
        self.program = ctx.program(vertex_shader=DROP_VERT, fragment_shader=DROP_FRAG)
        self.vao = ctx.vertex_array(self.program, [])

    def draw(self, weather, camera, clock, scene, density, dusk):
        if weather.rain+weather.snow < .015 or getattr(camera, 'portrait', False):
            return
        program = self.program
        program['vp'].write(camera.vp.T.astype('f4').tobytes())
        program['time'] = clock % 3600.
        program['dusk'] = dusk
        program['eye'] = tuple(camera.eye)
        side = np.cross(camera.target-camera.eye, (0.,1.,0.))
        program['right'] = tuple(side/max(np.linalg.norm(side),1e-5))
        self.ctx.enable(moderngl.DEPTH_TEST | moderngl.BLEND)
        self.ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
        scene.depth_mask = False
        for snow, value, count in ((0., weather.rain, 4800), (1., weather.snow, 2250)):
            if value > .01:
                program['snow'] = snow
                program['strength'] = value
                self.vao.render(moderngl.TRIANGLE_STRIP, vertices=4, instances=int(count*density))
        scene.depth_mask = True
        self.ctx.disable(moderngl.BLEND)
