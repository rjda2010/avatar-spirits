"""Soft shader-driven flames, smoke, water droplets, and wind streaks."""
import numpy as np
import moderngl
from engine.shaders import SPRITE_VERTEX,SPRITE_FRAGMENT

class SpriteRenderer:
    def __init__(self,ctx):
        self.ctx=ctx;self.program=ctx.program(vertex_shader=SPRITE_VERTEX,fragment_shader=SPRITE_FRAGMENT)
        quad=ctx.buffer(np.array([-1,-1,1,-1,-1,1,1,1],dtype='f4').tobytes());self.buffer=ctx.buffer(reserve=4096*40)
        self.vao=ctx.vertex_array(self.program,[(quad,'2f','corner'),(self.buffer,'3f 2f 3f 1f 1f /i','center','size','tint','kind','fade')]);self.items=[]
    def add(self,pos,size,color,kind=0,fade=1):self.items.append((*pos,*size,*color,kind,fade))
    def render(self,camera,time,framebuffer):
        if not self.items:return
        # Back-to-front alpha blending keeps soft smoke and water coherent.
        eye=camera.eye;self.items.sort(key=lambda p:(p[0]-eye[0])**2+(p[1]-eye[1])**2+(p[2]-eye[2])**2,reverse=True)
        arr=np.array(self.items,dtype='f4')
        if arr.nbytes>self.buffer.size:self.buffer.orphan(arr.nbytes)
        self.buffer.write(arr.tobytes());self.program['vp'].write(camera.vp.T.astype('f4').tobytes())
        forward=np.array(camera.target)-eye;forward/=max(np.linalg.norm(forward),1e-6);right=np.cross(forward,[0,1,0]);right/=max(np.linalg.norm(right),1e-6);up=np.cross(right,forward)
        self.program['camera_right'].value=tuple(right);self.program['camera_up'].value=tuple(up);self.program['clock']=time
        self.ctx.enable(moderngl.BLEND);self.ctx.blend_func=moderngl.SRC_ALPHA,moderngl.ONE_MINUS_SRC_ALPHA;framebuffer.depth_mask=False
        self.vao.render(moderngl.TRIANGLE_STRIP,instances=len(self.items));framebuffer.depth_mask=True;self.ctx.disable(moderngl.BLEND);self.items.clear()
