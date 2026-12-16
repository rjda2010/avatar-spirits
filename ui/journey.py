"""Journey panels and real-time elemental feedback."""
import math
import pygame
from config import ELEMENTS, ROBE_STYLES
from player.progression import ELEMENT_BRANCHES, max_hp, needed
from world.combat import combo_stage
from world import story
from ui import campaign
from world.elements import DURATIONS
from world.rewards import ITEM_LIMIT
from ui.insignia import PAPER, GOLD, MINT, MUTED, ELEMENT_NAMES, stamp

DIFFICULTY = {'story':'Verhaal', 'normal':'Normaal', 'expert':'Expert'}
BRANCH = {'offense':'Aanval', 'defense':'Verdediging', 'mobility':'Beweging'}
FIELD = {'fire':'Vuurveld', 'water':'Getijdegolf', 'earth':'Aardemuur', 'air':'Draaikolk'}


def pause(ui, g, c, objective):
    ui.title('Samen op reis' if g.client else 'Avontuur voor één speler',
             'Reismenu', 'De wereld blijft in beweging.' if g.client else 'De game staat op pauze.')
    for x,label in ((90,'SPELEN'),(456,'MIJN REIS'),(822,'HET VERHAAL')):
        ui.text(label,x,239,14,GOLD)
    actions = (
        (('Verder spelen','close'),('Uitleg en besturing','tutorial'),
         ('Instellingen','panel:settings'),('Groep en kamercode','panel:room'),('Opslaan en naar hoofdmenu','leave')),
        (('Personage','panel:character'),('Wereldatlas','panel:map'),('Inventaris','panel:inventory'),
         ('Vaardigheden','panel:skills'),('Inscripties','panel:records')),
    )
    for column,items in enumerate(actions):
        for row,(label,action) in enumerate(items):
            ui.button(label,(90+column*366,274+row*57,336,46),action,
                      active=action!='panel:room' or bool(g.room_code),accent=action=='close')
    if story.unlocked(g.snapshot,c,'sky'):
        ui.button('Sky Trails',(456,559,336,46),'panel:sky')
    key = story.current(g.snapshot,c)
    ui.panel((822,274,336,331))
    stamp(ui.surface,campaign.ICONS[key.split(':')[0]],(990,329),54,GOLD)
    ui.text(campaign.chapter_label(key),990,373,14,GOLD,center=True)
    ui.fitted(story.TITLES[key],990,405,295,26,PAPER,True,True)
    ui.wrap(story.LEADS[key],846,457,291,17,MUTED,1.3)
    ui.button('Reisdagboek openen',(846,541,287,43),'panel:journal',accent=True)
    ui.line(90,645,1068)
    ui.text('JE VOLGT',90,669,14,GOLD)
    ui.fitted(objective.title,90,694,339,24,PAPER,True)
    ui.wrap(objective.instruction,450,676,540,17)


def skill_hints(element,controls):
    heavy,ability = controls['heavy'].upper(),controls['ability'].upper()
    return {
        'fire': f'Leg met {heavy} een vuurveld en raak een geest in de vlammen met de linkermuisknop voor 55% extra schade.',
        'water': f'Vertraag met de linkermuisknop. Raak daarna met {heavy} om gewone geesten te bevriezen en 35% extra schade uit te delen.',
        'earth': f'Roep met {ability} een muur op en versplinter hem binnen 12 meter met {heavy}. De scherven raken geesten rondom de muur.',
        'air': f'Maak met {heavy} een draaikolk. Gebruik daarin {ability} voor een hogere sprong en 12 extra energie.',
    }[element]


