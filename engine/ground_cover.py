"""One stable planting per world, streamed to GPU in camera-local batches."""
from math import floor
import numpy as np
from world.gardens import VALLEY
from world.terrain import ARCHIVE, ATLAS_LANDMARKS, biome, garden_planted, height

CHUNK = 20


def sow(count=174000):
    rng = np.random.default_rng(909)
    x,z = rng.uniform(-205.,205.,(2,count))
    keep = (np.abs(x-34.-8.*np.sin(z*.022)) > 5.)
    keep &= (x-ARCHIVE['x'])**2+(z-ARCHIVE['z'])**2 >= 625.
    keep &= (x+45.)**2+(z-166.)**2 >= 225.
    keep &= x*x+(z-12.)**2 >= 13.
    for hx,hz in ((-12,15),(12,23),(-13,29)):
        keep &= (np.abs(x-hx)>=3.9) | (np.abs(z-hz)>=3.6)
    patch = np.sin(x*.28+z*.12)*np.cos(z*.20-x*.13)
    keep &= (patch >= -.40) | (rng.random(count) >= .67)
    width = rng.uniform(1.25,2.12,count)**2
    for end in ATLAS_LANDMARKS[1:]:
        dx,dz = end['x'],end['z']-12.
        u = np.clip((x*dx+(z-12.)*dz)/(dx*dx+dz*dz),0.,1.)
        keep &= (x-u*dx)**2 + (z-12.-u*dz)**2 >= width
    x,z,patch = x[keep],z[keep],patch[keep]
    keep = np.fromiter((biome(a,b) in ('earth','air') for a,b in zip(x,z)),bool,len(x))
    # Test the same precision as the instance buffer, including at the water's edge.
    x,z = x.astype('f4'),z.astype('f4')
    for i in np.flatnonzero(keep & ((x-VALLEY[0])**2+(z-VALLEY[1])**2<48**2)):
        keep[i] = (abs(x[i]-120.) > 1.65 and abs(z[i]-129.) > 1.65
                   and garden_planted(x[i],z[i]))
    x,z,patch = x[keep],z[keep],patch[keep]
    n = len(x)
    plants = np.zeros((n,14),dtype='f4')
    plants[:,0],plants[:,2] = x,z
    plants[:,1] = np.fromiter((height(float(a),float(b))-.035 for a,b in zip(x,z)),'f4',n)
    plants[:,3:6] = (rng.uniform(.38,.69,n)*(.85+.21*patch))[:,None]
    plants[:,6] = rng.uniform(0.,np.pi*2,n)
    plants[:,9:12] = np.stack((.38+.10*patch,.54+.03*patch,np.full(n,.246)),axis=1)*rng.uniform(.72,1.10,(n,1))
    plants[:,12:] = (-1.,1.)
    return plants


class GroundCover:
    def __init__(self):
        plants = sow()
        cells = np.floor(plants[:,(0,2)]/CHUNK).astype('i4')
        keys = cells[:,0]*64+cells[:,1]
        order = np.argsort(keys,kind='stable')
        offsets = np.r_[0,np.flatnonzero(np.diff(keys[order]))+1,len(order)]
        self.cells = {tuple(cells[order[start]]):plants[order[start:end]]
                      for start,end in zip(offsets,offsets[1:])}
        self.key = None
        self.draws = []

    def upload(self, renderer, target):
        radius = renderer.preset['grass']
        if not radius:
            return []
        cx,cz = 2*round(float(target[0])*.5),2*round(float(target[2])*.5)
        key = cx,cz,renderer.quality
        if key == self.key:
            return self.draws
        # The three plant VAOs have dedicated buffers. Other render passes leave them intact.
        chunks = [self.cells[(i,j)]
                  for i in range(floor((cx-radius)/CHUNK),floor((cx+radius)/CHUNK)+1)
                  for j in range(floor((cz-radius)/CHUNK),floor((cz+radius)/CHUNK)+1)
                  if (i,j) in self.cells]
        self.key = key
        self.draws = []
        if not chunks:
            return []
        grass = np.concatenate([cell[::renderer.preset['grass_step']] for cell in chunks])
        dist2 = (grass[:,0]-cx)**2+(grass[:,2]-cz)**2
        renderer.batches['grass'] = grass[dist2 < radius**2]
        renderer.batches['meadow'] = grass[dist2 < min(33,radius)**2]
        # Use world coordinates rather than the visible list index to anchor blossoms.
        code = (np.floor(grass[:,0]*31)+np.floor(grass[:,2]*19)).astype('i4')
        chosen = (dist2 < min(26,radius)**2) & (code%9==0)
        flowers = grass[chosen]
        flowers[:,9:12] = np.array([(.97,.78,.28), (.98,.93,.75), (.89,.53,.74)])[code[chosen]//9%3]
        renderer.batches['blossom'] = flowers
        self.draws = renderer.upload_instances()
        return self.draws
