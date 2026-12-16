"""OpenGL 3.3 material, sky, and post-processing shaders."""
from world.terrain import ARCHIVE_COLUMNS
from engine.moonkin import SWIM
from engine.character_models import MANTLE_DYE, MANTLE_MOTION
from engine.cast_models import FACE_DYE

VERT='''#version 330
in vec3 in_pos; in vec3 in_normal; in vec3 in_color;in float in_surface;
in vec3 i_pos; in vec3 i_scale; in float i_yaw; in float i_pitch; in float i_roll; in vec3 i_color; in float i_glow; in float i_alpha;
uniform mat4 vp;uniform mat4 light_vp;uniform float clock;uniform bool instanced;uniform float wind;uniform vec3 grass_view;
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
 float tip=in_pos.y*in_pos.y;
 float gust=sin(clock*1.9+i_pos.x*.17+i_pos.z*.22);
 p.x+=tip*gust*(.08+wind*.22);
 p.x+=sin(clock*1.65+i_pos.x*.38+i_pos.z*.29)*tip*.20;
 p.z+=cos(clock*1.4+i_pos.x*.22+i_pos.z*.34)*tip*.11;
 // Shrink into the ground before the plant leaves the streamed batch.
 float grassDistance=length(i_pos.xz-grass_view.xy);
 float fade=1.-smoothstep(grass_view.z-7.,grass_view.z,grassDistance);
 p*=fade;
}
float c=cos(i_yaw),s=sin(i_yaw);p=vec3(p.x*c+p.z*s,p.y,-p.x*s+p.z*c);n=vec3(n.x*c+n.z*s,n.y,-n.x*s+n.z*c);p+=i_pos;color=in_color*i_color;glow=max(0.,i_glow);alpha=i_alpha;}
else{color=in_color;glow=0.;alpha=1.;}
local_pos=instanced && in_surface<21. ? in_pos*i_scale : in_pos;surface=in_surface;if(instanced && i_glow< -2.5 && in_surface<21.)surface=abs(i_glow)+2.;
if(surface>9.5 && surface<10.5) {
 p.x+=sin(clock*.93+p.y*.36+p.z*.31)*(.056+.16*wind);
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
uniform vec3 eye;uniform float clock;uniform bool shadow_on;uniform bool depth_only;uniform sampler2DShadow shadow_tex;uniform sampler2D ground_color;uniform sampler2D ground_normal;uniform sampler2D rock_color;uniform sampler2D rock_normal;
uniform sampler2D reflected_scene;uniform sampler2D opaque_depth;uniform mat4 camera_vp;
uniform sampler2DArray material_color;uniform sampler2DArray material_normal;uniform sampler2D leaf_map;
uniform sampler2D moonkin_skin;
uniform sampler2D wardrobe_art;
uniform vec2 trail_ends[7];uniform vec3 archive_land;
uniform float dusk;
uniform vec4 contact[12];
uniform vec3 water_columns['''+str(len(ARCHIVE_COLUMNS))+'''];
uniform float shadow_texel_world;
uniform bool transparent_pass;
uniform vec3 weather;
uniform vec3 wake;
uniform float wind;
uniform vec4 local_lights[6];uniform vec4 light_colors[6];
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
// Hardware bilinear depth comparisons with a tent filter and a texel-sized
// receiver offset. Use the geometric normal so material grain cannot shift the bias.
float sunlightVisibility(vec3 geometricNormal) {
 if(!shadow_on) return 1.;
 vec3 sc=shadow_coord.xyz/shadow_coord.w*.5+.5;
 vec2 edge=min(sc.xy,1.-sc.xy);
 if(min(edge.x,edge.y)<=0. || sc.z<=0. || sc.z>=1.) return 1.;
 float slope=1.-abs(dot(geometricNormal,sun_dir));
 float bias=(.011+shadow_texel_world*(.44+2.35*slope))/250.;
 vec2 stepUV=1.38/vec2(textureSize(shadow_tex,0));
 float sum=0.;
 for(int y=-1;y<=1;y++) for(int x=-1;x<=1;x++){
  float weight=(2.-abs(float(x)))*(2.-abs(float(y)));
  sum+=weight*texture(shadow_tex,vec3(sc.xy+vec2(x,y)*stepUV,sc.z-bias));
 }
 return mix(1.,sum/16.,smoothstep(.004,.064,min(edge.x,edge.y)));
}
float trailDistance(vec2 p){
 float distanceToPath=999.;
 for(int i=0;i<7;i++){
  vec2 end=trail_ends[i];float along=clamp(dot(p,end)/dot(end,end),0.,1.);
  distanceToPath=min(distanceToPath,length(p-along*end));
 }
 return distanceToPath;
}
// Radial waves from a footstep or a drop. UVs are anchored to the water.
vec2 rainCircle(vec2 pos){
    vec2 cell=floor(pos);
    float seed=hash(cell);
    vec2 center=fract(pos)-.27-.46*vec2(seed,hash(cell+7.));
    float phase=fract(clock*1.42+seed*19.);
    float d=length(center)-.29*phase;
    return center*(1.-phase)*exp(-abs(d)*41.)*sin(d*87.);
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
float shadow=sunlightVisibility(n);
if(surface>.5 && surface<1.5){
 vec2 p=world.xz;
 vec2 uv=p*.38;
 float variation=noise(p*.061+17.);
 float track=1.-smoothstep(1.0,2.70,trailDistance(p-vec2(0.,12.))+(noise(p*.62)-.5)*1.1);
 float winter=(1.-smoothstep(-47.,-25.,p.y+variation*7.))*(1.-smoothstep(8.,28.,p.x));
 float dry=smoothstep(46.,66.,p.x+variation*9.)*smoothstep(-45.,-24.,p.y);
 float garden=1.-smoothstep(34.,50.,length(p-vec2(120.,142.)));
 dry*=1.-garden;
 // Two scales of soil break up repeating tiles. Height variation pushes
 // pebbles through at worn edges without moving the walkable surface.
 float grain=texture(material_color,vec3(p*1.72,0.)).g;
 float relief=texture(rock_color,p*.24).r;
 float erosion=(grain-.42)*.40+(relief-.45)*.34;
 float textureMix=smoothstep(.15,.88,variation*.48+track*.78+dry*.48+erosion-.06);
 float stony=smoothstep(.026,.135,1.-n.y+max(0.,world.y-6.)*.0025+erosion*.15);
 stony*=1.-track*.74;
 vec3 grass=texture(ground_color,p*.29).rgb*vec3(.65,1.01,.92);
 vec3 dirt=texture(material_color,vec3(uv,0.)).rgb*vec3(1.25,1.08,.88);
 dirt*=.85+.36*grain;
 grass*=mix(vec3(.76,.87,.79),vec3(1.12,1.07,.91),noise(p*.14+variation));
 vec3 snow=texture(material_color,vec3(p*.27,3.)).rgb;
 snow*=vec3(.96,.99,1.03);
 float snowCover=winter*clamp(.26+variation*.85-track*.52,0.,1.)*smoothstep(.47,.90,n.y);
 vec3 soil=mix(grass,dirt,textureMix);
 vec3 stone=texture(rock_color,p*.24).rgb*vec3(.93,.92,.89);
 texcolor=mix(mix(soil,stone,stony),snow,snowCover);
 texcolor*=mix(vec3(.81,.96,.96),vec3(1.02,1.06,.95),variation);
 // Shallow banks and wet soil have a darker, smoother finish.
 float bank=(1.-smoothstep(3.9,5.6,abs(p.x-34.-8.*sin(p.y*.022))))*(1.-winter);
 texcolor*=1.-bank*.28;
 if(dry>.005) {
  vec3 basalt=texture(rock_color,p*.37).rgb;
  float value=dot(basalt,vec3(.28,.56,.16));
  vec3 ash=vec3(value)*mix(vec3(.51,.49,.48),vec3(.73,.54,.40),variation);
  texcolor=mix(texcolor,ash,dry);
 }
 if(garden>.001) {
  vec2 bed=p-vec2(120.,133.);
  float route=min(abs(bed.x),abs(bed.y+4.));
  float path=1.-smoothstep(1.35,2.1,route+.45*(noise(p*.6)-.5));
  vec3 slate=texture(material_color,vec3(p*.32,4.)).rgb*vec3(.97,.90,.76);
  texcolor=mix(texcolor,slate,path*garden*.83);
 }
 float court=length(p-vec2(-45.,166.));
 if(court<18.) {
  vec3 slate=texture(material_color,vec3(p*.32,4.)).rgb*vec3(.62,.72,.95);
  float inset=abs(fract(court/3.+.5)-.5);
  float band=1.-smoothstep(.007,.018+fwidth(court)*.45,inset);
  slate=mix(slate,vec3(.84,.59,.22),band*.88);
  texcolor=mix(texcolor,slate,1.-smoothstep(13.,18.,court));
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
 float riverBank=1.-smoothstep(3.4,7.4,riverDist+(noise(p*.55)-.5)*1.2);
 if(riverBank>.02){
  vec3 dampEarth=texture(material_color,vec3(p*.40,0.)).rgb*vec3(.58,.62,.54);
  vec3 gravel=mix(dampEarth,stone*vec3(.67,.75,.73),smoothstep(.31,.59,relief));
  texcolor=mix(texcolor,gravel,riverBank*.84);
 }
 vec3 grassNormal=texture(ground_normal,p*.29).rgb;
 vec3 rough=texture(material_normal,vec3(uv,0.)).rgb;
 vec3 snowNormal=texture(material_normal,vec3(p*.27,3.)).rgb;
 vec3 soilNormal=mix(grassNormal,rough,textureMix);
 vec3 stoneNormal=texture(rock_normal,p*.24).rgb;
 soilNormal=mix(soilNormal,stoneNormal,max(stony,riverBank*.67));
 vec3 nm=mix(soilNormal,snowNormal,snowCover)*2.-1.;
 if(plaza>.01) nm=mix(nm,texture(material_normal,vec3(p*.42,4.)).rgb*2.-1.,plaza*.78);
 n=mappedNormal(n,uv,nm,.61);
 roughness=mix(mix(.87,.67,snowCover),.51,max(wet,bank));
 float rainFilm=weather.y*smoothstep(.55,.95,n.y)*(.24+.76*smoothstep(.24,.56,variation));
 texcolor*=1.-rainFilm*.23;
 roughness=mix(roughness,.18,rainFilm);
}else if(surface>1.5 && surface<2.5){
 vec2 uv=abs(n.x)>abs(n.z) ? world.zy : world.xy;
 if(abs(n.y)>.7) uv=world.xz;
 uv*=vec2(.72,.29);
 texcolor=texture(material_color,vec3(uv,1.)).rgb*1.38;
 n=mappedNormal(n,uv,texture(material_normal,vec3(uv,1.)).rgb*2.-1.,.84);
 roughness=.66;
}else if(surface>3.5 && surface<4.5){
 vec3 w=pow(abs(n),vec3(5.));w/=dot(w,vec3(1.));
 // Keep UVs anchored. Multiplying absolute coordinates by height smears distant rock faces.
 float scale=.31;
 vec2 uvx=world.zy*scale,uvy=world.xz*scale,uvz=world.xy*scale;
 vec3 stone=texture(rock_color,uvx).rgb*w.x+texture(rock_color,uvy).rgb*w.y+texture(rock_color,uvz).rgb*w.z;
 float crevice=smoothstep(.16,.58,dot(stone,vec3(.3,.5,.2)));
 texcolor=stone*(.92+.34*crevice);
 float moss=smoothstep(.35,.68,noise(world.xz*.17)+n.y*.26);
 float inGrove=1.-smoothstep(18.,38.,length(world.xz-vec2(-65.,48.)));
 texcolor*=mix(vec3(1.06,1.01,.93),mix(vec3(.76,.87,.62),vec3(.52,.78,.48),inGrove),moss);
 vec2 uv=abs(n.x)>abs(n.z)?uvx:uvz;
 if(abs(n.y)>.72)uv=uvy;
 n=mappedNormal(n,uv,texture(rock_normal,uv).rgb*2.-1.,.72);
 roughness=mix(.64,.82,moss);
}else if(surface>8.5 && surface<9.5){
 vec2 uv=world.xz*.95;
 texcolor=texture(material_color,vec3(uv,2.)).rgb*.78;
 n=mappedNormal(n,uv,texture(material_normal,vec3(uv,2.)).rgb*2.-1.,.74);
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
 n=mappedNormal(n,uv,texture(material_normal,vec3(uv,4.)).rgb*2.-1.,.78);
 roughness=surface>16.5 ? .48+damp*.15 : .68+damp*.15;
}
if(foliage) {
 tint=leaf.rgb*abs(color.b);
 if(color.b<0.) {
    float variation=noise(world.xz*.61+world.y*.82);
    vec3 maple=mix(vec3(.58,.095,.044),vec3(1.,.61,.14),variation);
    tint=maple*(.63+leaf.g*1.32)*abs(color.b);
 } else if(world.z < -32.) {
    tint=mix(tint*vec3(.69,1.,1.24),vec3(.78,.89,.95),smoothstep(.42,.91,n.y)*.65);
 }
 if(!gl_FrontFacing)n=-n;
 n=normalize(n*.63+vec3(0,.55,0));
 roughness=.82;
}
if(surface>10.5 && surface<11.5){
 if(!gl_FrontFacing)n=-n;
 n=normalize(n+vec3(0,.52,0));
}
vec3 lightdir=sun_dir;
float tex=noise(world.xz*2.4)*.055+noise(world.xz*.20)*.035;
vec3 base=tint*(.96+tex)*texcolor;float metallic=0.;
bool mantle=surface>=26. && surface<30.;
bool linen=(surface>4.5 && surface<5.5) || mantle;
bool skin=(surface>5.5 && surface<6.5) || (surface>=30. && surface<37.);
bool leather=surface>13.5 && surface<14.5;
bool spirit=surface>14.5 && surface<15.5;
if(mantle)base=mantleDye(base,local_pos,surface);
if(surface>=30. && surface<37.){base=paintedFace(base,local_pos,surface,clock);roughness=.68;}
if(surface>=21. && surface<21.5){
 float along=clamp((local_pos.z+13.5)/30.5,0.,1.);
 float v=abs(atan(local_pos.x*.81,local_pos.y-.46*sin(along*4.2)+.25))/3.14159;
 base=texture(moonkin_skin,vec2(.015+.97*along,.017+.967*v)).rgb;
}
if(surface>2.5 && surface<3.5){float leaves=noise(world.xy*9.)*noise(world.zy*9.);base*=.86+leaves*.55;roughness=.67;}
bool sail=surface>17.5 && surface<18.5;
if(sail && !gl_FrontFacing)n=-n;
if(linen || sail){
 vec2 uv=local_pos.xy+local_pos.zy*.25;
 vec2 grain=uv*vec2(650.,720.);
 float thread1=sin(grain.x)*(1.-smoothstep(.9,3.0,fwidth(grain.x)));
 float thread2=sin(grain.y)*(1.-smoothstep(.9,3.0,fwidth(grain.y)));
 float weave=thread1*thread2*.080;
 float fleck=noise(uv*166.)*.078+noise(uv*32.)*.055;
 float dye=.93+fleck+.022*sin(uv.y*153.+2.*sin(uv.x*25.));
 base*=dye+weave;n=normalize(n+vec3(thread1*.022,thread2*.023,0.));roughness=.91;
}
if(linen){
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
 float patina=noise(local_pos.xz*41.);metallic=.87;roughness=.20+patina*.20;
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
if(leather) {
 vec2 folded=.5-.5*cos(6.28318*(local_pos.xy*2.7+local_pos.zy*.47));
 vec3 patina=texture(wardrobe_art,(vec2(744.,827.)+folded*vec2(74.,136.))/vec2(1536.,1024.)).rgb;
 base*=.73+.64*dot(patina,vec3(.30,.58,.12))+.11*noise(local_pos.xy*180.+local_pos.zy*46.);
 roughness=.32+.15*noise(local_pos.zy*28.);
}
if(spirit) {
 float fold=noise(local_pos.xz*4.+vec2(local_pos.y*.76,local_pos.y*.25));
 base*=.60+.42*fold;
 roughness=.71;
}
base=pow(max(base,vec3(0.)),vec3(2.2));
vec3 viewdir=normalize(eye-world);vec3 halfdir=normalize(viewdir+lightdir);
float nd=max(0.,dot(n,lightdir));
float nv=max(.001,dot(n,viewdir)),nh=max(.001,dot(n,halfdir)),hv=max(.001,dot(halfdir,viewdir));
vec3 f0=mix(vec3(.04),base,metallic);vec3 F=fresnelSchlick(hv,f0);
float D=distributionGGX(nh,roughness);float G=geometrySchlick(nv,roughness)*geometrySchlick(nd,roughness);
vec3 specular=(D*G*F)/max(4.*nv*nd,.001);
vec3 diffuse=(1.-F)*(1.-metallic)*base/PI;
vec3 sunlight=mix(vec3(1.28,.97,.68)*4.18,vec3(.38,.57,.91),dusk);
float cloud=noise(world.xz*.024+vec2(clock*.013,clock*.009));
sunlight*=mix(.68,1.12,smoothstep(.22,.74,cloud))*(1.-.52*weather.x);
// Cool diffuse skylight above, ochre bounce below. Keep silhouettes readable
// when the low sun is behind the actor.
float up=clamp(.5+.5*n.y,0.,1.);
vec3 skyFill=mix(vec3(.32,.43,.58),vec3(.25,.36,.53),weather.x);
vec3 hemi=mix(vec3(.21,.158,.115),skyFill,up);
hemi*=mix(vec3(1.),vec3(.32,.49,.79),dusk);
vec3 ambient=base*hemi*(.73+.27*shadow)*(1.-metallic*.72);
vec3 c=ambient+(diffuse+specular)*sunlight*nd*shadow;
if(metallic>.1 || leather){
 vec3 reflected=reflect(-viewdir,n);
 vec3 metalSky=mix(vec3(.27,.16,.085),vec3(.61,.77,.94),smoothstep(-.24,.42,reflected.y));
 c+=metalSky*fresnelSchlick(nv,f0)*(.77-roughness*.59)*(1.-dusk*.59);
}
for(int i=0;i<6;i++){
 vec3 delta=local_lights[i].xyz-world;
 float d2=dot(delta,delta);
 float reach=local_lights[i].w;
 if(d2>=reach*reach)continue;
 vec3 L=delta*inversesqrt(max(d2,.0001));
 float attenuation=1.-sqrt(d2)/reach;
 float pool=smoothstep(.55,.93,L.y)*light_colors[i].w;
 float power=attenuation*attenuation*(1.55+.86*dusk+pool*(1.25+3.1*dusk));
 vec3 pointDiffuse=base*(.14+.86*max(0.,dot(n,L)));
 float glint=pow(max(0.,dot(reflect(-L,n),viewdir)),mix(74.,9.,roughness));
 c+=(pointDiffuse+f0*glint*(1.-roughness))*light_colors[i].rgb*power;
}
float dist=length(world-eye);
if((surface>.5 && surface<1.5 || surface>15.5 && surface<17.5) && dist<48.){
 float occlusion=0.;
 for(int i=0;i<12;i++){
  if(contact[i].w<=0.) break;
  vec2 offset=(world.xz-contact[i].xy)/contact[i].w;
  float weight=1.-smoothstep(.14,1.9,abs(world.y-contact[i].z));
  float d2=dot(offset,offset);
  occlusion=max(occlusion,weight*(.58*exp(-d2*3.4)+.32*exp(-d2*.68)));
 }
 c*=1.-.79*occlusion*(1.-smoothstep(36.,48.,dist));
}
float back=max(0.,dot(-n,lightdir));
float againstSun=clamp(dot(-viewdir,lightdir),0.,1.);
if(skin)c+=base*vec3(.42,.15,.084)*smoothstep(-.15,.88,back)*(.30+.70*shadow)*(1.-dusk);
if(foliage || (surface>10.5 && surface<11.5)){
 float thin=(.24+.76*shadow)*(1.-.80*dusk);
 c+=base*vec3(.91,.70,.24)*thin*(back+.92*pow(againstSun,4.));
}
if(sail)c+=base*vec3(.39,.30,.15)*back*(.30+.70*shadow);
float rim=pow(1.-clamp(nv,0.,1.),3.);
if(linen || skin || leather || spirit || metallic>.1 || (surface>12.5 && surface<13.5)){
 vec3 edge=mix(vec3(.085,.14,.21),vec3(.57,.33,.13),smoothstep(-.21,.57,dot(n,lightdir)));
 edge=mix(edge,vec3(.12,.23,.36),dusk);
 c+=rim*edge*(.47+.46*shadow+.36*againstSun);
 if(linen)c+=base*rim*.31;
}
c=mix(c,color*3.4,clamp(glow,0.,1.));
float emission=clamp(glow,0.,1.);
if(surface>36.5 && surface<37.5){
 emission=1.;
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
// Keep the near field clear, warm the lower valley, then separate blue ridges.
float valley=exp(-max(world.y,0.)*.095);
float middle=smoothstep(12.,69.,dist);
float mountains=smoothstep(55.,185.,dist);
float fog=middle*(.12+.11*valley)+mountains*.47;
float wetAir=weather.z*.006+weather.y*.003;
fog=1.-(1.-fog)*exp(-max(0.,dist-10.)*wetAir);
vec3 haze=mix(vec3(.83,.73,.60),vec3(.43,.62,.78),smoothstep(36.,126.,dist));
haze=mix(haze,vec3(.99,.78,.53),pow(againstSun,5.)*.58);
haze=mix(haze,vec3(.22,.32,.49),dusk);
float archiveMist=(1.-smoothstep(16.,54.,length(world.xz-archive_land.xz)))
 *(1.-smoothstep(.15,8.,abs(world.y-archive_land.y)));
fog=max(fog,archiveMist*.27*(1.-exp(-dist*.045)));
haze=mix(haze,vec3(.38,.59,.56),archiveMist*.62);
if(material < -1.5 && material> -2.5){
vec2 p=world.xz;
float detail=noise(p*2.75+vec2(clock*.31,-clock*.86));
float w1=sin(dot(p,vec2(2.5,.88))-clock*2.25+detail)+.46*sin(dot(p,vec2(-4.5,3.9))+clock*1.65);
float w2=sin(dot(p,vec2(1.25,-2.74))-clock*1.66)+.32*sin(dot(p,vec2(6.8,5.7))-clock*2.9);
vec2 ripple=vec2(0.);
if(weather.y>.015 && dist<48.)ripple=rainCircle(p*1.65)*weather.y*(1.-smoothstep(25.,48.,dist));
vec2 fromFoot=p-wake.xy;
float radius=length(fromFoot);
if(radius<4. && wake.z>0.) {
    float wave=sin(10.*radius-clock*8.)*exp(-radius*1.05)*wake.z;
    ripple+=fromFoot*wave*.24;
}
// Opposing flows break up the long waves. Fade fine normals before they shimmer.
float nearWater=1.-smoothstep(15.,56.,dist);
vec2 flowA=texture(ground_normal,p*.34+clock*vec2(.033,-.12)).rg*2.-1.;
vec2 flowB=texture(rock_normal,p.yx*.51+clock*vec2(-.076,.054)).gr*2.-1.;
ripple+=nearWater*(flowA*.081+flowB*.047);
vec3 waterNormal=normalize(vec3(w1*.034+ripple.x,1.,w2*.029+ripple.y));
vec3 ray=reflect(-viewdir,waterNormal);
vec3 skyReflection=environment(normalize(vec3(ray.x,max(.017,ray.y),ray.z)))*.68;
skyReflection*=mix(vec3(1.),vec3(.12,.21,.35),dusk)*(1.-.4*weather.x);
vec3 reflection=reflectWater(waterNormal,skyReflection);
float facing=clamp(dot(viewdir,waterNormal),0.,1.);
float fresnel=.044+.956*pow(1.-facing,4.6);
float spec=clamp(dot(ray,lightdir),0.,1.);
float sparkle=(2.95*pow(spec,385.)+.34*pow(spec,54.))*shadow*(1.-dusk)*(1.-weather.x*.8);
// Refract only rays that land behind the water, avoiding doubled feet and posts.
vec2 screen=gl_FragCoord.xy/vec2(textureSize(opaque_depth,0));
float front=linearDepth(gl_FragCoord.z);
float waterDepth=clamp(linearDepth(texture(opaque_depth,screen).r)-front,0.,14.);
vec2 refracted=screen+waterNormal.xz*.084*smoothstep(.02,.85,waterDepth);
if(texture(opaque_depth,refracted).r<=gl_FragCoord.z) refracted=screen;
vec3 riverbed=texture(reflected_scene,refracted).rgb;
float riverWidth=3.8+.68*sin(p.y*.073)+.31*cos(p.y*.16);
bool pool=surface>37.5 && surface<38.5;
bool river=!pool && p.x>15. && p.x<55.;
float bank=riverWidth-abs(p.x-(34.+8.*sin(p.y*.022)));
if(pool)bank=2.5*(1.-length(local_pos.xz));
float channel=(river || pool) ? smoothstep(.08,2.38,bank) : 0.;
float thickness=waterDepth+channel*1.52;
vec3 transmission=exp(-thickness*vec3(1.86,.89,.73));
vec3 body=mix(vec3(.046,.32,.256),vec3(.009,.106,.157),smoothstep(.15,2.9,thickness));
body*=mix(.48,1.,shadow)*mix(1.,.34,dusk);
float caustic=pow(max(0.,1.-abs(w1+w2+flowA.x*.35)),9.);
riverbed+=vec3(.17,.28,.21)*caustic*shadow*(1.-dusk);
c=mix(riverbed*transmission+body*(1.-transmission),reflection,fresnel)
 +sparkle*vec3(1.25,1.01,.71);
// Use a world-space shoreline where known. Depth covers the uneven moat edges.
float edgeDistance=(river || pool) ? bank : 2.8*waterDepth*max(.09,abs(viewdir.y));
if(length(p-archive_land.xz)<28.){
 for(int i=0;i<water_columns.length();i++){
  vec3 column=water_columns[i];
  edgeDistance=min(edgeDistance,length(p-column.xy)-column.z);
 }
}
float crest=.115+.046*sin(dot(p,vec2(1.3,2.9))+clock*1.95)+.19*detail;
float foam=1.-smoothstep(.012,.13,abs(edgeDistance-crest));
foam+=.33*(1.-smoothstep(.0,.15,abs(edgeDistance)));
float froth=smoothstep(.31,.94,detail+flowB.x*.49+flowA.y*.32);
float breakers=smoothstep(.03,.78,noise(p*1.31+clock*.12));
foam*=froth*(.16+.84*breakers)*(.15+.85*nearWater);
c=mix(c,vec3(.66,.88,.90)*mix(1.,.29,dusk),min(.68,foam)*(.48+.52*shadow));
// Reflections from passing spells and the lamps at the crossing.
for(int i=0;i<6;i++){
 vec3 delta=local_lights[i].xyz-world;
 float reach=local_lights[i].w;
 float d2=dot(delta,delta);
 if(d2>=reach*reach || delta.y<=0.)continue;
 vec3 L=delta*inversesqrt(max(d2,.0001));
 float attenuation=1.-sqrt(d2)/reach;
 float highlight=pow(max(0.,dot(ray,L)),63.);
 c+=light_colors[i].rgb*attenuation*attenuation*(.047+.84*highlight);
}
if(river || pool)c=mix(riverbed,c,smoothstep(.0,.20,bank));
}
c=mix(c,pow(haze,vec3(2.2)),clamp(fog,0.,.82));
// The opaque HDR buffer carries an emitter mask in alpha. Translucent
// danger overlays still need ordinary source alpha for blending.
frag=vec4(c,transparent_pass ? alpha : emission*(1.-fog));

}'''
QUADVERT='''#version 330
in vec2 pos;out vec2 uv;void main(){uv=pos*.5+.5;gl_Position=vec4(pos,0,1);}'''
SKY='''#version 330
in vec2 uv;uniform mat4 inv_vp;uniform vec3 eye;uniform float dusk;uniform float clock;out vec4 frag;
uniform sampler2D cloud_map;
uniform float cover;
'''+SKY_ENVIRONMENT+'''
void main() {
 vec4 farPoint=inv_vp*vec4(uv*2.-1.,1.,1.);
 vec3 direction=normalize(farPoint.xyz/farPoint.w-eye);
 vec3 sky=environment(direction);
 float sun=max(0.,dot(direction,sun_dir));
 sky*=mix(vec3(1.08,.93,.81),vec3(.58,.90,1.14),smoothstep(.0,.54,direction.y));
 sky+=vec3(1.,.68,.37)*(pow(sun,48.)*.24+pow(sun,900.)*.92);
 float low=pow(1.-max(0.,direction.y),4.);
 vec3 evening=sky*vec3(.045,.087,.19)+low*vec3(.09,.050,.035);
 vec2 stars=direction.xy*331.+direction.z*vec2(62.,119.);
 vec2 cell=floor(stars);
 float seed=fract(sin(dot(cell,vec2(12.9898,78.233)))*43758.5453);
 float point=(1.-smoothstep(0.,.31,length(fract(stars)-.5)))*step(.994,seed);
 evening+=vec3(.74,.87,1.)*point*(.8+.2*sin(clock*1.3+seed*300.))*smoothstep(.05,.4,direction.y)*dusk;
 float veil=1.-smoothstep(32.,115.,length(eye.xz-vec2(-40.,147.)));
 if(veil>0. && direction.y>0.){
  float a=atan(direction.x,direction.z);
  float h=direction.y-.18-.056*sin(a*5.+clock*.24)-.028*sin(11.*a-clock*.31);
  float fold=.68+.24*sin(81.*a+sin(21.*a)*3.-clock*.46)+.08*sin(173.*a);
  float ribbon=exp(-abs(h)*10.)*smoothstep(-.031,.02,h)*fold;
  evening+=mix(vec3(.015,.39,.30),vec3(.21,.08,.42),smoothstep(.0,.14,h))*ribbon*veil;
 }
 vec3 skyColor=mix(sky,evening,dusk);
 vec2 path=direction.xz/(max(direction.y,0.)+.19)*.14;
 vec2 drift=vec2(clock*.0024,clock*.00077);
 float vapor=texture(cloud_map,path+drift).r*.72+texture(cloud_map,path*2.7+drift*1.9).r*.28;
 float density=smoothstep(.71-cover*.52,.97-cover*.52,vapor);
 vec3 overcast=mix(vec3(.30,.39,.49),vec3(.63,.73,.77),vapor);
 overcast+=vec3(.87,.64,.40)*pow(sun,8.)*(1.-density*.6);
 overcast*=mix(vec3(1.),vec3(.135,.185,.33),dusk);
 skyColor=mix(skyColor,overcast,density*smoothstep(-.16,.19,direction.y)*(.38+.55*cover));
 float moon=dot(direction,sun_dir);
 skyColor+=vec3(.69,.85,1.)*dusk*(1.-density)*(.26*pow(max(0.,moon),190.)+1.6*smoothstep(.9992,.99934,moon));
 frag=vec4(skyColor,smoothstep(.9988,.9999,sun)*(1.-density));
}'''
UIFRAG='''#version 330
in vec2 uv;uniform sampler2D tex;
uniform bool present;
out vec4 frag;
void main(){
 frag=texture(tex,present ? uv : vec2(uv.x,1.-uv.y));
}'''


