"""Map relief sampled from the same terrain the player walks on."""
import numpy as np
import pygame

from world.terrain import ATLAS_LANDMARKS, ARCHIVE, height


def terrain_relief(size):
    grid=np.linspace(-215.,215.,144,dtype='f4')
    x,z=np.meshgrid(grid,grid,indexing='ij')
    elevation=np.array([[height(float(px),float(pz)) for pz in grid] for px in grid],dtype='f4')
    slope_x,slope_z=np.gradient(elevation)
    hillshade=np.clip(-slope_x*.37+slope_z*.41,-1.2,1.15)
    brightness=.92+hillshade*.27
    contour=np.floor(elevation/2.8)
    contour_edge=(contour!=np.roll(contour,1,axis=0)) | (contour!=np.roll(contour,1,axis=1))
    frost=np.clip((-z-25.)/18,0.,1.)*np.clip((30-x)/19,0.,1.)
    highland=np.clip((-z-25.)/18,0.,1.)*np.clip((x-11)/19,0.,1.)
    ash=np.clip((x-49.)/17,0.,1.)*np.clip((z+41)/21,0.,1.)
    grove=np.maximum(0.,1.-frost-highland-ash)
    pigment=(grove[:,:,None]*[75,107,78]+frost[:,:,None]*[126,152,159]
             +highland[:,:,None]*[104,123,100]+ash[:,:,None]*[130,91,69])
    pigment*=brightness[:,:,None]
    pigment*=np.where(contour_edge,.85,1.)[:,:,None]
    river=np.abs(x-(34.+8.*np.sin(z*.022)))
    water=np.clip((4.5-river)/2.3,0.,1.)
    basin_distance=np.hypot(x-ARCHIVE['x'],z-ARCHIVE['z'])
    moat=np.clip(1.-np.abs(basin_distance-21.5)/3.4,0.,1.)*.52
    water=np.maximum(water,moat)
    pigment=pigment*(1.-water[:,:,None])+np.array([55,112,129])*water[:,:,None]
    paper=pygame.surfarray.make_surface(pigment.clip(0,255).astype('uint8'))
    paper=pygame.transform.smoothscale(paper,(size,size))
    def location(px,pz):
        return round((px/430.+.5)*size),round((pz/430.+.5)*size)
    for end in ATLAS_LANDMARKS[1:]:
        steps=19
        for index in range(1,steps,2):
            a,b=index/steps,(index+.57)/steps
            pygame.draw.line(paper,(159,146,102),location(end['x']*a,12+(end['z']-12)*a),
                             location(end['x']*b,12+(end['z']-12)*b))
    pygame.draw.rect(paper,(177,175,139),(0,0,size,size),1)
    return paper
