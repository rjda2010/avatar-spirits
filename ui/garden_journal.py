"""Watercourse guide and in-world interaction prompts for Soravallei."""
import math
import pygame
from world import gardens, story
from world.terrain import height

CREAM = (246,238,216)
MUTED = (171,195,191)
GOLD = (249,202,119)
WET = (126,229,226)
DRY = (64,98,102)


def chart_point(place):
    x,z = place
    return round(408+(120-x)*13.2), round(249+(164-z)*8.55)


def draw(ui, g, p, objective):
    c = p['character']
    stage = gardens.stage(c)
    fork, flower = gardens.route(c)
    ui.overlay()
    ui.panel((48,36,1184,728),248)
    ui.title('Soravallei',gardens.TITLE)
    ui.text('De waterval',408,193,23,GOLD,True,True)
    s = ui.surface
    for i,(start,end) in enumerate(gardens.CHANNELS):
        a,b = chart_point(start),chart_point(end)
        active = i in (0,fork,flower+3)
        pygame.draw.line(s, WET if active else DRY, a, b, 5)
        if active:
            for j in range(3):
                u = (g.elapsed*.44+j/3)%1.
                xy = (round(a[0]+(b[0]-a[0])*u),round(a[1]+(b[1]-a[1])*u))
                pygame.draw.circle(s,CREAM,xy,4)
    for i,point in enumerate(gardens.GATES):
        x,y = chart_point(point)
        pygame.draw.circle(s,(22,42,45),(x,y),21)
        pygame.draw.circle(s,GOLD if objective.position==point else MUTED,(x,y),20,2)
        dx = -1 if c.get('sluices',0)&(1<<i) else 1
        pygame.draw.line(s,GOLD,(x-10*dx,y-9),(x+10*dx,y+9),3)
        pygame.draw.circle(s,GOLD,(x+10*dx,y+9),4)
    for i,point in enumerate(gardens.BEDS):
        x,y = chart_point(point)
        color = tuple(int(255*v) for v in gardens.HUES[i])
        if i==stage-1:
            pygame.draw.circle(s,GOLD,(x,y),35,1)
        for j in range(6):
            a = math.tau*j/6
            center = x+round(14*math.cos(a)),y+round(14*math.sin(a))
            pygame.draw.circle(s,color,center,10,0 if i<stage-1 else 2)
        pygame.draw.circle(s,GOLD,(x,y),7)
        ui.text(gardens.NAMES[i],x,y+42,18,CREAM,True,True)
    ui.text('Het water stroomt naar de '+gardens.NAMES[flower]+'.',408,616,18,WET,center=True)
    ui.text(f'{min(4,max(0,stage-1))} VAN 4 BLOEMEN IN BLOEI',777,208,15,GOLD)
    ui.wrap(objective.instruction,777,250,391,21,CREAM,1.3)
    ui.line(777,369,391)
    ui.text('Markt van Mees',777,397,25,CREAM,True)
    ui.wrap('Bij de blauwe kraam ruil je vier druppels essentie voor een reliek. Bij de rode koop je voor één reliek twee drankjes.',
            777,444,395,18,MUTED)
    if stage == gardens.COMPLETE:
        bag = c['inventory']
        ui.text(f'In je tas    {bag["essence"]} essentie    ·    {bag["relic"]} relieken',777,566,17,WET)
    else:
        ui.wrap('Laat het rad draaien om de markt te openen.',777,566,395,18,GOLD)
    ui.line(90,668,1095)
    ui.button('Terug naar dagboek',(90,695,264,44),'panel:journal')
    ui.button('Volg op het kompas',(900,695,285,44),'track:gardens',accent=True)


def hud(ui,g,p,s):
    if not gardens.nearby(p,gardens.VALLEY,44.) or p.get('gliding') or p.get('sky_run'):
        return
    c = p['character']
    day = s['day_time']
    labels = [(gardens.resident(day),'Nima',3.65),(gardens.resident(day,True),'Mees',3.65)]
    if g.tracked_objective == 'gardens' or (g.tracked_objective == 'story' and story.current(s,c)=='gardens'):
        _,target = gardens.objective(c,day)
        if target in gardens.GATES:
            labels.append((target,'Sluis',2.6))
        if target in gardens.BEDS:
            labels.append((target,gardens.NAMES[gardens.BEDS.index(target)],2.8))
        if target == gardens.CAVE:
            labels.append((target,'Achter het water',3.2))
    if gardens.stage(c) == gardens.COMPLETE:
        labels.extend(zip(gardens.MARKET, ('Relieken','Drankjes'), (5.2,5.2)))
    for (x,z),title,h in labels:
        if not gardens.nearby(p,(x,z),37.):
            continue
        pos = g.camera.project(x,height(x,z)+h,z,1280,800)
        if pos and 78<pos[0]<1202 and 98<pos[1]<505:
            ui.caption(title,*pos,17,CREAM,True)
    action = gardens.contact(p,day)
    if action:
        ui.caption(g.settings['controls']['interact'].upper()+'    '+action[2],640,553,20,GOLD)
