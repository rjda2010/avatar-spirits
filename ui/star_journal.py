"""Lio's flight chart and live star-catching cues."""
import math
import pygame
from world import starfall as story
from world.terrain import height
from ui.moonwake import spaced

GOLD = (249,200,112)
MINT = (142,227,218)
CREAM = (249,241,221)
FAINT = (168,190,195)
DESCRIPTIONS = (
    'Een lichtmot ontsnapt uit Ises postzak. Drie koperen schijven houden de eerste regel van een brief verborgen.',
    'Een zilveren draad slingert door de vallei. Breng Lio door vijf bogen naar de sterrenwacht.',
    'Vijf gaatjes in de envelop. Vijf sterren om de laatste woorden te lezen. Aan wie geef je de brief?'
)


def gleam(surface, x, y, radius, color):
    points = []
    for i in range(8):
        angle = math.pi*i/4
        r = radius if i%2 == 0 else radius*.26
        points.append((x+math.cos(angle)*r,y+math.sin(angle)*r))
    pygame.draw.polygon(surface,color,points)


def draw(ui, g, p, objective):
    c = p['character']
    step = story.stage(c)
    page = story.chapter(step)
    ui.overlay()
    ui.panel((48,36,1184,728),249)
    s = ui.surface
    spaced(ui,'UIT HET DAGBOEK VAN '+c['name'].upper(),93,80,12,GOLD,2)
    ui.text(story.TITLE,90,111,46,CREAM,True)
    ui.line(92,185,1094)
    for i, title in enumerate(story.CHAPTERS):
        y = 221+i*137
        complete = i < page or step >= story.DONE
        color = MINT if complete else GOLD if i == page else FAINT
        if i < 2:
            pygame.draw.line(s,(*color,125),(114,y+34),(114,y+140))
        pygame.draw.circle(s,color,(114,y+17),13,1)
        gleam(s,114,y+17,10 if i<=page else 4,color)
        ui.text(title,151,y,26,color,True)
        ui.wrap(DESCRIPTIONS[i] if i<=page else 'De inkt is nog onleesbaar.',152,y+42,480,18,CREAM if i<=page else FAINT)
    # A constellation in the shape of the courier, revealed as the letter unfolds.
    for i in range(89):
        pygame.draw.circle(s,(88,126,144),(702+(i*137)%461,220+(i*i*13)%229),1)
    for side in (-1,1):
        wing = [(926+side*x,338+y) for x,y in ((0,-9),(57,-64),(184,-98),(146,-9),(88,7),(123,36),(74,104),(31,25),(0,14))]
        pygame.draw.aalines(s,(95,155,161),True,wing)
        for i,(x,y) in enumerate(wing):
            gleam(s,x,y,6+2*math.sin(g.elapsed+i),GOLD if i<=step else MINT)
    gleam(s,926,338,22,GOLD)
    spaced(ui,'JE VOLGENDE STAP' if step < story.DONE else 'BRIEF BEZORGD',710,488,14,GOLD,2)
    ui.wrap(objective.instruction,710,525,435,20,CREAM)
    if step >= story.DONE:
        ui.text('Lio wijst je de weg naar je reisdoel.',710,580,16,MINT)
        ui.button('Laat Lio meevliegen' if c.get('lio_resting') else 'Laat Lio uitrusten',
                  (710,612,292,40),'toggle_lio')
    elif step == 1:
        ui.text('Veer en Staart raken elk maar één buur.',710,615,17,MINT)
    elif story.FIRST_RUN <= step < story.FIRST_FALL:
        ui.text(g.settings['controls']['sprint'].upper()+' ingedrukt houden om te sprinten',710,615,17,MINT)
    ui.line(92,670,1094)
    ui.button('Terug naar dagboek',(92,693,241,44),'panel:journal')
    ui.button('Volg op het kompas',(893,693,292,44),'track:starfall',accent=True)


def hud(ui,g,p,snapshot):
    c = p['character']
    step = story.stage(c)
    if step == 1 and story.close(p,story.DESK,22):
        ui.panel((463,102,354,68),222)
        for i,name in enumerate(story.NAMES):
            x = 525+i*115
            on = c.get('star_dials',2) & (1<<i)
            if on:
                gleam(ui.surface,x,121,12,GOLD)
            else:
                pygame.draw.circle(ui.surface,MINT,(x,121),7,1)
            ui.text(name,x,138,16,GOLD if on else MINT,center=True)
    if 'star_until' in p:
        remaining = max(0.,p['star_until']-snapshot['time'])
        flying = step < story.FIRST_FALL
        duration = story.FLAME_TIME if flying else story.FALL_TIME
        number = step-(story.FIRST_RUN if flying else story.FIRST_FALL)+1
        target = story.objective(c,True)[1]
        inside = not flying and story.close(p,target,3.2)
        label = 'Poort' if flying else 'Ster'
        status = 'Blijf hier' if inside else ('Sprint' if flying else 'Ga in de cirkel')
        color = MINT if inside else GOLD
        ui.panel((455,100,370,61),239)
        ui.text(f'{label} {number} / 5     ·     {status}     ·     {remaining:.1f} s',640,111,18,color,center=True)
        ui.bar(475,144,330,6,remaining/duration,color)
        if not inside:
            x,z = target
            pos = g.camera.project(x,height(x,z)+3.,z,1280,800)
            if pos and 36<pos[0]<1244 and 169<pos[1]<610:
                ui.caption(f'{round(math.dist((p["x"],p["z"]),target))} m',*pos,16,GOLD)
    if step == story.CHOICE:
        for i,(x,z) in enumerate(story.ALTARS):
            point = g.camera.project(x,height(x,z)+5.7,z,1280,800)
            if point and 0 < point[0] < 1280:
                px, py = point
                if px < 390 and py < 302:
                    py = 302
                ui.caption(('Reijer','De hemel')[i],max(70,min(px,1210)),max(99,py),19,(GOLD,MINT)[i],True)
