"""Title screen, flight instruments and chapter result drawn over the live scene."""
import math
import numpy as np
import pygame

from world.moonwake import BREACH_TIME, PEARLS, SPIRES
from world import tidesong
from ui import key_labels


PAPER=(245,239,219)
GOLD=(247,203,130)
MINT=(152,232,215)
PALE=(196,212,213)
INK=(12,31,40)


def washes(ui):
    if hasattr(ui,'moon_washes'):return ui.moon_washes
    w,h=ui.w,ui.h
    side=pygame.Surface((w,h),pygame.SRCALPHA)
    for x in range(w):
        opacity=round(239*(1.-min(1.,x/(w*.68)))**.84)
        pygame.draw.line(side,(7,21,33,opacity),(x,0),(x,h))
    hud=pygame.Surface((w,h),pygame.SRCALPHA)
    for y in range(h):
        factor=max(0.,1.-y/166.,1.-(h-y)/120.)
        if factor>0:pygame.draw.line(hud,(6,20,32,round(149*factor**1.44)),(0,y),(w,y))
    ui.moon_washes=(side,hud)
    return side,hud


def spaced(ui,word,x,y,size,color,gap=2):
    for letter in word:
        label=ui.font(size).render(letter,True,color)
        ui.surface.blit(label,(x,y))
        x+=label.get_width()+gap
    return x


def emblem(surface,x,y,r,color):
    pygame.draw.circle(surface,color,(x,y),r,1)
    for i in range(4):
        a=math.pi*.5*i
        pts=[(x+math.cos(a+d)*s*r,y+math.sin(a+d)*s*r)
             for d,s in ((0,.78),(.38,.31),(.91,.38),(.56,.63))]
        pygame.draw.aalines(surface,color,True,pts)


