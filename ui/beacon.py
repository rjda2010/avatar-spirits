"""Signal chart and visual playback for Het mistbaken."""
import math
import pygame
from world import beacon
from world.terrain import height

CREAM=(244,231,197)
GOLD=(235,187,115)
SEA=(54,127,136)
COLOURS=((107,224,217),(166,186,255),(255,201,112))


def journal(ui, character):
    stage=beacon.stage(character)
    ui.surface.fill((13,32,39))
    ui.title('Het veerboek · Haven',beacon.TITLE)
    ui.text('De eerste postvaart',80,215,34,CREAM,True)
    intro=('Bij de rivier staat een oud seinbaken. Aan de overkant wacht Ise met haar postboot. '
           'Twee roepen vertellen haar waar de vaargeul ligt.')
    ui.wrap(intro,80,277,438,21,CREAM,1.35)
    ui.text('JOUW LOGBOEK',80,450,15,GOLD)
    ui.wrap(beacon.HINTS[stage],80,487,425,20,CREAM,1.3)
    ui.panel((555,210,636,420))
    ui.text('De klokken van Haven',589,239,28,CREAM,True)
    pts=[(x,round(495+17*math.sin((x-590)/75))) for x in range(580,1166,5)]
    pygame.draw.lines(ui.surface,SEA,False,pts,3)
    for i,name in enumerate(beacon.NAMES):
        x=676+192*i
        y=416-i*23
        pygame.draw.line(ui.surface,GOLD,(x,302),(x,y-28),2)
        pygame.draw.polygon(ui.surface,COLOURS[i],[(x-12,y-27),(x+12,y-27),(x+21,y+8),(x-21,y+8)],3)
        pygame.draw.circle(ui.surface,GOLD,(x,y+11),4)
        ui.text(name,x,523,22,CREAM,center=True)
        ui.text(('laag','midden','hoog')[i],x,556,16,COLOURS[i],center=True)
    ui.button('Volg het baken',(80,667,260,48),'track:beacon',accent=True)
    if stage==beacon.DONE:
        ui.button('Gebruik loodslicht',(673,667,240,48),'track:pilot_light',accent=True)
    ui.button('Terug naar dagboek',(373,667,251,48),'panel:journal')


def signals(ui, game, snapshot, player):
    if math.hypot(player['x']-beacon.ORGAN[0],player['z']-beacon.ORGAN[1])>20:
        return
    stage=beacon.stage(player['character'])
    if stage not in (1,2):
        return
    active=beacon.demo_note(player,snapshot['time'])
    for i,(x,z) in enumerate(beacon.BELLS):
        point=game.camera.project(x,height(x,z)+3.90,z,ui.w,ui.h)
        if point and 70<point[0]<ui.w-70 and 125<point[1]<550:
            px,py=map(int,point)
            ui.panel((px-48,py-4,96,26),210)
            ui.text(beacon.NAMES[i],px,py,15,COLOURS[i],True,center=True)
    score=beacon.SCORES[stage-1]
    elapsed=snapshot['time']-player.get('beacon_demo',-100.)
    playing=0<=elapsed<len(score)*beacon.BEAT
    ui.panel((478,514,324,49),210)
    ui.text(f'Roep {stage}   ·   '+('luister' if playing else 'speel'),495,529,16,CREAM)
    for i,note in enumerate(score):
        centre=(673+30*i,539)
        sounded=i<int(elapsed/beacon.BEAT) if playing else i<player.get('beacon_count',0)
        pygame.draw.circle(ui.surface,COLOURS[note] if sounded else (136,150,149),centre,7,0 if sounded else 1)
        if playing and int(elapsed/beacon.BEAT)==i and active is not None:
            pygame.draw.circle(ui.surface,COLOURS[note],centre,10)
            ui.text(beacon.NAMES[note],640,476,21,COLOURS[note],True,center=True)
