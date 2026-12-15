"""OpenGL 3.3 material, sky, and post-processing shaders."""
from engine.moonkin import SWIM
from engine.character_models import MANTLE_DYE, MANTLE_MOTION
from engine.cast_models import FACE_DYE

VERT='''#version 330
in vec3 in_pos; in vec3 in_normal; in vec3 in_color;in float in_surface;
in vec3 i_pos; in vec3 i_scale; in float i_yaw; in float i_pitch; in float i_roll; in vec3 i_color; in float i_glow; in float i_alpha;
uniform mat4 vp;uniform mat4 light_vp;uniform float clock;uniform bool instanced;
out vec3 normal;out vec3 color;out vec3 world;out float glow;out float alpha;out float material;out float surface;out vec3 local_pos;out vec4 shadow_coord;
'''+SWIM+MANTLE_MOTION+'''
void main(){vec3 p=in_pos;vec3 n=in_normal;
if(in_surface>=21. && in_surface<=25.)p=swim(p,clock);
if(in_surface>=26. && in_surface<30.)p=mantlePosition(p,clock);
if(in_surface>=30. && in_surface<37. && i_glow< -19.){
 float voice=.29+.71*max(0.,.65*sin(clock*9.)+.35*sin(clock*16.5));
 float jaw=(1.-smoothstep(-.11,-.043,p.y))*smoothstep(.02,.14,p.z);
 p.y-=jaw*voice*.012;p.z-=jaw*voice*.005;
}
if(instanced){p*=i_scale;n/=max(abs(i_scale),vec3(.001));
float cx=cos(i_pitch),sx=sin(i_pitch),cz=cos(i_roll),sz=sin(i_roll);
p=vec3(p.x,p.y*cx-p.z*sx,p.y*sx+p.z*cx);n=vec3(n.x,n.y*cx-n.z*sx,n.y*sx+n.z*cx);
p=vec3(p.x*cz-p.y*sz,p.x*sz+p.y*cz,p.z);n=vec3(n.x*cz-n.y*sz,n.x*sz+n.y*cz,n.z);
if(i_glow<-.5 && i_glow> -1.5){
 float tip=pow(in_pos.y,2.);
 p.x+=sin(clock*1.65+i_pos.x*.38+i_pos.z*.29)*tip*.20;
 p.z+=cos(clock*1.4+i_pos.x*.22+i_pos.z*.34)*tip*.11;
}
float c=cos(i_yaw),s=sin(i_yaw);p=vec3(p.x*c+p.z*s,p.y,-p.x*s+p.z*c);n=vec3(n.x*c+n.z*s,n.y,-n.x*s+n.z*c);p+=i_pos;color=in_color*i_color;glow=max(0.,i_glow);alpha=i_alpha;}
else{color=in_color;glow=0.;alpha=1.;}
local_pos=instanced && in_surface<21. ? in_pos*i_scale : in_pos;surface=in_surface;if(instanced && i_glow< -2.5 && in_surface<21.)surface=abs(i_glow)+2.;
if(surface>9.5 && surface<10.5) {
 p.x+=sin(clock*.93+p.y*.36+p.z*.31)*.09;
 p.z+=cos(clock*.8+p.x*.24+p.y*.30)*.07;
}
material=instanced ? i_glow : 0.;world=p;normal=n;shadow_coord=light_vp*vec4(p,1.);gl_Position=vp*vec4(p,1.);}'''

SKY_ENVIRONMENT = '''
uniform sampler2D sky_radiance;
uniform vec3 sun_dir;
vec3 environment(vec3 direction) {
 vec2 heading=normalize(sun_dir.xz);
 float side=dot(direction.xz,heading)/max(.001,length(direction.xz));
 float latitude=asin(clamp(direction.y,-1.,1.))-.245*max(0.,side);
 vec2 uv=vec2(atan(direction.z,direction.x)/6.2831853+.5,.5-latitude/3.14159265);
 return texture(sky_radiance,uv).rgb;
}
'''

