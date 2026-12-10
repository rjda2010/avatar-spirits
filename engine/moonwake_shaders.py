"""Moonlit sea, glass, patinated stone and living skin for the spirit crossing."""
from engine.moonkin import SWIM
from engine.character_models import MANTLE_DYE, MANTLE_MOTION
from engine.cast_models import FACE_DYE


SEA = """#version 330
in vec2 uv;
out vec4 frag;
uniform mat4 inv_vp;
uniform mat4 vp;
uniform vec3 eye;
uniform sampler2D horizon;
uniform sampler2D mirrored;
uniform float clock, freedom;
uniform vec3 tethers[3];
float hash(vec2 p) { return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453); }
float noise(vec2 p) {
    vec2 i=floor(p),f=fract(p); f=f*f*(3.-2.*f);
    return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+1.),f.x),f.y);
}
vec3 sky(vec3 dir,float blur) {
    float a=atan(dir.x,-dir.z);
    float u=.57+a/2.50;
    u=1.-abs(mod(u,2.)-1.);
    float v=.766-asin(clamp(dir.y,-1.,1.))*1.77;
    vec3 plate=textureLod(horizon,vec2(u,clamp(v,.003,.995)),blur).rgb;
    vec3 c=pow(plate,vec3(2.2));
    float curtains=.24+.095*sin(a*4.8+.5)+.037*sin(a*16.+clock*.055);
    float veil=exp(-abs(dir.y-curtains)*13.)*smoothstep(.02,.22,dir.y);
    float rays=.42+.58*noise(vec2(a*163.+clock*.19,dir.y*3.));
    c+=vec3(.024,.14,.11)*veil*rays*(.21+freedom*.79);
    return c;
}
void main() {
    vec4 farPoint=inv_vp*vec4(uv*2.-1.,1.,1.);
    vec3 ray=normalize(farPoint.xyz/farPoint.w-eye);
    gl_FragDepth=1.;
    if(ray.y>=-.001) { frag=vec4(sky(ray,0.),1.); return; }
    float travel=-eye.y/ray.y;
    vec3 p=eye+ray*travel;
    float farFade=smoothstep(160.,1080.,travel);
    vec2 w=p.xz;
    float t=clock;
    float fine=1.-smoothstep(.36,2.5,max(fwidth(w.x),fwidth(w.y)));
    w+=vec2(sin(w.y*.041+t*.16),cos(w.x*.033-t*.22))*1.7;
    float swell=sin(dot(w,vec2(.106,.073))+t*.82)+.56*sin(dot(w,vec2(-.19,.116))-t*.93);
    float mid=sin(dot(w,vec2(.63,.41))+t*1.43+swell)+.53*sin(dot(w,vec2(-.57,.78))-t*1.31);
    float chop=mix(.5,noise(w*vec2(.92,.55)+vec2(t*.46,-t*.28)),fine);
    vec2 slope=vec2(.024*swell+.020*mid*fine, .029*cos(dot(w,vec2(.093,.132))+t)+.020*sin(w.y*.76+mid)*fine);
    slope+=(chop-.5)*vec2(.056,.064);
    vec3 n=normalize(vec3(slope.x,1.,slope.y));
    vec3 r=reflect(ray,n); r.y=max(.01,r.y);
    float fres=.11+.73*pow(1.-clamp(dot(n,-ray),0.,1.),3.);
    vec3 water=mix(vec3(.010,.047,.064)*(1.+swell*.10),sky(normalize(r),1.4),fres);
    vec3 moonDir=normalize(vec3(.57,.33,-1.));
    float silver=pow(max(0.,dot(r,moonDir)),120.);
    water+=vec3(.31,.40,.46)*silver*(.18+.70*chop);
    vec2 refUV=clamp(uv+slope*(.029+.019*(1.-farFade)),.001,.999);
    vec4 mirror=texture(mirrored,refUV)*.48+texture(mirrored,refUV+slope*.030)*.29+texture(mirrored,refUV-slope*.026)*.23;
    water=mix(water,mirror.rgb*vec3(.60,.79,.84)+vec3(.007,.021,.029),mirror.a*(.54+.38*fres));
    float lines=sin(w.x*.67+w.y*.31+swell*1.7+t*.41);
    float thread=smoothstep(.965,.999,lines)*smoothstep(.48,.85,chop);
    water+=vec3(.018,.065,.071)*thread*fine;
    for(int i=0;i<3;i++) {
        float age=tethers[i].z;
        if(age>=0. && age<6.) {
            float delta=(distance(p.xz,tethers[i].xy)-age*26.)/(1.+age*.65);
            float wake=exp(-delta*delta)*exp(-age*.48);
            water+=vec3(.07,.75,.59)*wake*(.35+chop);
        }
    }
    water=mix(water,sky(normalize(vec3(ray.x,0.,ray.z)),1.),smoothstep(.0,1.,farFade));
    if(travel<1100.) {
        vec4 clip=vp*vec4(p,1.);
        gl_FragDepth=clamp(clip.z/clip.w*.5+.5,0.,1.);
    }
    frag=vec4(water,1.);
}
"""


