"""Display a short native loading card before baking the 3D environment."""
import pygame,moderngl,numpy as np
from config import ROOT

def show_loading(w,h,entering_world=False):
    ctx=moderngl.create_context(require=330)
    program=ctx.program(vertex_shader='''#version 330
in vec2 p;out vec2 uv;void main(){uv=p*.5+.5;gl_Position=vec4(p,0,1);}''',fragment_shader='''#version 330
in vec2 uv;uniform sampler2D image;out vec4 c;void main(){c=texture(image,vec2(uv.x,1.-uv.y));}''')
    plate=pygame.image.load(str(ROOT/'assets'/'textures'/'moonwake_horizon.png'))
    scale=max(w/plate.get_width(),h/plate.get_height())
    plate=pygame.transform.smoothscale(plate,(round(plate.get_width()*scale),round(plate.get_height()*scale)))
    surface=pygame.Surface((w,h))
    surface.blit(plate,plate.get_rect(center=(w//2,h//2)))
    shade=pygame.Surface((w,h),pygame.SRCALPHA)
    shade.fill((7,21,32,150))
    surface.blit(shade,(0,0))
    def text(label,y,size,color,font):
        f=pygame.font.SysFont(font,size);im=f.render(label,True,color);surface.blit(im,im.get_rect(midtop=(w//2,y)))
    text('AVATAR',204,72,(236,234,212),'Georgia,DejaVu Serif');text('SPIRITS OF THE FOUR NATIONS',301,24,(222,192,121),'Avenir Next,Arial,DejaVu Sans')
    pygame.draw.line(surface,(175,158,105),(w//2-160,365),(w//2+160,365),1)
    text('Entering the four nations…' if entering_world else 'Opening the spirit sea…',408,21,(207,220,209),'Helvetica Neue,Arial,DejaVu Sans')
    ctx.screen.use()
    ctx.disable(moderngl.DEPTH_TEST|moderngl.BLEND)
    texture=ctx.texture((w,h),3,pygame.image.tobytes(surface,'RGB'));texture.use();program['image']=0
    buffer=ctx.buffer(np.array([-1,-1,1,-1,-1,1,1,1],dtype='f4').tobytes());vao=ctx.vertex_array(program,[(buffer,'2f','p')]);vao.render(moderngl.TRIANGLE_STRIP);pygame.display.flip();pygame.event.pump()
    vao.release();buffer.release();texture.release();program.release()