FRAG='''#version 330
in vec3 normal;in vec3 color;in vec3 world;in float glow;in float alpha;in float material;in float surface;in vec3 local_pos;in vec4 shadow_coord;
uniform vec3 eye;uniform float clock;uniform bool shadow_on;uniform bool depth_only;uniform sampler2D shadow_tex;uniform sampler2D ground_color;uniform sampler2D ground_normal;uniform sampler2D rock_color;uniform sampler2D rock_normal;
uniform sampler2D reflected_scene;uniform sampler2D opaque_depth;uniform mat4 camera_vp;
uniform sampler2DArray material_color;uniform sampler2DArray material_normal;uniform sampler2D leaf_map;
uniform sampler2D moonkin_skin;
uniform sampler2D wardrobe_art;
uniform vec2 trail_ends[7];uniform vec3 archive_land;
uniform float dusk;
uniform vec4 local_lights[6];uniform vec3 light_colors[6];
uniform bool reflections;out vec4 frag;
'''+SKY_ENVIRONMENT+MANTLE_DYE+FACE_DYE+'''
float hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
float noise(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x),f.y);}
const float PI=3.14159265;
float distributionGGX(float nh,float rough){float a=rough*rough;float a2=a*a;float d=nh*nh*(a2-1.)+1.;return a2/max(PI*d*d,.0001);}
float geometrySchlick(float nv,float rough){float k=(rough+1.);k=k*k/8.;return nv/(nv*(1.-k)+k);}
vec3 fresnelSchlick(float hv,vec3 f0){return f0+(1.-f0)*pow(clamp(1.-hv,0.,1.),5.);}
float linearDepth(float d){float z=d*2.-1.;return (2.*.12*550.)/(550.+.12-z*(550.-.12));}
vec3 reflectWater(vec3 n,vec3 fallback){
if(!reflections)return fallback;
vec3 ray=reflect(normalize(world-eye),n);vec3 hit=world+n*.15;vec3 reflected=fallback;
for(int i=0;i<24;i++){
 hit+=ray*(.7+float(i)*.15);vec4 clip=camera_vp*vec4(hit,1.);vec3 screen=clip.xyz/clip.w*.5+.5;
 if(clip.w<=0. || screen.x<.01 || screen.x>.99 || screen.y<.01 || screen.y>.99)break;
 float depth=texture(opaque_depth,screen.xy).r;
 float delta=linearDepth(screen.z)-linearDepth(depth);
 if(delta>0. && delta<1.6 && depth<.99995){
 float fade=smoothstep(0.,.12,screen.x)*smoothstep(0.,.12,1.-screen.x)*smoothstep(0.,.12,screen.y)*smoothstep(0.,.12,1.-screen.y);
 reflected=mix(fallback,texture(reflected_scene,screen.xy).rgb,fade*.85);break;}
}
return reflected;}
vec3 mappedNormal(vec3 base, vec2 uv, vec3 sampleNormal, float strength) {
 vec3 du=dFdx(world), dv=dFdy(world);
 vec2 tu=dFdx(uv), tv=dFdy(uv);
 float determinant=tu.x*tv.y-tu.y*tv.x;
 if(abs(determinant)<1.e-7) return base;
 vec3 tangent=normalize((du*tv.y-dv*tu.y)*sign(determinant));
 tangent=normalize(tangent-base*dot(base,tangent));
 vec3 bitangent=normalize((dv*tu.x-du*tv.x)*sign(determinant));
 return normalize(base+strength*(tangent*sampleNormal.x+bitangent*sampleNormal.y));
}
float trailDistance(vec2 p){
 float distanceToPath=999.;
 for(int i=0;i<7;i++){
  vec2 end=trail_ends[i];float along=clamp(dot(p,end)/dot(end,end),0.,1.);
  distanceToPath=min(distanceToPath,length(p-along*end));
 }
 return distanceToPath;
}
void main(){
bool foliage=surface>9.5 && surface<10.5;
vec4 leaf=vec4(1.);
if(foliage) {
 leaf=texture(leaf_map,color.rg);
 if(leaf.a<.43) discard;
}
if(depth_only){frag=vec4(1.);return;}
vec3 n=normalize(normal);vec3 texcolor=vec3(1.);vec3 tint=color;
float roughness=.85;
if(surface>.5 && surface<1.5){
 vec2 p=world.xz;
 vec2 uv=p*.38;
 float variation=noise(p*.061+17.);
 float track=1.-smoothstep(1.0,2.70,trailDistance(p-vec2(0.,12.))+(noise(p*.62)-.5)*1.1);
 float winter=(1.-smoothstep(-47.,-25.,p.y+variation*7.))*(1.-smoothstep(8.,28.,p.x));
 float dry=smoothstep(46.,66.,p.x+variation*9.)*smoothstep(-45.,-24.,p.y);
 float textureMix=clamp(variation*.65+track*.71+dry*.46-.15,0.,1.);
 vec3 grass=texture(ground_color,p*.29).rgb*vec3(.83,.97,.76);
 vec3 dirt=texture(material_color,vec3(uv,0.)).rgb*vec3(1.13,1.01,.88);
 vec3 snow=texture(material_color,vec3(p*.27,3.)).rgb;
 snow*=vec3(.96,.99,1.03);
 float snowCover=winter*clamp(.26+variation*.85-track*.52,0.,1.)*smoothstep(.47,.90,n.y);
 texcolor=mix(mix(grass,dirt,textureMix),snow,snowCover);
 texcolor*=mix(vec3(.89,.93,.83),vec3(1.06,1.04,.95),variation);
 if(dry>.005) {
  vec3 basalt=texture(rock_color,p*.37).rgb;
  float value=dot(basalt,vec3(.28,.56,.16));
  vec3 ash=vec3(value)*mix(vec3(.51,.49,.48),vec3(.73,.54,.40),variation);
  texcolor=mix(texcolor,ash,dry);
 }
 float wet=1.-smoothstep(20.,35.,length(p-archive_land.xz));
 if(wet>.03){
  vec3 courtyard=texture(material_color,vec3(p*.33,4.)).rgb*vec3(.76,.84,.82);
  texcolor=mix(texcolor,courtyard,wet*.81);
 }
 // Haven's lantern plaza has warm weathered flagstones around the reflecting pool.
 float havenDist=length(p-vec2(0.,12.));
 float plaza=1.-smoothstep(6.2,11.5,havenDist+(noise(p*.42)-.5)*2.1);
 if(plaza>.02){
  vec3 flags=texture(material_color,vec3(p*.42,4.)).rgb*vec3(1.06,1.00,.88);
  texcolor=mix(texcolor,flags,plaza*.68);
 }
 // The Whispering Grove glade shifts to deep emerald moss and shady humus.
 float groveMask=1.-smoothstep(13.,31.,length(p-vec2(-65.,48.))+(noise(p*.22)-.5)*5.);
 if(groveMask>.02){
  vec3 mossFloor=mix(dirt*vec3(.72,.84,.64),grass*vec3(.56,.90,.62),clamp(.35+variation*.6,0.,1.));
  texcolor=mix(texcolor,mossFloor,groveMask*.72);
 }
 // Damp dark soil and wet stones along the riverbanks.
 float riverDist=abs(p.x-(34.+8.*sin(p.y*.022)));
 float bank=1.-smoothstep(3.4,7.4,riverDist+(noise(p*.55)-.5)*1.2);
 if(bank>.02){
  vec3 dampEarth=texture(material_color,vec3(p*.40,0.)).rgb*vec3(.58,.62,.54);
  texcolor=mix(texcolor,dampEarth,bank*.58);
 }
 vec3 grassNormal=texture(ground_normal,p*.29).rgb;
 vec3 rough=texture(material_normal,vec3(uv,0.)).rgb;
 vec3 snowNormal=texture(material_normal,vec3(p*.27,3.)).rgb;
 vec3 nm=mix(mix(grassNormal,rough,textureMix),snowNormal,snowCover)*2.-1.;
 if(plaza>.05)nm=mix(nm,texture(material_normal,vec3(p*.42,4.)).rgb*2.-1.,plaza*.65);
 n=mappedNormal(n,uv,nm,.48);
 roughness=mix(mix(.86,.64,snowCover),.50,wet);
 roughness=mix(roughness,.68,plaza*.6);
 roughness=mix(roughness,.34,bank*.75);
}else if(surface>1.5 && surface<2.5){
 vec2 uv=abs(n.x)>abs(n.z)?world.zy*vec2(.72,.29):world.xy*vec2(.72,.29);
 texcolor=texture(material_color,vec3(uv,1.)).rgb*1.38;
 n=mappedNormal(n,uv,texture(material_normal,vec3(uv,1.)).rgb*2.-1.,.60);
 roughness=.66;
}else if(surface>3.5 && surface<4.5){
 vec3 w=pow(abs(n),vec3(5.));w/=dot(w,vec3(1.));
 float scale=mix(.43,.13,smoothstep(4.,32.,world.y));
 vec2 uvx=world.zy*scale,uvy=world.xz*scale,uvz=world.xy*scale;
 vec3 stone=texture(rock_color,uvx).rgb*w.x+texture(rock_color,uvy).rgb*w.y+texture(rock_color,uvz).rgb*w.z;
 float crevice=smoothstep(.16,.58,dot(stone,vec3(.3,.5,.2)));
 texcolor=stone*(.92+.34*crevice);
 float moss=smoothstep(.35,.68,noise(world.xz*.17)+n.y*.26);
 float inGrove=1.-smoothstep(18.,38.,length(world.xz-vec2(-65.,48.)));
 texcolor*=mix(vec3(1.06,1.01,.93),mix(vec3(.76,.87,.62),vec3(.52,.78,.48),inGrove),moss);
 vec2 uv=abs(n.x)>abs(n.z)?uvx:uvz;
 if(abs(n.y)>.72)uv=uvy;
 n=mappedNormal(n,uv,texture(rock_normal,uv).rgb*2.-1.,.42);
 roughness=mix(.64,.82,moss);
}else if(surface>8.5 && surface<9.5){
 vec2 uv=world.xz*.95;
 texcolor=texture(material_color,vec3(uv,2.)).rgb*.78;
 n=mappedNormal(n,uv,texture(material_normal,vec3(uv,2.)).rgb*2.-1.,.40);
 roughness=.54;
}else if(surface>15.5 && surface<17.5){
 vec3 w=pow(abs(n),vec3(5.));w/=dot(w,vec3(1.));
 vec2 uvx=world.zy*.31,uvy=world.xz*.34,uvz=world.xy*.31;
 texcolor=texture(material_color,vec3(uvx,4.)).rgb*w.x+
          texture(material_color,vec3(uvy,4.)).rgb*w.y+
          texture(material_color,vec3(uvz,4.)).rgb*w.z;
 float damp=noise(world.xz*.68+world.y*.84);
 texcolor*=mix(vec3(.75,.82,.82),vec3(1.14,1.16,1.10),damp);
 vec2 uv=abs(n.x)>abs(n.z)?uvx:uvz;
 if(abs(n.y)>.68)uv=uvy;
 n=mappedNormal(n,uv,texture(material_normal,vec3(uv,4.)).rgb*2.-1.,.62);
 roughness=surface>16.5 ? .48+damp*.15 : .68+damp*.15;
}
if(foliage) {
 tint=leaf.rgb*color.b;
 if(!gl_FrontFacing)n=-n;
 n=normalize(n*.63+vec3(0,.55,0));
 roughness=.82;
}
if(surface>10.5 && surface<11.5){
 if(!gl_FrontFacing)n=-n;
 n=normalize(n+vec3(0,.52,0));
}
vec3 lightdir=sun_dir;
float nd=max(0.,dot(n,lightdir));
float shadow=1.;vec3 sc=shadow_coord.xyz/shadow_coord.w*.5+.5;
if(shadow_on && sc.x>.002 && sc.x<.998 && sc.y>.002 && sc.y<.998 && sc.z<1.){
shadow=0.;vec2 ts=1./vec2(textureSize(shadow_tex,0));float bias=max(.00022,.00087*(1.-nd));
for(int x=-1;x<=1;x++)for(int y=-1;y<=1;y++)shadow+=sc.z-bias<=texture(shadow_tex,sc.xy+vec2(x,y)*ts).r ? 1. : .04;shadow/=9.;}
float tex=noise(world.xz*2.4)*.055+noise(world.xz*.20)*.035;
vec3 base=tint*(.96+tex)*texcolor;float metallic=0.;
if(surface>=26. && surface<30.)base=mantleDye(base,local_pos,surface);
if(surface>=30. && surface<37.){base=paintedFace(base,local_pos,surface,clock);roughness=.68;}
if(surface>=21. && surface<21.5){
 float along=clamp((local_pos.z+13.5)/30.5,0.,1.);
 float v=abs(atan(local_pos.x*.81,local_pos.y-.46*sin(along*4.2)+.25))/3.14159;
 base=texture(moonkin_skin,vec2(.015+.97*along,.017+.967*v)).rgb;
}
if(surface>2.5 && surface<3.5){float leaves=noise(world.xy*9.)*noise(world.zy*9.);base*=.86+leaves*.55;roughness=.67;}
bool sail=surface>17.5 && surface<18.5;
if(sail && !gl_FrontFacing)n=-n;
if((surface>4.5 && surface<5.5) || sail){
 vec2 uv=local_pos.xy+local_pos.zy*.25;
 vec2 grain=uv*vec2(650.,720.);
 float thread1=sin(grain.x)*(1.-smoothstep(.9,3.0,fwidth(grain.x)));
 float thread2=sin(grain.y)*(1.-smoothstep(.9,3.0,fwidth(grain.y)));
 float weave=thread1*thread2*.080;
 float fleck=noise(uv*166.)*.078+noise(uv*32.)*.055;
 float dye=.93+fleck+.022*sin(uv.y*153.+2.*sin(uv.x*25.));
 base*=dye+weave;n=normalize(n+vec3(thread1*.022,thread2*.023,0.));roughness=.91;
}
if((surface>4.5 && surface<5.5) || (surface>=26. && surface<30.)){
 vec2 uv=local_pos.xy*vec2(2.8,2.1)+local_pos.zy*vec2(.52,.0);
 vec2 folds=.5-.5*cos(6.28318*uv);
 vec3 brocade=texture(wardrobe_art,(vec2(5.,745.)+folds*vec2(112.,167.))/vec2(1536.,1024.)).rgb;
 float pile=clamp(dot(brocade,vec3(.26,.54,.20))*2.7,.55,1.35);
 float thread=smoothstep(.02,.24,brocade.r-brocade.b)*smoothstep(.30,.67,brocade.r);
 base*=.71+.34*pile;
 base=mix(base,vec3(.66,.526,.31),thread*.61);
}
if(surface>5.5 && surface<6.5){
 float pores=noise(local_pos.xy*170.+local_pos.zy*80.);
 base*=.97+pores*.06;n=normalize(n+vec3((pores-.5)*.065,0.,(noise(local_pos.zy*140.)-.5)*.065));roughness=.57;
}
if(surface>6.5 && surface<7.5){
 float patina=noise(local_pos.xz*41.);metallic=.78;roughness=.28+patina*.25;
 base=mix(base,vec3(.19,.24,.17),smoothstep(.65,.88,patina)*.4);
}
if(surface>7.5 && surface<8.5){
 float stains=noise(world.xy*1.7)*noise(world.zy*2.9);base*=.78+stains*.34;
 float cracks=smoothstep(.84,.91,noise(world.xy*48.));base*=1.-cracks*.18;roughness=.96;
}
if(surface>12.5 && surface<13.5) {
 float grain=local_pos.x*426.+local_pos.z*86.+local_pos.y*78.+3.2*sin(local_pos.y*22.);
 float strands=.91+.10*sin(grain)*(1.-smoothstep(.9,3.2,fwidth(grain)))+.055*noise(local_pos.xy*102.);
 base*=strands;
 roughness=.78;
}
if(surface>13.5 && surface<14.5) {
 vec2 folded=.5-.5*cos(6.28318*(local_pos.xy*2.7+local_pos.zy*.47));
 vec3 patina=texture(wardrobe_art,(vec2(744.,827.)+folded*vec2(74.,136.))/vec2(1536.,1024.)).rgb;
 base*=.73+.64*dot(patina,vec3(.30,.58,.12))+.11*noise(local_pos.xy*180.+local_pos.zy*46.);
 roughness=.59;
}
if(surface>14.5 && surface<15.5) {
 float fold=noise(local_pos.xz*4.+vec2(local_pos.y*.76,local_pos.y*.25));
 base*=.60+.42*fold;
 roughness=.71;
}
base=pow(max(base,vec3(0.)),vec3(2.2));
vec3 viewdir=normalize(eye-world);vec3 halfdir=normalize(viewdir+lightdir);
float nv=max(.001,dot(n,viewdir)),nh=max(.001,dot(n,halfdir)),hv=max(.001,dot(halfdir,viewdir));
vec3 f0=mix(vec3(.04),base,metallic);vec3 F=fresnelSchlick(hv,f0);
float D=distributionGGX(nh,roughness);float G=geometrySchlick(nv,roughness)*geometrySchlick(nd,roughness);
vec3 specular=(D*G*F)/max(4.*nv*nd,.001);
vec3 diffuse=(1.-F)*(1.-metallic)*base/PI;
vec3 sunlight=vec3(1.30,.95,.61)*3.90;
sunlight=mix(sunlight,vec3(.34,.52,.85)*.92,dusk);
vec3 ambient=base*mix(vec3(.13,.16,.19),vec3(.29,.40,.52),n.y*.5+.5);
ambient*=mix(vec3(1.),vec3(.38,.56,.88),dusk);
vec3 c=ambient+(diffuse+specular)*sunlight*nd*shadow;
// Local emissive sources illuminate cloth, architecture, and the ground.
for(int i=0;i<6;i++){
 vec3 L=local_lights[i].xyz-world;float dist=length(L);float radius=local_lights[i].w;
 float attenuation=pow(clamp(1.-dist/max(radius,.01),0.,1.),2.);
 float diffusePoint=max(.15,dot(n,normalize(L)));c+=base*light_colors[i]*attenuation*diffusePoint*(1.55+.75*dusk);
}
// Thin skin and leaves admit warm back-scattered light.
if(surface>5.5 && surface<6.5)c+=base*vec3(.23,.10,.06)*pow(max(0.,dot(-n,lightdir)),2.);
if(foliage || (surface>10.5 && surface<11.5))c+=base*vec3(.52,.46,.18)*max(0.,dot(-n,lightdir))*(.17+.73*shadow);
if(sail)c+=base*vec3(.39,.30,.15)*max(0.,dot(-n,lightdir))*(.30+.70*shadow);
float rim=pow(1.-max(dot(viewdir,n),0.),3.)*nd;c+=base*rim*.13;c=mix(c,color*3.1,glow);
if(surface>36.5 && surface<37.5){
 float a=atan(local_pos.x,local_pos.z);
 float rib=smoothstep(.075,.19,abs(sin(a*8.)));
 float hoop=smoothstep(.075,.18,abs(sin(local_pos.y*10.+.37)));
 float center=(1.-abs(local_pos.y)*.49)*(.53+.47*rib)*(.78+.22*hoop);
 c=vec3(1.42,.49,.095)*center*(1.+.036*sin(clock*3.+world.x));
}
if(surface>=21. && surface<=25.){
 float edge=pow(1.-abs(dot(n,viewdir)),2.6);
 c+=vec3(.08,.47,.42)*edge;
 if(surface>22.5 && surface<24.5)c+=color*.95;
}
float dist=length(world-eye);
// Clear foreground so Haven and close combat stay crisp; cool blue-jade mist layers distance.
float fogDist=max(0.,dist-14.);
float fog=1.-exp(-fogDist*(.00175+.00095*exp(-max(world.y,0.)*.115)));
float sunScatter=pow(max(0.,dot(normalize(world-eye),sun_dir)),5.)*(1.-dusk);
vec3 haze=mix(vec3(.50,.63,.73),vec3(.76,.81,.84),clamp(world.y/115.,0.,1.));
haze+=vec3(.26,.16,.06)*sunScatter;
haze=mix(haze,vec3(.26,.37,.50),dusk);
float groveMist=(1.-smoothstep(14.,44.,length(world.xz-vec2(-65.,48.))))*(1.-smoothstep(.3,6.5,max(0.,world.y-.2)));
fog=max(fog,groveMist*.16*(1.-exp(-max(0.,dist-10.)*.04)));
haze=mix(haze,vec3(.38,.58,.52),groveMist*.42);
float archiveMist=(1.-smoothstep(16.,54.,length(world.xz-archive_land.xz)))
 *(1.-smoothstep(.15,8.,abs(world.y-archive_land.y)));
fog=max(fog,archiveMist*.27*(1.-exp(-dist*.045)));
haze=mix(haze,vec3(.38,.59,.56),archiveMist*.62);
c=mix(c,pow(haze,vec3(2.2)),clamp(fog,0.,.76));
if(material < -1.5 && material> -2.5){
vec2 p=world.xz;
float w1=sin(dot(p,vec2(2.6,.92))-clock*2.4)+.48*sin(dot(p,vec2(-4.7,4.1))+clock*1.75)+.24*sin(dot(p,vec2(8.3,-5.4))+clock*3.1);
float w2=sin(dot(p,vec2(1.3,-2.85))-clock*1.75)+.35*sin(dot(p,vec2(6.9,5.8))-clock*3.0)+.22*cos(dot(p,vec2(-7.2,-6.1))+clock*2.5);
vec3 waterNormal=normalize(vec3(w1*.034,1.,w2*.028));
vec3 ray=reflect(normalize(world-eye),waterNormal);
vec3 skyReflection=environment(normalize(vec3(ray.x,max(.017,ray.y),ray.z)))*(reflections ? .66 : .80);
skyReflection*=mix(vec3(1.),vec3(.12,.21,.35),dusk);
vec3 reflection=reflectWater(waterNormal,skyReflection);
float facing=max(0.,dot(viewdir,waterNormal));
float fresnel=.04+.96*pow(1.-facing,4.6);
float spec=pow(max(0.,dot(reflect(-lightdir,waterNormal),viewdir)),220.);
vec2 screen=gl_FragCoord.xy/vec2(textureSize(opaque_depth,0));
float waterDepth=clamp(linearDepth(texture(opaque_depth,screen).r)-linearDepth(gl_FragCoord.z),.0,14.);
vec3 transmission=exp(-waterDepth*vec3(1.55,.64,.54));
vec3 riverbed=texture(reflected_scene,screen+vec2(w1,w2)*.0032).rgb;
vec3 body=vec3(.020,.095,.090);
float riverWidth=3.8+.68*sin(p.y*.073)+.31*cos(p.y*.16);
float riverEdge=riverWidth-abs(p.x-(34.+8.*sin(p.y*.022)));
float channel=smoothstep(.0,2.1,riverEdge)*smoothstep(-1.,4.,p.y)*(1.-smoothstep(24.,31.,p.y));
transmission*=1.-channel*.66;
body=mix(body,vec3(.015,.088,.112)*mix(1.,.38,dusk),channel);
float foam=smoothstep(.95,.18,riverEdge)*smoothstep(.02,.22,riverEdge)*(p.x>15. ? 1. : 0.);
foam*=.35+.65*smoothstep(.35,.78,noise(p*2.8+vec2(0.,-clock*.7)));
c=mix(riverbed*transmission+body*(1.-transmission),reflection,fresnel)
 +spec*vec3(2.2,1.55,.90)*shadow+vec3(.78,.88,.90)*foam*.34;
if(p.x>15.) c=mix(riverbed,c,smoothstep(.02,.44,riverEdge));
}
frag=vec4(c,alpha);
}'''
QUADVERT='''#version 330
in vec2 pos;out vec2 uv;void main(){uv=pos*.5+.5;gl_Position=vec4(pos,0,1);}'''
SKY='''#version 330
in vec2 uv;uniform mat4 inv_vp;uniform vec3 eye;uniform float dusk;out vec4 frag;
'''+SKY_ENVIRONMENT+'''
void main() {
 vec4 farPoint=inv_vp*vec4(uv*2.-1.,1.,1.);
 vec3 direction=normalize(farPoint.xyz/farPoint.w-eye);
 vec3 sky=environment(direction);
 float low=pow(1.-max(0.,direction.y),4.);
 vec3 evening=sky*vec3(.045,.087,.19)+low*vec3(.09,.050,.035);
 frag=vec4(mix(sky,evening,dusk),1.);
}'''
UIFRAG='''#version 330
in vec2 uv;uniform sampler2D tex;out vec4 frag;void main(){frag=texture(tex,vec2(uv.x,1.-uv.y));}'''


