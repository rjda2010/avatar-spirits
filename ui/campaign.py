"""One continuous story across the title screen, journal and pause menu."""
import pygame
from ui.insignia import GOLD, MINT, MUTED, NIGHT, PAPER, stamp
from ui.moonwake import spaced
from world import story
from world.terrain import LORE

DETAILS = {'lanterns','crossing','beacon','moonwake','gardens','sky','starfall'}
ICONS = {'reijer':'lantern','lanterns':'lantern','grove':'earth','taro':'essence',
         'crossing':'ferry','beacon':'bell','frost':'water','moonwake':'moon',
         'gardens':'gardens','ember':'fire','cave':'relic','sky':'air',
         'starfall':'stars','rift':'offense','archive':'bell','echo':'moon','done':'stars'}
DIM = (139, 163, 165)


def chapter_label(key):
    if key == 'done':
        return 'VERHAAL VOLTOOID'
    return f'HOOFDSTUK {story.INDEX[key]+1:02}   /   {len(story.ORDER)}'


def preview(ui, key):
    """The title art remains visible, with a quiet caption for the saved chapter."""
    if key not in story.TITLES:
        key = story.ORDER[0]
    x = 660
    end = spaced(ui, chapter_label(key), x, 643, 13, GOLD, 2)
    ui.line(end+17, 651, 1205-end)
    ui.fitted(story.TITLES[key], x-2, 672, 552, 34, PAPER, True)
    ui.wrap(story.LEADS[key], x, 724, 557, 18, PAPER, 1.28)


def path_row(ui, key, index, active, finished, unlocked):
    rows = (len(story.ORDER)+1)//2
    x, y = 81 + index//rows*309, 179 + index%rows*49
    cx, cy = x+22, y+21
    rect = pygame.Rect(x,y,295,43)
    panel = key.split(':')[0]
    detail = unlocked and panel in DETAILS
    hover = detail and rect.collidepoint(ui.mouse)
    if detail:
        ui.buttons.append((rect,'panel:'+panel,True))
    if active or hover:
        pygame.draw.rect(ui.surface, (40,71,72) if hover else (60,59,45), rect, border_radius=6)
    if active:
        pygame.draw.rect(ui.surface, GOLD, rect, 1, border_radius=6)
    color = GOLD if active else MINT if finished else DIM
    pygame.draw.circle(ui.surface, GOLD if active else NIGHT, (cx,cy), 15)
    pygame.draw.circle(ui.surface, color, (cx,cy), 15, 1)
    ui.text(f'{index+1:02}', cx, cy-ui.font(14).get_height()//2, 14, NIGHT if active else color, center=True)
    label = PAPER if active or hover or unlocked else DIM
    ui.fitted(story.TITLES[key], x+46, y+10, 203, 17, label)
    if not unlocked:
        stamp(ui.surface,'locked',(x+275,cy),15,DIM)
    elif finished:
        pygame.draw.lines(ui.surface, MINT, False, [(x+253,cy),(x+257,cy+4),(x+265,cy-5)], 2)
    if detail:
        pygame.draw.lines(ui.surface, GOLD if hover or active else MUTED, False,
                          [(x+276,cy-5),(x+281,cy),(x+276,cy+5)], 2)


def journal(ui, snapshot, character, objective, selected):
    key = story.current(snapshot,character)
    complete = key == 'done'
    # Legacy saves can include later achievements. Count them once the path reaches them.
    finished = story.ORDER[:story.INDEX[key]]
    ui.title('Het verhaal van de vier naties','Reisdagboek')
    ui.text(f'{len(finished)} van {len(story.ORDER)} hoofdstukken voltooid',1197,88,16,MINT,right=True)
    for i,chapter in enumerate(story.ORDER):
        color = MINT if chapter in finished else GOLD if chapter == key else (57,81,85)
        pygame.draw.rect(ui.surface,color,(1199-18*(len(story.ORDER)-i),123,14,4),border_radius=2)
    rows = (len(story.ORDER)+1)//2
    for x,count in ((103,rows),(412,len(story.ORDER)-rows)):
        pygame.draw.line(ui.surface,(59,86,87),(x,200),(x,200+(count-1)*49))
    for i,chapter in enumerate(story.ORDER):
        path_row(ui,chapter,i,chapter==key,chapter in finished,i<=len(finished))

    # A seal, engraved horizon and warm text distinguish the current page.
    ui.panel((711,179,487,485),247)
    color = MINT if complete else GOLD
    for x in (742,1013):
        ui.line(x,243,154)
    for radius in (36,43):
        pygame.draw.circle(ui.surface, (94,116,106), (955,243), radius, 1)
    stamp(ui.surface,ICONS[key.split(':')[0]],(955,243),57,color)
    ui.text(chapter_label(key),955,303,14,color,center=True)
    ui.fitted(story.TITLES[key],955,329,430,31,PAPER,True,True)
    ui.wrap(story.TEXT[key],743,381,423,17,MUTED,1.26)
    ui.line(743,502,423)
    ui.text('NA DE REIS' if complete else 'VOLGENDE STAP',743,518,13,color)
    ui.wrap(objective.instruction,743,544,423,17,PAPER,1.21)
    detail = key.split(':')[0]
    follow = 'Je volgt het verhaal' if selected=='story' else 'Volg het verhaal'
    ui.button('Volg de route naar de Echokring' if complete else follow,
              (743,606,219 if detail in DETAILS else 423,40),'track:story',accent=True)
    if detail in DETAILS:
        ui.button('Hoofdstuk bekijken',(974,606,192,40),'panel:'+detail)
    ui.line(80,686,1120)
    ui.button('Wereldatlas',(81,707,190,39),'panel:map')
    found = sum(f'lore{i}' in character['lore'] for i in range(len(LORE)))
    ui.button(f'Inscripties  ·  {found} / {len(LORE)}',(285,707,202,39),'panel:records')