OBJECT_VERT = """#version 330
in vec3 in_pos,in_normal,in_color;
in float in_surface;
in vec3 i_pos,i_scale,i_color;
in float i_yaw,i_pitch,i_roll,i_glow,i_alpha;
uniform mat4 vp;
uniform float clock;
out vec3 loc,world,nrm,color;
out float mat,light,opacity;
""" + SWIM + MANTLE_MOTION + """
vec3 rotate(vec3 p) {
    float a=cos(i_pitch),b=sin(i_pitch),c=cos(i_roll),d=sin(i_roll);
    p=vec3(p.x,p.y*a-p.z*b,p.y*b+p.z*a);
    p=vec3(p.x*c-p.y*d,p.x*d+p.y*c,p.z);
    float e=cos(i_yaw),f=sin(i_yaw);
    return vec3(p.x*e+p.z*f,p.y,-p.x*f+p.z*e);
}
void main() {
    loc=in_pos; mat=in_surface;
    vec3 p=in_pos,n=in_normal;
    if(mat>=26. && mat<30.)p=mantlePosition(p,clock);
    if(mat>=21. && mat<=25.) {
        p=swim(loc,clock);
        vec3 dx=swim(loc+vec3(.04,0,0),clock)-p;
        vec3 dy=swim(loc+vec3(0,.04,0),clock)-p;
        vec3 dz=swim(loc+vec3(0,0,.04),clock)-p;
        n=normalize(cross(dy,dz)*n.x+cross(dz,dx)*n.y+cross(dx,dy)*n.z);
    }
    world=i_pos+rotate(p*i_scale);
    nrm=rotate(n/max(abs(i_scale),vec3(.0001)));
    color=in_color*i_color; light=i_glow; opacity=i_alpha;
    gl_Position=vp*vec4(world,1.);
}
"""