VOLUME='''#version 330
in vec2 uv;out vec4 frag;
uniform sampler2D depth_texture;uniform sampler2D shadow_map;
uniform mat4 inv_vp;uniform mat4 light_vp;uniform vec3 eye;uniform vec3 sun_dir;uniform float strength;
float hash(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453);}
void main(){
 if(strength<.01){frag=vec4(0.);return;}
 float depth=texture(depth_texture,uv).r;vec4 endpoint=inv_vp*vec4(uv*2.-1.,depth*2.-1.,1.);endpoint/=endpoint.w;
 vec3 ray=endpoint.xyz-eye;float len=min(length(ray),125.);ray=normalize(ray);float stepSize=len/20.;
 float offset=hash(gl_FragCoord.xy);float scattering=0.;
 for(int i=0;i<20;i++){
  vec3 samplePoint=eye+ray*(float(i)+offset)*stepSize;
  vec4 light=light_vp*vec4(samplePoint,1.);vec3 sc=light.xyz/light.w*.5+.5;
  float visibility=1.;
  if(sc.x>0. && sc.x<1. && sc.y>0. && sc.y<1.)visibility=sc.z-.001<texture(shadow_map,sc.xy).r ? 1. : .12;
  float density=.00072*exp(-max(samplePoint.y,0.)*.038);scattering+=density*visibility*stepSize;
 }
 float cosine=dot(ray,sun_dir);float g=.62;
 float phase=(1.-g*g)/pow(1.+g*g-2.*g*cosine,1.5);
 frag=vec4(vec3(1.,.86,.61)*scattering*(.32+phase*.16)*strength,1.);
}'''