VOLUME='''#version 330
in vec2 uv;out vec4 frag;
uniform sampler2D depth_texture;uniform sampler2DShadow shadow_map;
uniform mat4 inv_vp;uniform mat4 light_vp;uniform vec3 eye;uniform vec3 sun_dir;uniform float strength;uniform float dusk;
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
  if(sc.x>0. && sc.x<1. && sc.y>0. && sc.y<1.)visibility=mix(.12,1.,texture(shadow_map,vec3(sc.xy,sc.z-.001)));
  float density=.00072*exp(-max(samplePoint.y,0.)*.038);scattering+=density*visibility*stepSize;
 }
 float cosine=dot(ray,sun_dir);float g=.62;
 float phase=(1.-g*g)/pow(1.+g*g-2.*g*cosine,1.5);
 frag=vec4(mix(vec3(1.,.86,.61),vec3(.28,.43,.70),dusk)*scattering*(.32+phase*.16)*strength,1.);
}'''

# Final filmic presentation. The UI is composited afterward and remains sharp.
POST='''#version 330
in vec2 uv;uniform sampler2D scene;uniform sampler2D depth_texture;uniform sampler2D atmosphere;
uniform vec2 resolution;uniform float strength;uniform float focus;uniform vec4 post_region;uniform float indirect_strength;uniform bool portrait_lens;uniform bool simple_post;out vec4 frag;
float linearDepth(float d){float z=d*2.-1.;return (2.*.12*550.)/(550.+.12-z*(550.-.12));}
vec3 aces(vec3 x){return clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.);}
float luminance(vec3 x){return dot(x,vec3(.2126,.7152,.0722));}
vec3 bloomSource(vec2 point){
 vec4 source=texture(scene,point);
 float peak=max(source.r,max(source.g,source.b));
 return min(source.rgb,vec3(4.5))*clamp(source.a,0.,1.)*smoothstep(.72,1.56,peak);
}
vec3 filmic(vec3 c){
 float light=luminance(c);
 c*=mix(vec3(.93,1.,1.074),vec3(1.055,1.,.94),smoothstep(.055,.81,light));
 c=max(vec3(0.),mix(vec3(luminance(c)),c,1.075))*1.065;
 // A luminance shoulder keeps saturated fire and jade from bleaching to white.
 float y=max(.0001,luminance(c));
 vec3 chroma=c*(aces(vec3(y)).x/y);
 vec3 mapped=mix(aces(c),chroma,.21*(1.-smoothstep(1.1,3.8,y)));
 return pow(clamp(mapped,0.,1.),vec3(1./2.2));
}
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
  vec3 glow=bloomSource(uv)*.12;
  c+=glow*strength+texture(atmosphere,uv).rgb;
  c=aces(c*1.04);c=pow(c,vec3(1./2.2));
  float edge=1.-smoothstep(.25,.9,length((uv*post_region.xy+post_region.zw-.5)*vec2(1.1,.85)));c*=.90+.10*edge;
  frag=vec4(c,1.);return;
 }
 float depth=linearDepth(texture(depth_texture,uv).r);float coc=clamp((depth-focus-30.)/140.,0.,1.)*.86;
 if(portrait_lens)coc=smoothstep(.58,7.,max(0.,depth-focus))*3.4;
 vec3 blurred=c;vec3 bloom=vec3(0.);
 for(int i=0;i<8;i++){
  float a=float(i)*.785398;vec2 dir=vec2(cos(a),sin(a));vec2 off=dir*px;
  if(coc>.01) blurred+=texture(scene,uv+off*coc*2.).rgb;
  float scale=clamp(resolution.y/800.,.75,2.);
  vec2 outer=mat2(.924,.383,-.383,.924)*dir;
  bloom+=bloomSource(uv+off*3.4*scale)*.032+bloomSource(uv+outer*px*9.2*scale)*.013;
 }
 c=mix(c,blurred/9.,coc*.27)+bloom*strength;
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
 c=filmic(c);
 float vignette=1.-smoothstep(.25,.9,length((uv*post_region.xy+post_region.zw-.5)*vec2(1.1,.85)));c*=.90+.10*vignette;
 frag=vec4(c,1.);
}'''

