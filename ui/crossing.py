"""Title art, spoken scenes and the handwritten ferry journal."""
import math
import pygame
from config import ROOT, ELEMENTS, ELEMENT_HAIR, HAIRCUTS
from world import crossing as story
from world import tidesong, lanterns, beacon
from ui.moonwake import emblem, primary, spaced

INK=(12,26,30)
CREAM=(246,235,209)
GOLD=(230,189,120)
MIST=(178,197,193)
SLATE=(23,46,47)
BLUE=(146,213,209)
ART=ROOT/'assets'/'textures'/'crossing_portraits.jpg'


def portrait(ui,who,size,top=.18):
    if not hasattr(ui,'witness_atlas'):
        ui.witness_atlas=pygame.image.load(str(ART)).convert()
        ui.portrait_cache={}
    key=(who,size,top)
    if key not in ui.portrait_cache:
        idx=('sena','taro','orin').index(who)
        art=ui.witness_atlas
        iw,ih=art.get_size();cw=iw//3
        scale=max(size[0]/cw,size[1]/ih)
        sw,sh=min(cw,round(size[0]/scale)),min(ih,round(size[1]/scale))
        rect=pygame.Rect(idx*cw+(cw-sw)//2,round((ih-sh)*top),sw,sh)
        ui.portrait_cache[key]=pygame.transform.smoothscale(art.subsurface(rect),size)
    return ui.portrait_cache[key]


def shade(ui,size,vertical,lo,hi):
    if not hasattr(ui,'story_shades'):ui.story_shades={}
    key=(size,vertical,lo,hi)
    if key not in ui.story_shades:
        s=pygame.Surface(size,pygame.SRCALPHA)
        for i in range(size[int(vertical)]):
            t=i/max(1,size[int(vertical)]-1)
            color=(*INK,round(lo+(hi-lo)*t))
            if vertical:pygame.draw.line(s,color,(0,i),(size[0],i))
            else:pygame.draw.line(s,color,(i,0),(i,size[1]))
        ui.story_shades[key]=s
    return ui.story_shades[key]


def menu(ui,g):
    from config import VERSION
    from engine.renderer import QUALITY_PRESETS, quality_key
    s=ui.surface
    s.fill((*INK,255))
    left=436
    width=(ui.w-left)//3
    for i,who in enumerate(('sena','taro','orin')):
        x=left+i*width
        art_w=ui.w-x if i==2 else width
        s.blit(portrait(ui,who,(art_w,ui.h)),(x,0))
        if i:pygame.draw.line(s,(24,34,33),(x,0),(x,800),2)
    s.blit(shade(ui,(ui.w-left,330),True,0,248),(left,470))
    s.blit(shade(ui,(76,800),False,255,0),(left-1,0))
    emblem(s,83,66,17,GOLD)
    spaced(ui,'AVATAR',113,44,30,CREAM,5)
    ui.text('Spirits of the Four Nations',113,82,16,MIST,True)
    spaced(ui,'AVONTUUR IN DE VIER NATIES',73,138,11,GOLD,3)
    ui.text('Lantern Haven',71,160,48,CREAM,True)
    ui.wrap('Verken de vallei, bevrijd de hoeders of speel samen in één gedeelde wereld.',73,225,332,16,MIST,1.34)
    # Active character card sits right above Play so the player immediately sees who they continue as.
    ui.panel((72,296,308,96),220)
    if g.profile:
        el=g.profile['element'];col=ELEMENTS[el]['color']
        ui.element_icon(el,106,344,17,col)
        ui.text(g.profile['name'],138,314,22,CREAM,True)
        ui.text(f'{el.upper()}  ·  LEVEL {g.profile["level"]}',138,346,13,col)
        slots=f'{len(g.roster)}/4 personages' if g.roster else '1/4 personages'
        ui.text(slots,138,367,12,MIST)
    else:
        ui.text('Geen personage gekozen',92,314,19,CREAM,True)
        ui.wrap('Kies straks je naam en element om aan je reis te beginnen.',92,344,272,14,MIST,1.3)
    # Primary Play/Continue button (covers y=456) and prominent Multiplayer button directly below.
    primary(ui,(72,428,308,52),'Verder spelen' if g.profile else 'Begin avontuur','play')
    ui.button('Multiplayer  ·  Samen spelen',(72,490,308,46),'multiplayer',True,True)
    secondary=(('Personages','character',546),('Instellingen','settings',598),('Afsluiten','exit',650))
    for name,action,y in secondary:
        ui.button(name,(72,y,308,42),action)
    pygame.draw.line(s,(96,98,78),(73,722),(378,722))
    preset=QUALITY_PRESETS[quality_key(g.settings.get('quality','high'))]['label']
    mode='Volledig' if g.settings.get('fullscreen') else f'{g.w}×{g.h}'
    ui.text(f'v{VERSION}  ·  {preset}  ·  {mode}',74,738,13,MIST)
    for i,(who,tag) in enumerate((('sena','HOEDER'),('taro','TIMMERMAN'),('orin','ARCHIVARIS'))):
        x=left+i*width+27
        spaced(ui,tag,x,585,11,GOLD,2)
        ui.text(story.NAMES[who],x-1,606,34,CREAM,True)
    spaced(ui,'SPEELBARE HOOFDSTUKKEN',458,690,11,GOLD,2)
    chapters=(
        ('De laatste overtocht','ferry_start',458,218,True),
        (beacon.TITLE,'beacon_start',688,168,False),
        (lanterns.TITLE,'lantern_start',868,168,False),
        ('Moonwake','moon_start',1048,192,False),
    )
    for title,action,x,w,accent in chapters:
        r=pygame.Rect(x,718,w,44);hover=r.collidepoint(ui.mouse)
        bg=(56,81,78,245) if hover else ((58,60,44,235) if accent else (19,38,44,230))
        pygame.draw.rect(s,bg,r,border_radius=7)
        pygame.draw.rect(s,(*GOLD,190) if hover or accent else (112,144,144,115),r,1,border_radius=7)
        ui.text(title,r.centerx,r.centery-10,16,GOLD if accent else CREAM,center=True)
        ui.buttons.append((r,action,True))


def scene(ui,g,p):
    d=g.dialogue
    if 'river' in d:
        age=g.elapsed-d['river'];s=ui.surface
        s.blit(shade(ui,(1280,125),True,207,0),(0,0))
        s.blit(shade(ui,(1280,178),True,0,234),(0,622))
        spaced(ui,'HET GETIJDENLIED',59,36,13,GOLD,2)
        ui.text('De oever van Haven',58,60,26,CREAM,True)
        if age>2.3:
            line='Uit de rivier klinkt een lage toon.' if age<4.7 else 'Het jong wacht één tel. Dan zingt het terug.'
            ui.text(line,640,684,25,CREAM,True,center=True)
        ui.button('Verder   ·   '+g.settings['controls']['interact'].upper(),(1061,736,165,38),'dialogue_close')
        return
    if 'memory' in d:
        s=ui.surface
        s.blit(shade(ui,(1280,125),True,207,0),(0,0))
        s.blit(shade(ui,(1280,174),True,0,232),(0,626))
        spaced(ui,'DE LAATSTE OVERTOCHT',59,37,13,GOLD,2)
        if g.elapsed-d['memory']>2.1:
            ui.text('Naoufal',640,657,17,GOLD,True,center=True)
            ui.text('Ik hoor je, Mira.',640,689,27,CREAM,True,center=True)
        ui.button('Verder   ·   '+g.settings['controls']['interact'].upper(),(1061,736,165,38),'dialogue_close')
        return
    current=d.get('scene')
    actual=story.stage(p['character'])
    signal=current=='signal'
    if current=='wreck':who='relic'
    elif signal:who='bell'
    elif current:who,line=d['pages'][d['index']]
    else:who,line=d.get('speaker'),d['text']
    s=ui.surface
    s.blit(shade(ui,(1280,115),True,200,0),(0,0))
    voice=who in ('sena','taro','orin')
    box_y=516
    s.blit(shade(ui,(1280,92),True,0,249),(0,box_y-92))
    pygame.draw.rect(s,(*INK,250),(0,box_y,1280,800-box_y))
    pygame.draw.line(s,(*GOLD,143),(46,box_y),(1234,box_y))
    tide=d.get('tide')
    chapter=tidesong.TITLE if tide else (story.TITLE if current else 'Spirits of the Four Nations')
    spaced(ui,chapter.upper(),58,28,13,GOLD,2)
    if current:ui.text(story.CHAPTERS[story.STAGES.index(actual)],58,54,26,CREAM,True)
    ui.text('Esc   Terug',1133,32,14,MIST)
    x=73
    if voice:
        s.blit(portrait(ui,who,(147,211),.12),(65,544))
        pygame.draw.rect(s,(*GOLD,120),(65,544,147,211),1)
        x=249
    title=story.NAMES.get(who,d.get('name','De veerbel'))
    role=story.ROLES.get(who,'')
    if role:spaced(ui,role.upper(),x,537,11,GOLD,2)
    ui.text(title,x-2,555,35,CREAM,True)
    if current=='wreck':
        clues=p['character']['crossing'].get('clues',[])
        clue=d.get('clue') or (clues[-1] if clues else 'closed')
        ui.wrap(story.OBSERVATIONS[clue],x,611,1090,22,CREAM,1.30)
        if not clues:
            primary(ui,(x,727,292,48),'1    Kantel de bank','ferry_answer:lift')
        else:
            for i,(key,label) in enumerate((('count','Tel de kerven'),('glass','Pak de knikker'))):
                seen=key in clues
                ui.button(('Gezien   ·   ' if seen else str(i+1)+'    ')+label,(x+i*255,727,243,47),'ferry_answer:'+key,not seen)
            if len(clues)==3:primary(ui,(920,727,289,47),'Naar Ruben   ·   '+g.settings['controls']['interact'].upper(),'dialogue_close')
        return
    if signal:
        index=p.get('ferry_beats',0)
        stext=('Twee keer laag, dan één keer hoog. Wacht op antwoord van de overkant.' if d.get('hint') else
               ('De rivier blijft stil. Begin opnieuw met de eerste slag.' if d.get('miss') and index==0 else
                'Twee bellen boven het water. Welk sein gebruikten Mira en Naoufal voor ‘iedereen aan boord’?'))
        ui.wrap(stext,x,610,880,20,CREAM,1.32)
        for i in range(3):
            cx=x+12+i*40
            pygame.draw.circle(s,BLUE if i<index else MIST,(cx,696),8,0 if i<index else 1)
        ui.button('1    Lage bel',(x,733,192,43),'ferry_answer:low')
        ui.button('2    Hoge bel',(x+203,733,192,43),'ferry_answer:high')
        ui.button('Herinnering van Ruben',(943,733,265,43),'ferry_hint')
        return
    ui.wrap(line,x,611,1168-x,22,CREAM,1.32)
    if tide:
        last=d['index']==len(d['lines'])-1
        for i in range(len(d['lines'])):
            pygame.draw.line(s,GOLD if i<=d['index'] else (68,83,81),(x+i*22,746),(x+i*22+14,746),2)
        if tide=='revisit':ui.button('Herbeleef de vlucht',(x+90,725,255,48),'tide_sail')
        label={'invite':'Naar de oever','sail':'Vlieg naar Moonwake','answer':'Roep de moeder','report':'Onthoud het lied','rift':'Zing voor Nahl','revisit':'Luister aan de oever'}.get(tide,'Verder') if last else 'Verder'
        primary(ui,(896,725,314,48),label+'   ·   '+g.settings['controls']['interact'].upper(),'dialogue_close')
        return
    last=not current or d['index']==len(d['pages'])-1
    if current=='choice' and last:
        ui.button('1    Maak de naamlichtjes',(x,727,334,48),'ferry_answer:names',accent=True)
        ui.button('2    Heropen de nachtveer',(x+349,727,334,48),'ferry_answer:watch')
    else:
        if current:
            for i in range(len(d['pages'])):
                pygame.draw.line(s,GOLD if i<=d['index'] else (68,83,81),(x+i*22,746),(x+i*22+14,746),2)
        if not current and who=='sena' and actual=='sena':
            ui.button('Vraag naar het veerboek',(x,724,310,48),'ferry_visit')
        if not current and who=='sena' and tidesong.stage(p['character']) in ('meet','report'):
            ui.button('Vraag naar Moonwake',(x+330,724,270,48),'moon_start')
        if not current and who=='taro' and actual=='done' and not d.get('recalled'):
            ui.button('Vraag naar de kade',(x,724,310,48),'ferry_recall')
        key=g.settings['controls']['interact'].upper()
        label=({'wreck':'Neem de knikker mee','orin':'Naar de veerbel','home_names':'Sluit het veerboek','home_watch':'Sluit het veerboek'}.get(current,'Verder') if last else 'Verder')
        primary(ui,(916,725,295,48),label+'   ·   '+key,'dialogue_close')


def journal(ui,g,c):
    s=ui.surface;current=story.stage(c);idx=story.STAGES.index(current)
    s.fill((*INK,247))
    for i,who in enumerate(('sena','taro','orin')):
        x=782+i*156
        s.blit(portrait(ui,who,(144,317)),(x,159))
        ui.text(story.NAMES[who],x,484,24,CREAM,True)
    spaced(ui,'LANTERN HAVEN  /  VEERBOEK',76,53,12,GOLD,2)
    ui.text(story.TITLE,72,77,46,CREAM,True)
    pygame.draw.line(s,(*GOLD,150),(76,143),(1225,143))
    spaced(ui,'OPGETEKEND',78,169,12,GOLD,2)
    entries=list(story.ENTRIES[:min(idx,5)])
    if current=='wreck':
        clues=c['crossing'].get('clues',[])
        if 'count' in clues:entries.append('Zeven kerven. De laatste is scheef.')
        if 'glass' in clues:entries.append('Een glazen knikker aan Rubens groene koord.')
    if idx>=6:
        entries.append('Mijn keuze was de naamlichtjes. Op de kade krijgt elke reiziger een eigen licht.' if story.ending(c)=='names'
                       else 'Mijn keuze was de nachtveer. De veerboot vaart weer tussen beide oevers.')
    if not entries:ui.wrap('Tussen twee bladzijden steekt een droog rietblad uit. Iemand heeft hier jarenlang dezelfde regel overgeslagen.',78,212,625,21,CREAM)
    y=208
    for i,line in enumerate(entries):
        pygame.draw.circle(s,GOLD,(84,int(y+9)),3)
        y=ui.wrap(line,104,y,624,18,CREAM,1.28)+11
    spaced(ui,'VOLGENDE BESTEMMING' if current!='done' else 'NA DE OVERTOCHT',783,556,12,GOLD,2)
    ui.wrap(story.instructions(c),783,590,415,20,CREAM,1.32)
    primary(ui,(780,678,303,46),'Volg op het kompas','track:crossing')
    ui.button('Terug naar dagboek',(80,708,255,43),'panel:journal')


def hud_prompt(ui,g,p):
    current=story.stage(p['character'])
    node=tidesong.contact(p,g.snapshot['quest'])
    lamp=lanterns.prompt(p)
    if node:
        text={'invite':'Vraag Reijer naar Moonwake','report':'Vertel Reijer over de moeder','lead':'Onderzoek de maanschelp',
              'sail':'Raak de maanschelp aan','answer':'Roep de maanwalvis','revisit':'Luister naar de rivier','rift':'Luister bij de witte steen'}[node]
    elif p.get('ferry_trip'):text='De nachtveer steekt over'
    elif beacon.prompt(p):text=beacon.prompt(p)
    elif lamp:text=lamp
    elif current=='done':
        ending=story.ending(p['character'])
        if not (story.nearby(p,story.LANDING,3.8) or ending=='watch' and story.nearby(p,story.FAR_BANK,3.8)):return
        text='Stap op de nachtveer' if ending=='watch' else 'Laat de naamlichtjes los'
    elif g.tracked_objective=='crossing' and story.nearby(p,story.point(current)):
        text={'wreck':'Onderzoek de roeibank','signal':'Bespeel de veerbel','choice':'Praat met Reijer','home':'Praat met Naoufal'}.get(current,'Praat met '+story.NAMES.get(current,'Reijer'))
    else:return
    if not p.get('ferry_trip'):text=g.settings['controls']['interact'].upper()+'     '+text
    r=pygame.Rect(0,0,ui.font(19).size(text)[0]+57,47);r.midbottom=(640,594)
    pygame.draw.rect(ui.surface,(*INK,233),r,border_radius=4)
    pygame.draw.line(ui.surface,GOLD,(r.x,r.y+6),(r.x,r.bottom-6),2)
    ui.text(text,640,r.y+10,19,CREAM,center=True)
    return True


def character(ui,g,c,creating=False):
    s=ui.surface
    s.blit(shade(ui,(785,800),False,252,0),(0,0))
    s.blit(shade(ui,(1280,170),True,0,241),(0,630))
    el=g.selected_element if creating else c['element']
    data=ELEMENTS[el]
    hair=(g.creation_hair or ELEMENT_HAIR[el]) if creating else c.get('haircut',ELEMENT_HAIR[el])
    spaced(ui,'DE VIER NATIES' if creating else 'JE PERSONAGE',77,69,13,GOLD,3)
    ui.text('Kies je element' if creating else c['name'],73,102,48,CREAM,True)
    if creating:
        ui.text('Naam',78,207,16,GOLD);ui.panel((76,236,417,50))
        ui.text(g.name_input+('|' if int(g.elapsed*2)%2 else ''),92,247,22,CREAM)
    ui.text(el.upper() if creating else el.upper()+'   ·   LEVEL '+str(c['level']),78,320 if creating else 205,20,data['color'])
    ui.wrap(data['description'],78,359 if creating else 248,392,20,CREAM,1.33)
    if creating:
        ui.button('Kapsel   ·   '+HAIRCUTS[hair]+'   ›',(77,440,345,48),'haircut')
        ui.text('Het element dat je kiest hoort bij dit personage.',78,541,17,MIST)
        for i,(key,item) in enumerate(ELEMENTS.items()):
            x=80+i*285
            ui.button(key.upper(),(x,617,260,52),'element:'+key,accent=key==el)
            pygame.draw.line(s,item['color'],(x+18,668),(x+242,668),2 if key==el else 1)
        ui.button('Terug',(80,710,220,46),'back')
        primary(ui,(900,710,300,46),'Betreed de wereld','create')
    else:
        ui.text(str(c['inventory']['relic'])+' relics   ·   '+str(sum(c['skills'].values()))+' / 9 vaardigheden',78,335,19,MIST)
        if story.stage(c)=='done':
            item='Naoufals veerpenning' if story.ending(c)=='watch' else 'Mira’s blauwe knikker'
            ui.text(item,78,366,17,GOLD,True)
        ui.button('Kapsel   ·   '+HAIRCUTS[hair]+'   ›',(78,405,345,46),'haircut')
        ui.button('Verander de kleur van je gewaad',(78,465,345,46),'trim',not g.client)
        ui.button('Wissel van personage   ·   C',(78,525,345,46),'panel:roster',not g.roster_unavailable)
        from world.archive import can_wear_mantle
        if can_wear_mantle(c):ui.button('Archiefmantel aan / uit',(78,585,345,46),'archive_mantle')
        ui.button('Sluiten   ·   Esc',(1030,707,164,39),'close')