# Final filmic presentation. The UI is composited afterward and remains sharp.
POST='''#version 330
in vec2 uv;uniform sampler2D scene;uniform sampler2D depth_texture;uniform sampler2D atmosphere;
uniform vec2 resolution;uniform float strength;uniform float focus;uniform vec4 post_region;uniform float indirect_strength;uniform bool portrait_lens;uniform bool simple_post;out vec4 frag;
float linearDepth(float d){float z=d*2.-1.;return (2.*.12*550.)/(550.+.12-z*(550.-.12));}
vec3 aces(vec3 x){return clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.);}
float luminance(vec3 x){return dot(x,vec3(.2126,.7152,.0722));}
vec3 antialias(vec2 point,vec2 px,vec3 center) {
 float nw=luminance(texture(scene,point+px*vec2(-1.,1.)).rgb);
 float ne=luminance(texture(scene,point+px).rgb);
 float sw=luminance(texture(scene,point-px).rgb);
 float se=luminance(texture(scene,point+px*vec2(1.,-1.)).rgb);
 float lo=min(min(nw,ne),min(sw,se)),hi=max(max(nw,ne),max(sw,se));
 if(hi-lo<max(.035,hi*.15))return center;
 vec2 edge=vec2(sw+se-nw-ne,nw+sw-ne-se);
 float factor=1./(min(abs(edge.x),abs(edge.y))+max(.009,(nw+ne+sw+se)*.032));
 edge=clamp(edge*factor,vec2(-5.),vec2(5.))*px;
 return .5*(texture(scene,point-edge/6.).rgb+texture(scene,point+edge/6.).rgb);
}
void main(){
 vec2 px=1./resolution;vec3 c=texture(scene,uv).rgb;
 c=antialias(uv,px,c);
 if(simple_post){
  // Light presets: crisp highlight glow without washing out daylight scenes.
  vec3 glow=max(vec3(0.),c-vec3(1.35))*.22;
  c+=glow*strength+texture(atmosphere,uv).rgb;
  float lum=dot(c,vec3(.2126,.7152,.0722));
  c*=mix(vec3(.96,1.00,1.035),vec3(1.03,1.00,.95),smoothstep(.15,.85,lum));
  c=aces(c*1.07);c=pow(c,vec3(1./2.2));
  float edge=smoothstep(.9,.25,length((uv*post_region.xy+post_region.zw-.5)*vec2(1.1,.85)));c*=.90+.10*edge;
  frag=vec4(c,1.);return;
 }
 float depth=linearDepth(texture(depth_texture,uv).r);float coc=clamp((depth-focus-18.)/95.,0.,1.)*1.5;
 if(portrait_lens)coc=smoothstep(.58,7.,max(0.,depth-focus))*3.4;
 vec3 blurred=c;vec3 bloom=vec3(0.);
 for(int i=0;i<12;i++){
  float a=float(i)*.523598;vec2 off=vec2(cos(a),sin(a))*px;
  blurred+=texture(scene,uv+off*coc*2.).rgb;
  // Threshold each tap individually so normal sunlit grass/sky never bloom into haze.
  vec3 s1=texture(scene,uv+off*4.5).rgb;
  vec3 s2=texture(scene,uv+off*10.5).rgb;
  bloom+=(max(vec3(0.),s1-vec3(1.35))+max(vec3(0.),s2-vec3(1.35)))*.024;
 }
 c=mix(c,blurred/13.,coc*.24)+min(bloom,vec3(1.1))*strength;
 float occlusion=0.;vec3 bounced=vec3(0.);
 if(depth<100.){
  for(int i=0;i<8;i++){
   float angle=float(i)*.785398;vec2 off=vec2(cos(angle),sin(angle))*px*10.;
   float neighbor=linearDepth(texture(depth_texture,uv+off).r);float delta=depth-neighbor;
   float close=1.-smoothstep(.05,2.3,abs(delta));float block=smoothstep(.05,.24,delta)*close;
   occlusion+=block*.092;bounced+=texture(scene,uv+off).rgb*block*.014;
  }
 }
 c=c*(1.-occlusion*indirect_strength)+bounced*indirect_strength;
 c+=texture(atmosphere,uv).rgb*.82;
 // Cool shadows and warm golden highlights, then filmic exposure and display transfer.
 float lum=dot(c,vec3(.2126,.7152,.0722));
 c*=mix(vec3(.95,1.00,1.04),vec3(1.03,1.00,.95),smoothstep(.15,.85,lum));
 c=aces(c*1.07);c=pow(c,vec3(1./2.2));
 float vignette=smoothstep(.9,.25,length((uv*post_region.xy+post_region.zw-.5)*vec2(1.1,.85)));c*=.90+.10*vignette;
 frag=vec4(c,1.);
}'''

