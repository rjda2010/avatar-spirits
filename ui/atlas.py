"""Map relief sampled from the same terrain the player walks on."""
import math
import numpy as np
import pygame
from functools import lru_cache
from config import WORLD_LIMIT

from ui import campaign
from ui.insignia import GOLD, stamp
from world import beacon, gardens, starfall, story
from world.flight import COURSES, has_glider
from world.terrain import ATLAS_LANDMARKS, LANDMARKS, ARCHIVE, height

MAP_RECT = pygame.Rect(88, 217, 480, 480)
MAP_SPAN = 430
PIN_COLOR = (136, 234, 229)


def map_pixel(x, z):
    return (round(MAP_RECT.centerx + x * MAP_RECT.width / MAP_SPAN),
            round(MAP_RECT.centery + z * MAP_RECT.height / MAP_SPAN))


def playable_point(x, z):
    return tuple(round(max(-WORLD_LIMIT, min(WORLD_LIMIT, v))) for v in (x, z))


def world_point(pixel):
    x, y = pixel
    return playable_point((x - MAP_RECT.centerx) * MAP_SPAN / MAP_RECT.width,
                          (y - MAP_RECT.centery) * MAP_SPAN / MAP_RECT.height)


def draw_pin(surface, point):
    x, y = map_pixel(*point)
    pygame.draw.line(surface, (13, 36, 40), (x, y), (x, y - 21), 5)
    pygame.draw.line(surface, PIN_COLOR, (x, y), (x, y - 20), 2)
    flag = [(x, y - 22), (x + 16, y - 17), (x, y - 12)]
    pygame.draw.polygon(surface, PIN_COLOR, flag)
    pygame.draw.polygon(surface, (13, 36, 40), flag, 1)


def visible_landmarks(snapshot, character):
    places = ATLAS_LANDMARKS if snapshot['archive']['started'] else LANDMARKS
    progress = story.INDEX[story.current(snapshot,character)]
    return tuple(place for place in places if place['id']=='haven' or story.INDEX[place['id']]<=progress)