def primary(ui,rect,label,action):
    r=pygame.Rect(rect)
    hover=r.collidepoint(ui.mouse)
    pygame.draw.rect(ui.surface,(250,216,158) if hover else (233,198,137),r,border_radius=3)
    txt=ui.font(19).render(label,True,INK)
    ui.surface.blit(txt,(r.x+21,r.centery-txt.get_height()//2))
    x,y=r.right-25,r.centery
    pygame.draw.lines(ui.surface,INK,False,[(x-5,y-5),(x,y),(x-5,y+5)],2)
    ui.buttons.append((r,action,True))


def cue(ui,text,y,size=18,color=PAPER):
    im=ui.font(size).render(text,True,color)
    r=im.get_rect(midtop=(ui.w//2,int(y)))
    box=r.inflate(34,14)
    pygame.draw.rect(ui.surface,(7,22,31,217),box,border_radius=3)
    ui.surface.blit(im,r)


def controls(ui,g,flight):
    keys=g.settings['controls']
    def short(key):
        return keys[key].upper().replace('LEFT ','').replace('RIGHT SHIFT','SHIFT')
    x=44
    for key,label in ((short('left')+' / '+short('right'),'Sturen'),
                      (short('forward')+' / '+short('backward'),'Stijgen / dalen'),
                      (short('jump'),'Versnellen'),(short('interact')+' / LMB','Roepen'),
                      (key_labels(keys,'look_left','look_right','look_up','look_down'),'Rondkijken')):
        image=ui.font(12).render(key,True,PAPER)
        r=pygame.Rect(x,ui.h-55,image.get_width()+15,24)
        pygame.draw.rect(ui.surface,(14,36,46,202),r,border_radius=3)
        pygame.draw.rect(ui.surface,(179,200,199,125),r,1,border_radius=3)
        ui.surface.blit(image,image.get_rect(center=r.center))
        end=ui.text(label,r.right+7,r.y+2,14,PALE)
        x=end.right+22
    right=ui.w-45
    ui.text('SURGE',right-161,ui.h-66,12,PAPER)
    ui.bar(right-161,ui.h-39,161,4,flight.charge,MINT)


def aim(ui,g,f):
    spire=f.target
    clip=g.moon_scene.camera.vp@np.array([spire.x,spire.y,-spire.distance,1.])
    if clip[3]<=.1:return
    uv=clip[:2]/clip[3]
    x=int(max(60,min(ui.w-60,(uv[0]+1)*ui.w*.5)))
    y=int(max(140,min(ui.h-180,(1-uv[1])*ui.h*.5)))
    center=(x,y)
    distance=round(math.dist((f.x,f.y,-f.distance),(spire.x,spire.y,-spire.distance)))
    if not f.in_range:
        r=10
        pygame.draw.aalines(ui.surface,GOLD,True,[(x,y-r),(x+r,y),(x,y+r),(x-r,y)])
        ui.text(str(distance)+' m',x,y+14,14,PAPER,center=True)
        return
    gold=f.aligned and (f.listening or f.freed==0)
    color=GOLD if gold else MINT if f.aligned else PALE
    r=23
    for i in range(4):
        angle=math.pi*.5*i+.12
        pygame.draw.arc(ui.surface,color,pygame.Rect(x-r,y-r,2*r,2*r),angle,angle+.88,2)
    if f.aligned:
        travel=2*min(f.beat,1.-f.beat)
        pygame.draw.circle(ui.surface,(*color,198),center,int(r+travel*19),1)
        label=g.settings['controls']['interact'].upper()+'   ROEP' if gold else 'LUISTER'
    else:
        dx,dy=spire.x-f.x,spire.y-f.y
        if abs(dy)>abs(dx):label='STIJG' if dy>0 else 'DAAL'
        else:label='NAAR RECHTS' if dx>0 else 'NAAR LINKS'
    im=ui.font(14).render(label,True,color)
    box=im.get_rect(midtop=(x,y+40))
    pygame.draw.rect(ui.surface,(7,22,32,220),box.inflate(20,10),border_radius=2)
    ui.surface.blit(im,box)


def chapter(ui,g):
    f=g.moon
    side,hud=washes(ui)
    if g.moon_paused:
        ui.overlay();ui.surface.blit(side,(0,0))
        spaced(ui,'HET GETIJDENLIED',80,200,14,GOLD)
        ui.text('Vlucht gepauzeerd',75,229,57,PAPER,True)
        primary(ui,(80,363,320,51),'Verder vliegen','moon_resume')
        ui.button('Terug naar de oever',(80,432,320,48),'moon_exit')
        return
    if f.phase=='complete':
        ui.surface.blit(side,(0,0))
        spaced(ui,'DE DRIE TORENS ZWIJGEN',78,133,14,GOLD,3)
        ui.text('Haar stem is vrij',73,166,55,PAPER,True)
        ui.wrap('Het jong vliegt met je mee. Aan de oever van Haven wacht de maanschelp.',80,257,393,21,PALE)
        ui.line(80,366,340)
        for i,(name,value) in enumerate((('Parels verzameld',f'{len(f.pearls)} / {len(PEARLS)}'),
                                         ('Zuivere echo’s',f'{f.perfect} / 3'),('Vluchtpunten',str(f.score)),
                                         ('Persoonlijk record',str(g.profile.get('moonwake_best',f.score))))):
            y=385+i*38
            ui.text(name,80,y,17,PALE);ui.text(value,372,y,18,GOLD,center=True)
        primary(ui,(80,575,340,51),'Terug naar de maanschelp','moon_return')
        ui.button('Vlieg opnieuw',(80,645,340,43),'moon_replay')
        return
    if f.phase=='intro':
        bar=round(58*(1.-max(0.,min(1.,f.age-4.8))))
        pygame.draw.rect(ui.surface,(6,17,25),(0,0,ui.w,bar))
        pygame.draw.rect(ui.surface,(6,17,25),(0,ui.h-bar,ui.w,bar))
        if f.age<4.8:
            ui.surface.blit(side,(0,0))
            spaced(ui,'HET GETIJDENLIED  /  LANTERN HAVEN',77,432,14,GOLD)
            ui.text('Moonwake',71,460,78,PAPER,True)
            ui.wrap('Drie torens herhalen de stem van de moeder. Ergens onder je probeert haar jong te antwoorden.',79,571,425,20,PALE)
        ui.button('Overslaan  ↵',(1081,724,150,37),'moon_skip')
        return
    ui.surface.blit(hud,(0,0))
    if f.phase=='breach':
        reveal=math.sin(math.pi*min(1.,f.age/BREACH_TIME))
        bar=int(46*min(1.,f.age*1.8))
        for by in (0,ui.h-bar):pygame.draw.rect(ui.surface,(6,17,25),(0,by,ui.w,bar))
        if reveal>.32:
            cue(ui,'Nu hoort de moeder wie al die tijd terugriep.',ui.h-112,21)
        return
    spaced(ui,'MOONWAKE',43,32,12,GOLD,3)
    ui.text(tidesong.TOWERS[f.freed][0],40,53,31,PAPER,True)
    hint='Antwoord als de lantaarn goud wordt.' if f.freed==0 else 'Roep op de gouden tel om de toren los te maken.'
    ui.text(hint,43,99,15,PALE)
    for i in range(len(SPIRES)):
        x=ui.w//2-35+i*35;y=45
        if i:pygame.draw.line(ui.surface,(*PALE,160),(x-25,y),(x-10,y))
        points=((x,y-6),(x+6,y),(x,y+6),(x-6,y))
        pygame.draw.polygon(ui.surface,GOLD if i<=f.freed else PALE,points,0 if i<f.freed else 1)
    ui.text(f'{len(f.pearls)} / {len(PEARLS)}  parels',ui.w-163,37,17,PAPER)
    aim(ui,g,f)
    if f.feedback_until>f.time:cue(ui,f.feedback,ui.h-138,17)
    elif (f.age<7 or f.released_at and f.time-f.released_at[-1]<9):
        _,speaker,words=tidesong.TOWERS[f.freed]
        cue(ui,speaker+'   ·   '+words,ui.h-138,16)
    controls(ui,g,f)


def journal(ui,g,c,quest):
    ui.surface.fill((12,29,37,248))
    spaced(ui,'DAGBOEK  /  LANTERN HAVEN',78,65,13,GOLD)
    ui.text('Het getijdenlied',73,100,58,PAPER,True)
    ui.line(78,191,1120)
    stage=tidesong.stage(c)
    places=(('meet','Reijers tafel'),('sail','De drie torens'),('answer','De maanschelp'),('report','Terug bij Reijer'),('done','Het getijdenlied'))
    index=next(i for i,(key,_) in enumerate(places) if key==stage)
    for i,(_,label) in enumerate(places):
        y=248+i*64
        emblem(ui.surface,95,y+13,9,GOLD if i<=index else PALE)
        ui.text(label,129,y,24,PAPER if i<=index else PALE,True)
    spaced(ui,'VOLGENDE BESTEMMING',660,249,13,GOLD)
    ui.wrap(tidesong.instruction(c,quest),660,292,470,24,PAPER,1.33)
    if c.get('moonwake_best'):
        ui.text('Beste vlucht  ·  '+str(c['moonwake_best']),660,431,18,MINT)
    primary(ui,(659,548,344,49),'Volg op het kompas','track:moonwake')
    ui.button('Terug naar dagboek',(79,704,255,43),'panel:journal')
