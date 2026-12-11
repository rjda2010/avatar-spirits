"""Waykeeper lamps and their stamped brass trail signs."""
import math

import numpy as np

from engine.geometry import cone, cube, transformed, triangle
from world import lanterns
from world.terrain import height


CEDAR = (.48, .29, .15)
PATINA = (.16, .32, .30)
BRASS = (.82, .58, .28)
ENAMEL = (.08, .20, .22)

# Each stamp is assembled from convex pieces of brass.
SIGNS = {
    'haven': (
        ((0, .92), (.20, 0), (0, -.92), (-.20, 0)),
        ((-.79, 0), (0, .23), (.79, 0), (0, -.23)),
    ),
    'reed': (
        ((-.14, -.85), (-.04, .52), (.08, .53), (0, -.85)),
        ((-.10, .31), (-.17, .50), (-.12, .89), (.06, .95), (.14, .78), (.08, .40)),
        ((-.08, -.68), (-.54, -.28), (-.78, .35), (-.46, .10), (-.10, -.36)),
        ((-.05, -.74), (.24, -.25), (.75, .21), (.56, -.31), (.10, -.81)),
    ),
    'eave': (
        ((-.93, -.34), (-.78, -.05), (0, .65), (0, .28)),
        ((0, .65), (.78, -.05), (.93, -.34), (0, .28)),
        ((-.48, -.49), (.48, -.49), (.48, -.69), (-.48, -.69)),
    ),
    'wing': (
        ((-.64, -.75), (-.61, -.25), (.82, .88), (.52, .26)),
        ((-.56, -.38), (-.48, .00), (.26, .83), (.15, .38)),
        ((-.46, -.41), (.16, -.26), (.79, .29), (.18, .07)),
    ),
}


def waypost_meshes():
    pieces = []
    wood = cube()
    wood[:, 9] = 2.
    block = cube()

    def layer(mesh, y, scale, color):
        pieces.append(transformed(mesh, (0, y, 0), scale, color))

    def tier(bottom, top, y, h, color):
        layer(cone(8, top / bottom), y, (bottom, h, bottom), color)

    tier(.46, .38, .13, .20, (.44, .47, .44))
    tier(.37, .25, .37, .11, (.57, .56, .47))
    layer(wood, 1.26, (.16, .85, .16), CEDAR)
    layer(block, 1.49, (.35, .44, .35), BRASS)
    layer(block, 1.49, (.356, .39, .356), ENAMEL)
    tier(.22, .45, 2.12, .10, PATINA)
    tier(.45, .41, 2.24, .025, BRASS)
    for angle in (.25, .75, 1.25, 1.75):
        x, z = .45 * math.cos(angle * math.pi), .45 * math.sin(angle * math.pi)
        pieces.append(transformed(wood, (x, 2.71, z), (.032, .48, .032), CEDAR))
    tier(.49, .68, 3.17, .06, PATINA)
    tier(.68, .65, 3.24, .025, BRASS)
    tier(.65, .28, 3.375, .11, PATINA)
    tier(.28, .09, 3.57, .085, PATINA)
    tier(.091, .028, 3.71, .06, BRASS)
    stand = np.concatenate(pieces)
    meshes = {}
    for name, polygons in SIGNS.items():
        # All four faces carry the same symbol so it can be read from the trail.
        embossing = []
        for polygon in polygons:
            face_points = [(a * .32, 1.49 + b * .37, .36) for a, b in polygon]
            for i in range(1, len(face_points)-1):
                triangle(embossing, face_points[0], face_points[i+1], face_points[i], (.99, .84, .52))
        face = np.asarray(embossing, dtype='f4')
        face[:, 3:6] = (0., 0., 1.)
        faces = [transformed(face, (0, 0, 0), (1, 1, 1), (1, 1, 1), i * math.pi / 2)
                 for i in range(4)]
        meshes['waypost_' + name] = np.concatenate([stand, *faces])
    return meshes


def wayposts(renderer, viewer, t, near, lights):
    stage = lanterns.progress(viewer['character']) if viewer else 0
    for index, post in enumerate((lanterns.START, *lanterns.LIGHTS)):
        x, z = post['x'], post['z']
        if not near(x, z):
            continue
        y = height(x, z)
        lit = index == 0 or stage >= index + 1
        renderer.add('waypost_' + post['id'], (x, y, z), (1., 1., 1.), (1., 1., 1.))
        renderer.add('paper_lantern' if lit else 'unlit_lantern', (x, y+2.72, z),
                     (.31, .39, .31), (1., .73, .37) if lit else (.36, .51, .54))
        if lit:
            lights.append((x, y + 2.69, z, 7., (1., .56, .23)))
            for spark in range(5):
                phase = (t * .36 + spark * .2 + index * .27) % 1.
                angle = spark * 2.4 + phase * .9
                r = .46 + .18 * phase
                size = .034 * math.sin(math.pi * phase)
                renderer.add('sphere', (x+r*math.cos(angle), y+2.82+phase*1.52, z+r*math.sin(angle)),
                             (size, size*1.45, size), (1., .72, .29), glow=.7)
