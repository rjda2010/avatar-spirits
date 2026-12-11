"""The player's record of the lantern trail in Haven."""
import pygame

from world import lanterns


PAPER = (241, 220, 179)
AMBER = (248, 191, 100)
UNLIT = (123, 151, 148)
NIGHT = (16, 36, 40)


def draw_lamp(surface, x, y, lit):
    outline = AMBER if lit else UNLIT
    pygame.draw.line(surface, outline, (x, y - 70), (x, y - 39), 2)
    points = [(x - 24, y - 37), (x + 24, y - 37), (x + 31, y - 18),
              (x + 26, y + 23), (x + 14, y + 38), (x - 14, y + 38),
              (x - 26, y + 23), (x - 31, y - 18)]
    pygame.draw.polygon(surface, (126, 78, 40) if lit else NIGHT, points)
    pygame.draw.polygon(surface, outline, points, 2)
    pygame.draw.line(surface, outline, (x - 25, y - 30), (x + 25, y - 30), 2)
    pygame.draw.line(surface, outline, (x - 18, y + 32), (x + 18, y + 32), 2)
    if lit:
        pygame.draw.polygon(surface, AMBER, [(x, y - 18), (x + 9, y + 4),
                                             (x + 5, y + 13), (x - 6, y + 13), (x - 10, y + 4)])


def journal(ui, character, interact_key):
    stage = lanterns.progress(character)
    lit_count = max(0, stage - 1)
    ui.surface.fill((12, 27, 31))
    ui.title('Lantern Haven', lanterns.TITLE)
    ui.text(f'Lantaarns aangestoken   {lit_count} / {len(lanterns.LIGHTS)}', 80, 194, 27, PAPER, serif=True)
    ui.text('JE AANWIJZING' if stage < lanterns.COMPLETE else 'HET SPOOR IS VOLTOOID', 80, 293, 15, AMBER)
    ui.wrap(lanterns.instruction(character), 80, 331, 405, 24, PAPER, 1.35)
    if stage < lanterns.COMPLETE:
        ui.wrap(f'Gebruik {interact_key} bij een lantaarnpaal om hem te onderzoeken.', 80, 495, 385, 18)
        ui.button('Volg het lichtspoor', (80, 586, 258, 46), 'track:lanterns', accent=True)
    else:
        ui.button('Volg het hoofdverhaal', (80, 586, 258, 46), 'track:story', accent=True)

    ui.panel((523, 205, 674, 397))
    pygame.draw.line(ui.surface, UNLIT, (568, 300), (1150, 300), 2)
    for index, light in enumerate(lanterns.LIGHTS):
        x = 647 + 213 * index
        lit = index < lit_count
        draw_lamp(ui.surface, x, 370, lit)
        ui.text(light['name'] if lit else 'Onontdekt', x, 445, 19, PAPER if lit else UNLIT,
                serif=True, center=True)
    ui.button('Terug naar dagboek', (80, 705, 244, 44), 'panel:journal')
    ui.button('Sluiten · Esc', (1029, 705, 167, 44), 'close')