def skills(ui,g,c):
    element = c['element']
    art = ELEMENTS[element]
    points = c['points']
    can_learn = points > 0 and g.current()['hp'] > 0
    ui.title(f"{ELEMENT_NAMES[element]}   /   Level {c['level']}",'Vaardigheden',
             'Verdien punten door een level te stijgen of door drie relieken bij Ruben in te leveren.')
    xp = 'Hoogste level' if c['level']==50 else f"{c['xp']} / {needed(c['level'])} XP"
    ui.text(xp,1098,167,16,MUTED,center=True)
    ui.bar(999,196,198,4,1 if c['level']==50 else c['xp']/needed(c['level']),art['color'])
    stamp(ui.surface,element,(1009,113),37,art['color'])
    ui.text(f"{points} " + ('punt' if points == 1 else 'punten'),1043,96,24,GOLD,True)
    linked = DURATIONS[element][1]
    for i,(branch,names) in enumerate(ELEMENT_BRANCHES[element].items()):
        x=88+i*371
        rank=c['skills'][branch]
        color=(GOLD,MINT,(162,196,255))[i]
        stamp(ui.surface,branch,(x+17,241),30,color)
        ui.text(BRANCH[branch],x+43,225,22,color,True)
        ui.text(f'{rank} / 3',x+275,228,17,color)
        for j,name in enumerate(names):
            y=271+j*120
            learned = j<rank
            next_rank = j==rank
            ui.panel((x,y,343,111),247)
            if next_rank or learned:
                pygame.draw.line(ui.surface,color,(x+2,y+8),(x+2,y+102),3)
            ui.text(name,x+17,y+9,20,PAPER if next_rank or learned else MUTED,True)
            if learned:
                ui.text('GELEERD',x+257,y+15,12,color)
            elif not next_rank:
                stamp(ui.surface,'locked',(x+310,y+23),17,MUTED)
            effect = {
                'offense': '+18% schade',
                'defense': '+18 leven en 7% minder schade',
                'mobility': '+8% snelheid en 8% kortere wachttijd',
            }[branch]
            ui.text(effect,x+17,y+40,15,MUTED)
            if branch=='offense' and j==1:
                ui.text('Ultieme techniek',x+17,y+68,15,GOLD)
            elif branch==linked:
                ui.text(FIELD[element]+'  +0,3 s',x+17,y+68,14,color)
            if next_rank:
                ui.button('Leren   ·   1 punt',(x+186,y+68,141,34),'skill:'+branch,can_learn,True)
    ui.text('Combinatie',90,642,18,art['color'],True)
    ui.wrap(skill_hints(element,g.settings['controls']),222,642,778,15,PAPER,1.25)
    ui.text('Resonantie',90,693,18,GOLD,True)
    ui.wrap('De derde slag geeft 8 energie en één lading. Met drie ladingen doet de volgende zware aanval 40% extra schade.',
            222,693,778,15,MUTED,1.25)


def inventory(ui,g,p,choices):
    c = p['character']
    items = c['inventory']
    ui.title(c['name'],'Inventaris','Hier kun je drankjes maken en gebruiken. Bij Ruben kun je relieken ruilen voor vaardigheidspunten.')
    entries = (
        ('tonic','Levensdrank','Herstelt tot 65 leven. Druk tijdens het spelen op H om te drinken.',(244,128,112)),
        ('essence','Geestessentie','Bevrijd geesten om essentie te vinden. Naoufal vraagt er vijf voor zijn missie.',MINT),
        ('relic','Reliek','Vind relieken in kisten en bij opdrachten. Je kunt er drie ruilen in de windtempel.',GOLD),
    )
    for i,(key,name,detail,tint) in enumerate(entries):
        x=90+i*370
        ui.panel((x,233,337,346),250)
        ui.text(name,x+22,250,27,PAPER,True)
        ui.fitted(str(items[key]),x+276,248,103,27,tint,True,True)
        center=x+168,363
        pygame.draw.circle(ui.surface,(*tint,42),center,58,1)
        pygame.draw.circle(ui.surface,(*tint,89),center,53,1)
        bob=2*math.sin(g.elapsed*1.6+i) if g.settings['camera_motion'] else 0
        stamp(ui.surface,key,(center[0],center[1]+bob),83,tint)
        ui.wrap(detail,x+22,436,296,16,MUTED,1.28)
    ui.button('Drinken   ·   H',(110,520,297,40),'tonic',items['tonic']>0 and 0<p['hp']<max_hp(c),True)
    ui.button('Brouwen voor 3 essentie',(480,520,297,40),'brew',
              items['essence']>=3 and items['tonic']<ITEM_LIMIT and p['hp']>0,True)
    ui.button('Ga naar de atlas',(850,520,297,40),'panel:map')
    ui.text('UITRUSTING',92,603,14,GOLD)
    cloth='Archiefmantel' if c.get('archive_mantle') else ROBE_STYLES[c.get('trim',0)]
    ui.text('Gewaad   ·   '+cloth,92,634,20,PAPER,True)
    ui.button('Aanpassen',(460,628,218,40),'panel:character')
    if 'pilot_light' in choices:
        ui.button('Volg het loodslicht',(697,628,239,40),'track:pilot_light',accent=True)