SPRITE_VERTEX='''#version 330
in vec2 corner;in vec3 center;in vec2 size;in vec3 tint;in float kind;in float fade;
uniform mat4 vp;uniform vec3 camera_right;uniform vec3 camera_up;
out vec2 uv;out vec3 color;out float mode;out float opacity;
void main(){vec3 p=center+camera_right*corner.x*size.x+camera_up*corner.y*size.y;gl_Position=vp*vec4(p,1.);uv=corner*.5+.5;color=tint;mode=kind;opacity=fade;}
'''
SPRITE_FRAGMENT='''#version 330
in vec2 uv;in vec3 color;in float mode;in float opacity;uniform float clock;out vec4 frag;
float hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
float noise(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x),f.y);}
float fbm(vec2 p){return noise(p)*.57+noise(p*2.03+3.1)*.28+noise(p*4.09+9.3)*.15;}
void main(){vec2 q=uv*2.-1.;float a=0.;vec3 c=color;
 if(mode<.5){
  float n=fbm(vec2(q.x*3.,q.y*3.-clock*3.8));
  float width=.62-(q.y+1.)*.23;float shape=abs(q.x+sin(q.y*5.-clock*7.)*.06)/max(width,.1);
  a=(1.-smoothstep(.45,1.1,shape+n*.42))*smoothstep(-1.,-.72,q.y)*(1.-smoothstep(.55,1.,q.y));
  float core=clamp(1.-shape-q.y*.6,0.,1.);
  c=mix(vec3(1.,.12,.008),vec3(1.,.58,.045),core);c=mix(c,vec3(1.,.90,.55),pow(core,4.));c*=2.35;
 }else if(mode<1.5){
  float n=fbm(q*3.+vec2(0,-clock*.7));a=exp(-dot(q,q)*3.5)*(.5+.5*n)*.27;c=vec3(.15,.18,.20);
 }else if(mode<2.5){
  float r=dot(q,q);if(r>1.)discard;float z=sqrt(1.-r);float spec=pow(max(0.,dot(normalize(vec3(q,z)),normalize(vec3(-.4,.6,.8)))),28.);
  a=(1.-smoothstep(.6,1.,r))*.55;c=color*.8+vec3(spec*2.2);
 }else if(mode<3.5){
  a=exp(-q.x*q.x*.7-q.y*q.y*18.)*(1.-smoothstep(.6,1.,abs(q.x)))*.55;c=color*1.5;
 }else if(mode<4.5){a=exp(-q.x*q.x*30.-q.y*q.y*3.);c=color*3.5;
 }else if(mode<5.5){
  // Earth dust: a dense, lumpy puff that keeps the soil colour.
  float n=fbm(q*2.4+vec2(clock*.25,-clock*.15));a=exp(-dot(q,q)*2.4)*(.40+.60*n)*.75;c=color*(.75+.45*n);
 }else if(mode<6.5){
  // Air: a turning ring of wind with an open centre.
  float r=length(q);float ang=atan(q.y,q.x);
  float band=exp(-pow((r-.62)*8.,2.));float gusts=.35+.65*max(0.,sin(ang*3.+clock*9.+r*6.));
  a=band*gusts*.45;c=color*1.25;
 }else{
  // Electric glow: a hot core with a flickering blue halo.
  float r=dot(q,q);float flick=.75+.25*sin(clock*60.+q.x*9.);
  a=(exp(-r*9.)+exp(-r*2.2)*.45)*flick;c=mix(vec3(.55,.75,1.6),vec3(2.4,2.6,3.),exp(-r*14.));
 }
 a*=opacity;if(a<.008)discard;frag=vec4(c,a);
}'''
