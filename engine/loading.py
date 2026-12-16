"""Display a short native loading card before baking the 3D environment."""
from functools import lru_cache

import moderngl
import numpy as np
import pygame
from ui.insignia import GOLD, PAPER, stamp
from config import ROOT


@lru_cache(maxsize=1)
def title_art():
    return pygame.image.load(str(ROOT/'assets'/'textures'/'lantern_haven.png')).convert()


def loading_card(w,h,entering_world):
    surface = pygame.Surface((w,h))
    art = title_art()
    scale = max(w/art.get_width(),h/art.get_height())
    plate = pygame.transform.smoothscale(art,(round(art.get_width()*scale),round(art.get_height()*scale)))
    surface.blit(plate,plate.get_rect(center=(w//2,h//2)))
    shade = pygame.Surface((1,h),pygame.SRCALPHA)
    for y in range(h):
        shade.set_at((0,y),(5,22,29,int(122+114*y/h)))
    surface.blit(pygame.transform.scale(shade,(w,h)),(0,0))
    def title(label,offset,size,color,serif=False):
        font = 'Georgia,DejaVu Serif' if serif else 'Segoe UI,Arial,DejaVu Sans'
        run = pygame.font.SysFont(font,size).render(label,True,color)
        surface.blit(run,run.get_rect(center=(w//2,h//2+offset)))
    title('A V A T A R',-103,24,GOLD)
    title('Spirits of the Four Nations',-42,51,PAPER,True)
    for side in (-1,1):
        pygame.draw.line(surface,GOLD,(w//2+117*side,h//2+39),(w//2+268*side,h//2+39))
    for i,element in enumerate(('water','earth','fire','air')):
        stamp(surface,element,(w//2-75+i*50,h//2+39),33,GOLD)
    title('De wereld wordt opgebouwd…' if entering_world else 'De reis wordt voorbereid…',118,20,PAPER)
    if entering_world:
        title('Via het reismenu kun je de uitleg op elk moment teruglezen.',h//2-62,17,PAPER)
    return surface


def show_loading(w,h,entering_world=False):
    ctx=moderngl.create_context(require=330)
    program=ctx.program(vertex_shader='''#version 330
in vec2 p;out vec2 uv;void main(){uv=p*.5+.5;gl_Position=vec4(p,0,1);}''',fragment_shader='''#version 330
in vec2 uv;uniform sampler2D image;out vec4 c;void main(){c=texture(image,vec2(uv.x,1.-uv.y));}''')
    surface = loading_card(w,h,entering_world)
    ctx.screen.use()
    ctx.viewport = (0,0,*pygame.display.get_window_size())
    ctx.disable(moderngl.DEPTH_TEST|moderngl.BLEND)
    texture=ctx.texture((w,h),3,pygame.image.tobytes(surface,'RGB'));texture.use();program['image']=0
    buffer=ctx.buffer(np.array([-1,-1,1,-1,-1,1,1,1],dtype='f4').tobytes());vao=ctx.vertex_array(program,[(buffer,'2f','p')]);vao.render(moderngl.TRIANGLE_STRIP);pygame.display.flip();pygame.event.pump()
    vao.release();buffer.release();texture.release();program.release()