SPRITE_VERTEX='''#version 330
in vec2 corner;in vec3 center;in vec2 size;in vec3 tint;in float kind;in float fade;
uniform mat4 vp;uniform vec3 camera_right;uniform vec3 camera_up;
out vec2 uv;out vec3 color;out float mode;out float opacity;flat out float phase;
void main(){
 vec3 axis=kind>7.5 ? vec3(0.,1.,0.) : camera_up;
 vec3 p=center+camera_right*corner.x*size.x+axis*corner.y*size.y;
 gl_Position=vp*vec4(p,1.);uv=corner*.5+.5;color=tint;mode=kind;opacity=fade;
phase=dot(center.xz,vec2(.73,.61));}
'''
SPRITE_FRAGMENT='''#version 330
in vec2 uv;in vec3 color;in float mode;in float opacity;flat in float phase;uniform float clock;out vec4 frag;
float hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
float noise(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x),f.y);}
float fbm(vec2 p){return noise(p)*.57+noise(p*2.03+3.1)*.28+noise(p*4.09+9.3)*.15;}
void main(){vec2 q=uv*2.-1.;float a=0.;vec3 c=color;
 if(mode<.5){
  float h=uv.y;
  vec2 flow=vec2(q.x*2.7+phase,h*3.1-clock*3.6+phase);
  float curl=fbm(flow);
  float turbulence=fbm(flow*vec2(2.4,1.6)+vec2(curl*2.,-clock*1.7));
  float bend=h*(.28*sin(h*5.-clock*4.+phase)+1.16*(curl-.5));
  float width=mix(.80,.015,h)+.56*(turbulence-.5);
  float d=abs(q.x-bend);
  float heat=1.-smoothstep(.0,.54,d-width*.53+.33*h+.28*(.54-curl));
  float flicker=smoothstep(.03,.24,h)*(1.-smoothstep(.56,1.,h-.19*(turbulence-.5)));
  float lick=abs(q.x+.12-bend*.38+sin(11.*h+phase+clock*5.)*.17);
  float lower=1.-smoothstep(.0,.13,lick-.31+.46*h-.21*(turbulence-.5));
  float foot=smoothstep(.0,.16,h-.048*(abs(q.x)+curl-.5));
  a=max(1.-smoothstep(-.11,.12,d-width),lower)*flicker*foot*.92;
  c=mix(vec3(1.48,.038,.004),vec3(2.21,.36,.014),heat);
  c+=vec3(.63,.80,.17)*smoothstep(.82,1.,heat)*(1.-h);
 }else if(mode<1.5){
  float n=fbm(q*3.+vec2(0,-clock*.7));a=exp(-dot(q,q)*3.5)*(.5+.5*n)*.27;c=vec3(.15,.18,.20);
 }else if(mode<2.5){
  float r=dot(q,q);if(r>1.)discard;float z=sqrt(1.-r);float spec=pow(max(0.,dot(normalize(vec3(q,z)),normalize(vec3(-.4,.6,.8)))),28.);
  a=(1.-smoothstep(.6,1.,r))*.55;c=color*.8+vec3(spec*2.2);
 }else if(mode<3.5){
  float sweep=q.y-.34*(q.x*q.x-.2)-.35*q.x*sin(phase);
  a=exp(-q.x*q.x*.7-sweep*sweep*18.)*(1.-smoothstep(.52,1.,abs(q.x)))*.51;c=color*1.5;
 }else if(mode<4.5){a=exp(-q.x*q.x*30.-q.y*q.y*3.);c=color*3.5;
 }else if(mode<5.5){
  // Earth dust: a dense, lumpy puff that keeps the soil colour.
  float n=fbm(q*2.4+vec2(clock*.25,-clock*.15));a=exp(-dot(q,q)*2.4)*(.40+.60*n)*.75;c=color*(.75+.45*n);
 }else if(mode<6.5){
  // Air: a turning ring of wind with an open centre.
  float r=length(q);float ang=atan(q.y,q.x);
  float band=exp(-pow((r-.62)*8.,2.));float gusts=.35+.65*max(0.,sin(ang*3.+clock*9.+r*6.));
  a=band*gusts*.45;c=color*1.25;
 }else if(mode>7.5){
  // Mist in a downward beam, anchored vertically even when looking down.
  float h=uv.y;
  float width=mix(.95,.12,h);
  float falloff=1.-smoothstep(.0,width,abs(q.x));
  a=falloff*falloff*smoothstep(.0,.72,h)*(1.-smoothstep(.88,1.,h));
 }else{
  // Electric glow: a hot core with a flickering blue halo.
  float r=dot(q,q);float flick=.75+.25*sin(clock*60.+q.x*9.);
  a=(exp(-r*9.)+exp(-r*2.2)*.45)*flick;c=mix(vec3(.55,.75,1.6),vec3(2.4,2.6,3.),exp(-r*14.));
 }
 a*=opacity;if(a<.008)discard;frag=vec4(c,a);
}'''
