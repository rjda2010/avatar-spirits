"""Title art, spoken scenes and the handwritten ferry journal."""
import math
import pygame
from config import ROOT, VERSION, ELEMENTS, ELEMENT_HAIR, HAIRCUTS, ROBE_STYLES
from world import crossing as story, story as route
from ui import campaign
from world.terrain import collectible_available
from world.objectives import LANDMARK_BY_ID, SHRINES, destination
from world import tidesong, lanterns, beacon, starfall
from ui.moonwake import emblem, primary, spaced
from ui.insignia import stamp, ELEMENT_NAMES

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


def menu(ui, g):
    s = ui.surface
    if not hasattr(ui, 'haven_title'):
        from engine.loading import title_art
        art = title_art()
        ui.haven_title = pygame.transform.smoothscale(art, (ui.w, ui.h))
        ui.haven_title.blit(shade(ui, (600, ui.h), False, 115, 0), (0, 0))
        ui.haven_title.blit(shade(ui, (ui.w, 330), True, 0, 248), (0, 470))
    s.blit(ui.haven_title, (0, 0))
    if g.settings['camera_motion']:
        for i in range(45):
            t = g.elapsed
            x = 420 + (i*149 + 19*math.sin(t*.62+i) + t*8) % 850
            y = 735 - (i*107 + t*(7+i%13)) % 440
            glint = math.sin(i*17+t*1.6)
            if glint > .15:
                pygame.draw.circle(s, (255, 215, 136), (int(x), int(y)), 2 if glint>.91 else 1)
    emblem(s, 100, 98, 21, GOLD)
    spaced(ui, 'AVATAR', 142, 83, 24, GOLD, 7)
    ui.text('Spirits of the', 72, 143, 53, CREAM, True)
    ui.text('Four Nations', 69, 202, 62, CREAM, True)
    pygame.draw.line(s, GOLD, (78, 301), (383, 301))
    if g.profile:
        c = g.profile
        ui.element_icon(c['element'], 104, 351, 19, GOLD)
        ui.fitted(c['name'], 139, 321, 256, 26, CREAM, True)
        ui.text(f"{ELEMENT_NAMES[c['element']].upper()}    /    LEVEL {c['level']}", 139, 361, 15, GOLD)
        from player.progression import needed
        ui.bar(139,389,216,4,1 if c['level']==50 else c['xp']/needed(c['level']),GOLD)
    else:
        ui.text('Lantern Haven', 78, 326, 26, CREAM, True)
    primary(ui, (72, 428, 322, 55), 'Reis hervatten' if g.profile else 'Reis beginnen', 'play')
    for i, (name, action) in enumerate((('Multiplayer','multiplayer'), ('Personages','character'),
                                         ('Instellingen','settings'), ('Afsluiten','exit'))):
        rect = pygame.Rect(72, 490+i*54, 322, 45)
        hover = rect.collidepoint(ui.mouse)
        if hover:
            pygame.draw.rect(s, SLATE, rect, border_radius=4)
            pygame.draw.line(s, GOLD, rect.topleft, rect.bottomleft, 2)
        ui.text(name, 93, rect.y+8, 22, GOLD if hover else CREAM)
        ui.buttons.append((rect, action, True))
    ui.text('v'+VERSION, 78, 745, 15, MIST)
    campaign.preview(ui, getattr(g, 'menu_chapter', None))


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
    if d.get('star'):
        chapter = starfall.TITLE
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
        if not current and who=='sena' and actual=='sena' and route.unlocked(g.snapshot,p['character'],'crossing'):
            ui.button('Vraag naar het veerboek',(x,724,310,48),'ferry_visit')
        if not current and who=='sena' and route.unlocked(g.snapshot,p['character'],'moonwake') and tidesong.stage(p['character']) in ('meet','report'):
            ui.button('Vraag naar Moonwake',(x+330,724,270,48),'moon_start')
        if not current and who=='taro' and actual=='done' and not d.get('recalled') and route.unlocked(g.snapshot,p['character'],'crossing'):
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


def witnesses(snapshot, character):
    for npc in story.cast(character):
        if npc['id']=='taro' and not route.unlocked(snapshot, character, 'taro'):
            continue
        if npc['id']=='orin':
            chapter = 'crossing' if story.stage(character)=='orin' else 'sky'
            if not route.unlocked(snapshot, character, chapter):
                continue
        yield npc


