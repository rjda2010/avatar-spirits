import os,sys,time
sys.path.insert(0,os.path.dirname(os.path.dirname(__file__)))
import pygame
from engine.renderer import Renderer
from engine.camera import Camera
from effects.particles import Effects
from world.simulation import Simulation
from player.progression import new_character
pygame.init();pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MAJOR_VERSION,3);pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MINOR_VERSION,3);pygame.display.gl_set_attribute(pygame.GL_CONTEXT_PROFILE_MASK,pygame.GL_CONTEXT_PROFILE_CORE)
pygame.display.set_mode((1280,800),pygame.OPENGL|pygame.DOUBLEBUF)
s=Simulation();p=s.add_player('local',new_character('Ruben','fire'));r=Renderer(1280,800);c=Camera();fx=Effects();ui=pygame.Surface((1280,800),pygame.SRCALPHA)
for i in range(60):
 pygame.event.pump();s.step(1/30);c.update(p,1/30,1.6,i/30);r.render(s.snapshot(),c,fx,ui,i/30,1/30);pygame.display.flip()
r.screenshot('screenshots/phase1.png');print('3D frame rendered:',r.ctx.info['GL_RENDERER']);pygame.quit()