def draw(ui, game, player, objective, selected):
    placing = game.panel == 'place_pin'
    pin = game.map_pin(player)
    ui.title('De vier naties', 'Wereldatlas',
             'Kies een plek voor je kaartspeld.' if placing else 'Reis naar een ontdekte plek of markeer je eigen bestemming.')
    character = player['character']
    landmarks = visible_landmarks(game.snapshot, character)
    paper = terrain_relief(MAP_RECT.width,tuple(lm['id'] for lm in landmarks),story.unlocked(game.snapshot,character,'gardens'))
    ui.surface.blit(paper, MAP_RECT)
    ui.text('N', MAP_RECT.x + 12, MAP_RECT.y + 9, 15, (245, 220, 162))
    for i, place in enumerate(landmarks):
        x, y = map_pixel(place['x'], place['z'])
        found = place['id']=='archive' or place['id'] in player['character']['discovered']
        pygame.draw.circle(ui.surface, (34, 52, 50), (x, y), 6)
        pygame.draw.circle(ui.surface, (240, 216, 159), (x, y), 4, 0 if found else 1)
        label = place['name'].removeprefix('The ').split()[0]
        ui.caption(label, x + 15 + ui.font(14).size(label)[0]//2, y - 11, 14, (245,238,215))
        if placing:
            continue
        ui.buttons.append((pygame.Rect(x-11, y-11, 22, 22), 'travel:'+place['id'], found))
        y = 219 + i*46
        ui.button('', (600, y, 405, 40), 'travel:'+place['id'], found)
        ui.text(place['name'], 614, y+7, 17)
        ui.text('Reizen' if found else 'Onontdekt', 918, y+12, 12, (180, 207, 197))
        target = 'waypoint:' + place['id']
        ui.button('Gevolgd' if target==selected else 'Volgen', (1016, y, 175, 40),
                  'track:story' if target==selected else 'track:'+target, accent=target==selected)

    # Chapter markers select an objective. They never intercept pin placement.
    for title, key, icon, point in (
            ('Soravallei','gardens','gardens',gardens.VALLEY),
            ('Sterrenwacht','starfall','stars',starfall.COURT),
            ('Mistbaken','beacon','bell',beacon.ORGAN)):
        if not story.unlocked(game.snapshot,character,key):
            continue
        x,y = map_pixel(*point)
        color = PIN_COLOR if key == 'gardens' else (245,209,135)
        pygame.draw.circle(ui.surface,(15,35,38),(x,y),13)
        stamp(ui.surface,icon,(x,y),21,color)
        ui.caption(title,x,y+14,14,color)
        if not placing:
            ui.buttons.append((pygame.Rect(x-45,y-12,90,48),'track:'+key,True))

    if has_glider(player['character']):
        for course in COURSES.values():
            if not story.unlocked(game.snapshot,character,'sky:'+course.key):
                continue
            x, y = map_pixel(*course.launch)
            pygame.draw.polygon(ui.surface, (128,228,218), [(x,y-5),(x+5,y+4),(x-5,y+4)])
    if objective.position is not None and selected != 'pin':
        ui.objective_marker(*map_pixel(*objective.position), 8)
    if not placing:
        for ally in game.snapshot['players']:
            if ally['id'] == player['id'] or not ally.get('shared_pin'):
                continue
            point = ally['shared_pin']
            draw_pin(ui.surface, point)
            x,y = map_pixel(*point)
            action = 'track:party:' + ally['id']
            ui.buttons.append((pygame.Rect(x-9,y-24,28,33),action,True))
    x,y = map_pixel(player['x'], player['z'])
    yaw = game.camera.yaw
    arrow = [(x+math.sin(yaw+a)*size,y+math.cos(yaw+a)*size)
             for a,size in ((0,11),(2.47,8),(math.pi,3),(-2.47,8))]
    pygame.draw.polygon(ui.surface,(249,246,227),arrow)
    pygame.draw.polygon(ui.surface,(15,33,38),arrow,1)
    if pin is not None and not placing:
        draw_pin(ui.surface, pin)

    if placing:
        draw_pin(ui.surface, game.pin_cursor)
        x, z = game.pin_cursor
        ui.text('Kaartspeld plaatsen', 608, 242, 32, serif=True)
        ui.wrap('Klik op de kaart. Met de pijltjestoetsen kun je de speld ook verplaatsen. Houd Shift ingedrukt voor grotere stappen.', 608, 310, 495, 20)
        distance = round(((player['x']-x)**2+(player['z']-z)**2)**.5)
        ui.text(f'{distance} m van je personage', 608, 445, 20, PIN_COLOR)
        ui.button('Plaatsen en volgen', (608, 513, 255, 46), 'confirm_pin', accent=True)
        ui.button('Annuleren · Esc', (880, 513, 225, 46), 'panel:map')
        return
    # Early in the journey the atlas contains just Haven and the next destination.
    if len(landmarks)<=5:
        chapter = story.current(game.snapshot, character)
        y = 339 + len(landmarks)*23
        ui.panel((600,y,591,124),225)
        stamp(ui.surface,campaign.ICONS[chapter.split(':')[0]],(647,y+61),46,GOLD)
        ui.text(campaign.chapter_label(chapter),694,y+13,13,GOLD)
        ui.fitted(story.TITLES[chapter],693,y+34,304,23,serif=True)
        ui.wrap(story.LEADS[chapter],694,y+73,474,16,leading=1.25)
        if selected!='story':
            ui.button('Volg het verhaal',(1008,y+18,166,38),'track:story',accent=True)
    ui.text('Mijn kaartspeld', 604, 597, 22, PIN_COLOR, serif=True)
    ui.button('Verplaatsen' if pin else 'Speld plaatsen', (600, 636, 183, 41), 'place_pin', accent=not pin)
    if pin is not None:
        ui.button('Gevolgd' if selected=='pin' else 'Volgen', (796, 636, 181, 41),
                  'track:story' if selected=='pin' else 'track:pin', accent=selected=='pin')
        ui.button('Verwijderen', (990, 636, 201, 41), 'clear_pin')
    if objective.position is not None:
        ui.text('Je volgt   '+objective.title, MAP_RECT.x, 713, 17)
    if game.client and pin:
        label = 'Stop delen' if player.get('shared_pin') else 'Deel met groep'
        ui.button(label, (797,707,205,39), 'share_pin', accent=True)
    if story.unlocked(game.snapshot,character,'sky'):
        ui.button('Sky Trails', (600, 707, 183, 39), 'panel:sky')
    else:
        ui.button('Reisdagboek', (600, 707, 183, 39), 'panel:journal')


@lru_cache(maxsize=1)
def terrain_samples():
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
    valley = np.clip((43.-np.hypot(x-gardens.VALLEY[0],z-gardens.VALLEY[1]))/21.,0.,1.)[:,:,None]
    pigment = pigment*(1.-valley)+np.array([63,116,94])*valley
    pigment*=brightness[:,:,None]
    pigment*=np.where(contour_edge,.85,1.)[:,:,None]
    river=np.abs(x-(34.+8.*np.sin(z*.022)))
    water=np.clip((4.5-river)/2.3,0.,1.)
    basin_distance=np.hypot(x-ARCHIVE['x'],z-ARCHIVE['z'])
    moat=np.clip(1.-np.abs(basin_distance-21.5)/3.4,0.,1.)*.52
    water=np.maximum(water,moat)
    pigment=pigment*(1.-water[:,:,None])+np.array([55,112,129])*water[:,:,None]
    return pygame.surfarray.make_surface(pigment.clip(0,255).astype('uint8'))


@lru_cache(maxsize=4)
def terrain_relief(size, places, show_gardens, alpha=255):
    # The atlas and HUD share the height field, but each has its own raster.
    paper=pygame.transform.smoothscale(terrain_samples(),(size,size))
    def location(px,pz):
        return round((px/430.+.5)*size),round((pz/430.+.5)*size)
    for end in ATLAS_LANDMARKS[1:]:
        if end['id'] not in places:
            continue
        steps=19
        for index in range(1,steps,2):
            a,b=index/steps,(index+.57)/steps
            pygame.draw.line(paper,(159,146,102),location(end['x']*a,12+(end['z']-12)*a),
                             location(end['x']*b,12+(end['z']-12)*b))
    if show_gardens:
        for start,end in gardens.CHANNELS:
            pygame.draw.line(paper,(111,191,209),location(*start),location(*end),2)
        for bed,hue in zip(gardens.BEDS,gardens.HUES):
            pygame.draw.circle(paper,tuple(int(v*255) for v in hue),location(*bed),3)
    pygame.draw.rect(paper,(177,175,139),(0,0,size,size),1)
    paper.set_alpha(alpha)
    return paper