def hud_prompt(ui,g,p):
    if p.get('gliding') or p.get('sky_run'):
        return
    c, snapshot = p['character'], g.snapshot
    current = story.stage(c)
    stage = route.current(snapshot,c)
    def ready(chapter):
        return route.INDEX[chapter] <= route.INDEX[stage]
    node = tidesong.contact(p,snapshot['quest'],True) if ready('moonwake') else None
    if node=='rift' and not ready('rift'):
        node = None
    if story.nearby(p,route.FINALE,4.) and ready('echo'):
        text = 'Betreed de Echokring'
    elif p.get('ferry_trip'):text='De nachtveer steekt over'
    elif current=='done' and ready('crossing') and (story.nearby(p,story.LANDING,3.8) or
                              story.ending(p['character'])=='watch' and story.nearby(p,story.FAR_BANK,3.8)):
        ending=story.ending(p['character'])
        text='Stap op de nachtveer' if ending=='watch' else 'Laat de naamlichtjes los'
    elif current!='done' and story.nearby(p,story.point(current)) and ready('crossing'):
        text={'wreck':'Onderzoek de roeibank','signal':'Bespeel de veerbel','choice':'Praat met Reijer','home':'Praat met Naoufal'}.get(current,'Praat met '+story.NAMES.get(current,'Reijer'))
    elif node:
        text={'invite':'Vraag Reijer naar Moonwake','report':'Vertel Reijer over de moeder','lead':'Onderzoek de maanschelp',
              'sail':'Raak de maanschelp aan','answer':'Roep de maanwalvis','revisit':'Luister naar de rivier','rift':'Luister bij de witte steen'}[node]
    elif ready('starfall') and (prompt := starfall.prompt(p)):text=prompt
    elif ready('beacon') and (prompt := beacon.prompt(p)):text=prompt
    elif ready('lanterns') and (prompt := lanterns.prompt(p)):text=prompt
    else:
        npc = next((n for n in witnesses(snapshot,c) if story.nearby(p,(n['x'],n['z']),4.5)), None)
        item = next((i for i in g.snapshot['items'] if collectible_available(i,g.snapshot['opened'],p['character'])
                     and story.nearby(p, (i['x'],i['z']),3.5)), None)
        if npc:
            text = 'Praat met ' + story.NAMES[npc['id']]
        elif item:
            text = {'chest':'Open de schatkist','herb':'Pluk maanblad','lore':'Lees de inscriptie'}[item['kind']]
        elif ready('cave') and story.nearby(p,destination(LANDMARK_BY_ID['cave']),11.):
            text = 'Lees de namen in de steen'
        elif stage in SHRINES and story.nearby(p,destination(LANDMARK_BY_ID[stage]),11.) and not any(
                enemy['id']==stage and enemy['hp']>0 for enemy in snapshot['enemies']):
            text = 'Herstel de echo van Nahl'
        else:
            return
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
    ui.fitted('Kies je element' if creating else c['name'],73,102,632,48,CREAM,True)
    if creating:
        ui.text('Naam',78,207,16,GOLD);ui.panel((76,236,417,50))
        ui.text(g.name_input+('|' if int(g.elapsed*2)%2 else ''),92,247,22,CREAM)
    ui.text(ELEMENT_NAMES[el].upper() if creating else ELEMENT_NAMES[el].upper()+'   ·   LEVEL '+str(c['level']),78,320 if creating else 205,20,data['color'])
    ui.wrap(data['description'],78,359 if creating else 248,392,20,CREAM,1.33)
    if creating:
        ui.button('Kapsel   ·   '+HAIRCUTS[hair]+'   ›',(77,440,345,48),'haircut')
        ui.text('Het element dat je kiest hoort bij dit personage.',78,541,17,MIST)
        for i,(key,item) in enumerate(ELEMENTS.items()):
            x=80+i*285
            ui.button(ELEMENT_NAMES[key].upper(),(x,617,260,52),'element:'+key,accent=key==el)
            stamp(s,key,(x+33,643),28,item['color'])
            pygame.draw.line(s,item['color'],(x+18,668),(x+242,668),2 if key==el else 1)
        ui.button('Terug',(80,710,220,46),'back')
        primary(ui,(900,710,300,46),'Betreed de wereld','create')
    else:
        ui.text(str(c['inventory']['relic'])+' relieken   ·   '+str(sum(c['skills'].values()))+' / 9 vaardigheden',78,335,19,MIST)
        if story.stage(c)=='done':
            item='Naoufals veerpenning' if story.ending(c)=='watch' else 'Mira’s blauwe knikker'
            ui.text(item,78,366,17,GOLD,True)
        ui.button('Kapsel   ·   '+HAIRCUTS[hair]+'   ›',(78,405,345,46),'haircut')
        dye = ROBE_STYLES[c.get('trim',0)]
        ui.button('Gewaad   ·   '+dye+'   ›',(78,465,345,46),'trim',not c.get('archive_mantle'))
        for i in range(len(ROBE_STYLES)):
            shade_color = (data['color'], (69,78,97), (77,154,120), (237,130,86), (131,133,223), CREAM)[i]
            pygame.draw.circle(s,shade_color,(449+i*22,488),7)
            if c.get('trim',0)==i:
                pygame.draw.circle(s,CREAM,(449+i*22,488),10,1)
        ui.button('Wissel van personage   ·   C',(78,525,345,46),'panel:roster',not g.roster_unavailable)
        from world.archive import can_wear_mantle
        if can_wear_mantle(c):ui.button('Archiefmantel aan / uit',(78,585,345,46),'archive_mantle')
        ui.button('Sluiten   ·   Esc',(1030,707,164,39),'close')