OBJECT_FRAG = """#version 330
in vec3 loc,world,nrm,color;
in float mat,light,opacity;
uniform vec3 eye;
uniform sampler2D stone;
uniform sampler2D rock_normal,skin_map;
uniform float clock,freedom;
out vec4 frag;
""" + MANTLE_DYE + FACE_DYE + """
float hash(vec2 p) { return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453); }
void main() {
    vec3 n=normalize(nrm),v=normalize(eye-world),l=normalize(vec3(-.46,.78,.40));
    vec3 base=pow(max(color,vec3(0.)),vec3(2.0));
    if(mat>=26. && mat<30.)base=pow(mantleDye(color,loc,mat),vec3(2.0));
    if(mat>=30. && mat<37.)base=pow(paintedFace(color,loc,mat,clock),vec3(2.0));
    vec3 emit=vec3(0.);
    float gloss=.11, rough=27.;
    if(mat>=21. && mat<=25.) {
        float along=clamp((loc.z+13.5)/30.5,0.,1.);
        float center=.46*sin(along*4.2)-.25;
        float angle=atan(loc.x*.81,loc.y-center);
        float body=step(mat,21.5);
        if(body>.5) {
            float uvY=abs(angle)/3.14159;
            vec3 skin=texture(skin_map,vec2(.015+.97*along,.017+.967*uvY)).rgb;
            base=pow(skin,vec3(1.90))*.92;
            float throat=smoothstep(.62,.84,uvY)*(1.-smoothstep(.35,.75,along));
            base*=1.-throat*pow(.5+.5*cos(angle*39.+loc.z*.14),6.)*.24;
            float veins=smoothstep(.19,.50,skin.g-skin.r*.64)*(1.-smoothstep(.67,.86,uvY));
            emit+=skin*vec3(.23,.91,.85)*veins*(.69+.31*sin(clock*1.2-loc.z*.42))*(.8+.4*freedom);
        }
        if(mat>21.5 && mat<22.5) {
            vec2 finUV=vec2(.4+loc.z*.024,.37+abs(loc.x)*.019);
            vec3 pigment=texture(skin_map,clamp(finUV,.01,.99)).rgb;
            base=mix(base,pow(pigment,vec3(1.85)),.60);
            emit+=base*vec3(.10,.34,.32);
        }
        if(mat>22.5 && mat<23.5) emit+=color*vec3(.24,.69,.63);
        if(mat>23.5 && mat<24.5) emit+=color*vec3(1.3,.72,.27);
        gloss=.24; rough=48.;
    } else if(abs(light+2.)<.1) {
        vec3 blend=pow(abs(n),vec3(4.)); blend/=max(.001,blend.x+blend.y+blend.z);
        vec3 tex=texture(stone,world.zy*.17).rgb*blend.x+texture(stone,world.xz*.17).rgb*blend.y+texture(stone,world.xy*.17).rgb*blend.z;
        vec3 wrinkle=texture(rock_normal,world.zy*.17).rgb*blend.x+texture(rock_normal,world.xz*.17).rgb*blend.y+texture(rock_normal,world.xy*.17).rgb*blend.z;
        n=normalize(n+vec3(wrinkle.x-.5,wrinkle.y-.5,wrinkle.x-.5)*.43);
        float cracks=.78+.22*smoothstep(.05,.35,abs(sin(world.y*1.93+sin(world.x*.14+world.z*.16))));
        base*=pow(tex*1.52,vec3(1.6))*cracks;
        base=mix(base,base*vec3(.74,1.16,.91),smoothstep(.48,.93,n.y));
        base*=mix(.49,1.,smoothstep(.1,3.1,world.y));
        gloss=.10; rough=25.;
    } else if(light< -4.5 && light> -5.5) {
        gloss=.65; rough=42.;
    }
    float diffuse=max(0.,dot(n,l));
    float rim=pow(1.-abs(dot(n,v)),2.6);
    float skyRim=.28+.72*max(.0,dot(n,normalize(vec3(.57,.53,-.64))));
    vec3 c=base*(vec3(.18,.31,.39)+vec3(1.10,1.07,.88)*diffuse);
    c+=vec3(.51,.83,.85)*gloss*pow(max(0.,dot(n,normalize(l+v))),rough);
    c+=vec3(.12,.43,.43)*rim*skyRim*(mat>=21. && mat<=25.?1.75:.62);
    c+=emit+color*max(0.,light)*2.4;
    float dist=length(eye-world);
    float mist=1.-exp(-dist*(.0025+.0036*exp(-max(0.,world.y)*.064)));
    c=mix(c,vec3(.073,.123,.174),mist*.88);
    if(world.y<-.03)discard;
    frag=vec4(c,opacity);
}
"""


POST = """#version 330
in vec2 uv; out vec4 frag;
uniform sampler2D scene;
uniform vec2 pixel;
uniform float surge;
void main() {
    vec3 c=texture(scene,uv).rgb, bloom=vec3(0.);
    vec3 luma=vec3(.2126,.7152,.0722);
    float nw=dot(texture(scene,uv+pixel*vec2(-1,1)).rgb,luma),ne=dot(texture(scene,uv+pixel).rgb,luma);
    float sw=dot(texture(scene,uv-pixel).rgb,luma),se=dot(texture(scene,uv+pixel*vec2(1,-1)).rgb,luma);
    float hi=max(max(nw,ne),max(sw,se)),lo=min(min(nw,ne),min(sw,se));
    if(hi-lo>max(.025,hi*.13)) {
        vec2 edge=vec2(sw+se-nw-ne,nw+sw-ne-se);
        edge=clamp(edge/(min(abs(edge.x),abs(edge.y))+.035+.04*hi),vec2(-5.),vec2(5.))*pixel;
        c=mix(c,(texture(scene,uv+edge*.18).rgb+texture(scene,uv-edge*.18).rgb)*.5,.8);
    }
    for(int i=0;i<8;i++) {
        float a=float(i)*.785398;
        vec2 axis=vec2(cos(a),sin(a))*pixel;
        bloom+=max(vec3(0.),texture(scene,uv+axis*4.).rgb-.86)*.050;
        bloom+=max(vec3(0.),texture(scene,uv+axis*11.).rgb-1.)*.032;
    }
    float edge=smoothstep(.24,.72,length(uv-.5));
    vec2 offset=(uv-.5)*surge*edge*.019;
    c=mix(c,texture(scene,uv-offset).rgb,.20*surge*edge)+bloom;
    c*=1.-.13*edge;
    c=clamp((c*(2.51*c+.03))/(c*(2.43*c+.59)+.14),0.,1.);
    frag=vec4(pow(c,vec3(1./2.2)),1.);
}
"""
