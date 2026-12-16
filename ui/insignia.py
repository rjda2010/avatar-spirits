"""Hand-drawn game symbols. Rasterize once at high resolution, then reuse."""
from functools import lru_cache
import math
import pygame

PAPER = (244, 238, 219)
GOLD = (238, 199, 129)
MINT = (139, 224, 202)
MUTED = (167, 193, 193)
NIGHT = (12, 31, 39)
ELEMENT_NAMES = {'fire':'Vuur', 'air':'Lucht', 'water':'Water', 'earth':'Aarde'}


def stamp(surface, key, center, size, color=GOLD):
    image = glyph(key, size, tuple(color))
    surface.blit(image, image.get_rect(center=center))


@lru_cache(maxsize=112)
def glyph(key, size, color):
    image = pygame.Surface((128,128), pygame.SRCALPHA)
    dark = tuple(round(v*.49) for v in color)
    pale = tuple(round(255*.5+v*.5) for v in color)

    def fill(points, pigment=color):
        pygame.draw.polygon(image, pigment, points)

    def line(points, pigment=color, weight=7, closed=False):
        pygame.draw.lines(image,pigment,closed,points,weight)
        for point in points:
            pygame.draw.circle(image,pigment,point,weight//2)

    def gem(cx, cy, r, pigment=color):
        fill(((cx,cy-r),(cx+r*.62,cy),(cx,cy+r),(cx-r*.62,cy)),pigment)

    if key=='fire':
        fill([(63,4),(92,38),(91,65),(104,50),(111,76),(104,99),(88,114),
              (68,122),(42,117),(22,100),(15,76),(26,45),(34,63),(52,43)])
        fill([(65,53),(79,76),(77,86),(87,81),(84,102),(66,119),(49,105),
              (44,87),(58,74)],NIGHT)
        gem(65,102,17,pale)
    elif key=='water':
        line([(64,8),(33,49),(22,72),(25,93),(39,110),(56,117),
              (76,117),(92,109),(105,92),(107,71),(96,49),(64,8)],weight=8)
        line([(24,82),(40,71),(52,70),(76,81),(91,81),(104,72)],weight=7)
        line([(43,89),(59,92),(74,98),(86,97)],pale,5)
    elif key=='earth':
        fill([(6,102),(63,13),(122,102)])
        fill([(27,92),(63,35),(100,92)],NIGHT)
        fill([(44,89),(63,60),(83,89)],pale)
        line([(13,115),(115,115)],weight=8)
    elif key=='air':
        points=[]
        for i in range(108):
            t=i/107
            a=math.tau*1.83*t+2.25
            radius=55-48*t
            points.append((62+radius*math.cos(a),63+radius*math.sin(a)))
        line(points,weight=9)
        line([(38,109),(71,109),(89,104),(104,92)],pale,6)
    elif key=='tonic':
        fill([(48,15),(80,15),(80,39),(103,64),(99,100),(82,116),(46,116),
              (29,100),(25,64),(48,39)],dark)
        fill([(32,69),(56,65),(79,72),(96,69),(92,97),(78,109),(48,109),(36,96)])
        line([(41,62),(54,46),(54,28)],pale,5)
        fill([(41,19),(87,19),(87,29),(41,29)],GOLD)
        fill([(47,5),(81,5),(79,16),(49,16)],(183,125,72))
        line([(64,73),(64,99)],PAPER)
        line([(51,86),(77,86)],PAPER)
    elif key=='essence':
        for side in (-1,1):
            line([(64+side*x,y) for x,y in ((17,98),(37,87),(48,67),(42,46),(31,39))],color,5)
            gem(64+side*31,32,12,pale)
        gem(64,63,53,dark)
        fill([(64,10),(95,63),(64,77)])
        fill([(64,10),(64,77),(33,63)],pale)
        fill([(33,63),(64,77),(64,116)],color)
        gem(64,63,16,PAPER)
    elif key=='relic':
        for radius,weight,tint in ((53,5,dark),(46,7,color),(35,3,pale)):
            pygame.draw.circle(image,tint,(64,64),radius,weight)
        for i in range(8):
            a=math.pi*i/4
            center=(64+int(52*math.cos(a)),64+int(52*math.sin(a)))
            pygame.draw.circle(image,pale,center,5)
        gem(64,64,32,color)
        gem(64,64,18,NIGHT)
        gem(64,64,10,pale)
    elif key=='defense':
        line([(64,10),(111,29),(99,80),(84,102),(64,118),(44,102),(29,80),(17,29)],closed=True)
        fill([(64,29),(92,40),(82,78),(64,96)],pale)
    elif key in ('mobility','dodge'):
        for i in (0,34):
            line([(43+i,22),(11+i,63),(43+i,104)],weight=10)
        line([(73,63),(117,63)],weight=9)
    elif key=='offense':
        for i in range(4):
            a=math.pi*i/2
            fill([(64+dx*math.cos(a)-dy*math.sin(a),64+dx*math.sin(a)+dy*math.cos(a))
                  for dx,dy in ((60,0),(14,13),(0,0),(14,-13))])
        pygame.draw.circle(image,color,(64,64),32,5)
    elif key=='locked':
        pygame.draw.arc(image,color,(33,13,62,81),0,math.pi,10)
        pygame.draw.rect(image,color,(18,52,92,64),border_radius=10)
        pygame.draw.circle(image,NIGHT,(64,79),10)
        line([(64,79),(64,96)],NIGHT,9)
    elif key=='ferry':
        line([(10,77),(39,105),(92,105),(118,77),(10,77)])
        fill([(58,12),(58,63),(20,63)])
        fill([(69,25),(69,63),(102,63)],pale)
    elif key=='moon':
        pygame.draw.circle(image,color,(62,64),52)
        pygame.draw.circle(image,(0,0,0,0),(81,48),46)
        gem(85,62,19,pale)
    elif key=='lantern':
        line([(44,25),(25,44),(25,81),(44,101),(84,101),(103,81),(103,44),(84,25)],closed=True)
        for y in (11,114):
            line([(46,y),(82,y)],weight=8)
        gem(64,64,30,pale)
    elif key=='bell':
        line([(63,9),(63,20)])
        line([(14,91),(26,73),(36,37),(48,23),(79,23),(91,37),(101,73),(113,91)],closed=True)
        pygame.draw.circle(image,pale,(64,107),10)
    elif key=='gardens':
        for sign in (-1,1):
            line([(64+sign*x,y) for x,y in ((0,105),(26,101),(47,77),(54,40),(32,47),(17,66),(0,105))],weight=6)
        line([(41,44),(64,10),(87,44)])
        gem(64,51,18,pale)
    elif key=='stars':
        gem(60,63,57)
        fill([(8,65),(60,50),(115,65),(60,80)])
        gem(101,26,17,pale)
        gem(24,99,13,pale)
    else:
        raise KeyError(key)
    return pygame.transform.smoothscale(image,(size,size))