def combat_bar(ui,g,s,p,arts,color):
    controls = g.settings['controls']
    ui.panel((367,662,546,116),230)
    ui.bar(389,677,436,7,p['energy']/100,(115,221,197))
    ui.text(f"{int(p['energy'])} EN",862,669,14,PAPER,center=True)
    slots = [('light',arts['basic'],'LMB','offense'), ('heavy',arts['heavy'],controls['heavy'],'stars'),
             ('ability',arts['ability'],controls['ability'],p['character']['element']),
             ('ultimate',arts['ultimate'],controls['ultimate'],'relic'),('dodge','Ontwijk',controls['dodge'],'dodge')]
    costs=(0,22,25,45,18)
    for i,(kind,label,key,icon) in enumerate(slots):
        x = 428 + i*106
        cool = p['cooldowns'][kind]
        locked = kind=='ultimate' and p['character']['skills']['offense']<2
        exhausted = p['energy'] < costs[i] and not (kind=='heavy' and p['counter']>0)
        hint = 'Rang 2' if locked else f'{cool:.1f} s' if cool>0 else key.upper().replace('LEFT ','')
        tint = MUTED if locked or cool>0 else (247,165,101) if exhausted else color
        if i:
            pygame.draw.line(ui.surface,(64,88,91),(x-53,697),(x-53,758))
        stamp(ui.surface,'locked' if locked else icon,(x-24,711),21,tint)
        ui.text(hint,x+11,700,14 if len(hint)<7 else 11,tint,center=True)
        ui.text(label,x,727,14,MUTED if locked else PAPER,center=True)
        if kind in ('light','heavy'):
            stage = combo_stage(p,s['time']) if kind=='light' else p['resonance']
            for j in range(3):
                ui.bar(x-32+j*23,753,18,4,1 if j<stage else 0,GOLD if stage==3 else color)
        elif cool>0:
            maximum = {'ability':7,'ultimate':13,'dodge':1}[kind]*(1-p['character']['skills']['mobility']*.08)
            ui.bar(x-32,753,64,3,1-cool/maximum,color)
    if p['resonance']:
        charge = p['resonance']
        label = f'Resonantie  {charge}/3' if charge < 3 else controls['heavy'].upper()+'    Resonantie  +40%'
        ui.caption(label,640,633,16,GOLD)
    for field in s.get('fields',()):
        if field['owner'] != p['id']:
            continue
        remaining = max(0.,field['end']-s['time'])
        ui.panel((948,484,300,66),223)
        stamp(ui.surface,field['element'],(975,514),24,color)
        ui.text(FIELD[field['element']],1001,495,18,PAPER,True)
        ui.text(f'{remaining:.1f} s',1201,498,15,color,center=True)
        ui.bar(1001,528,219,4,remaining/(field['end']-field['start']),color)
