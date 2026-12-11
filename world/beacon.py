"""Het mistbaken. Two pilot signals guide the mail skiff into Lantern Haven."""
from math import hypot

from world import crossing

TITLE = 'Het mistbaken'
ORGAN = (29., 51.)
DOCK = (38., 61.)
# Low, middle and high bells, ordered from the meadow to the river.
BELLS = ((22., 49.), (28., 58.), (35., 52.))
NAMES = ('Anker', 'Golf', 'Ster')
PITCHES = (196., 246.94, 329.63)
SCORES = ((0, 1, 2), (2, 0, 1, 0))
BEAT = .76
ARRIVAL = 5.
DONE = 4
HINTS = (
    'Lees het logboek bij het baken ten noorden van de steiger.',
    'Speel de eerste roep na op de drie klokken. Het baken herhaalt hem voor je.',
    'Ise antwoordt! Geef haar het tweede sein om de vaargeul te openen.',
    'Loop naar de nieuwe aanlegsteiger en neem de post van Ise aan.',
    'De postboot ligt aan de steiger. Open je inventaris om met Ises loodslicht een schatkist te vinden.',
)


def stage(character):
    return character.get('mistbaken', 0)


def valid(value):
    return type(value) is int and 0 <= value <= DONE


def nearby(player, point):
    return hypot(player['x'] - point[0], player['z'] - point[1]) < 2.9


def location(player):
    for index, point in enumerate((*BELLS, ORGAN, DOCK)):
        if nearby(player, point):
            return index
    return None


def prompt(player):
    place = location(player)
    if place is None:
        return None
    if place < 3:
        return 'Luid de klok · ' + NAMES[place]
    if place == 3:
        if stage(player['character']) in (1, 2):
            return 'Luister naar het baken'
        return 'Lees het bakenlogboek'
    return 'Onderzoek de aanlegsteiger'


def demo_note(player, now):
    current = stage(player['character'])
    start = player.get('beacon_demo')
    if start is None or current not in (1, 2):
        return None
    elapsed = now - start
    score = SCORES[current - 1]
    if 0 <= elapsed < len(score) * BEAT and elapsed % BEAT < BEAT * .77:
        return score[int(elapsed / BEAT)]
    return None


def step_demo(sim, player, previous_time):
    start = player.get('beacon_demo')
    if start is None:
        return
    verse = stage(player['character'])
    if verse not in (1, 2):
        player.pop('beacon_demo', None)
        return
    score = SCORES[verse - 1]
    beat = int((sim.time - start) / BEAT)
    if beat >= len(score):
        player.pop('beacon_demo', None)
    elif beat > int((previous_time - start) / BEAT):
        sim.emit('beacon_sound', player=player['id'], sound=str(score[beat]))


def visit(sim, player):
    place = location(player)
    if place is None:
        return False
    character = player['character']
    current = stage(character)

    def advance(value):
        character['mistbaken'] = value
        player['beacon_count'] = 0
        sim.emit('beacon_checkpoint', player=player['id'], stage=value)

    def listen(verse):
        player['beacon_count'] = 0
        player['beacon_demo'] = sim.time
        sim.emit('beacon_sound', player=player['id'], sound=str(SCORES[verse-1][0]))

    def speak(name, text):
        sim.emit('dialogue', player=player['id'], name=name, text=text)

    if place == 3:
        if current == 0:
            advance(1)
            speak('Het bakenlogboek', 'Aan de overkant wacht Ise met haar eerste postboot. Op haar kaart eindigt de rivier hier. '
                  'In de marge staat Rubens handschrift: “Laat haar horen waar Haven begint.” Gebruik het baken nog eens om de roep te horen en te zien.')
        elif current in (1, 2):
            listen(current)
            sim.tell(player, 'Onthoud de klokken. Loop naar elke klok en luid haar in dezelfde volgorde.')
        else:
            sim.tell(player, HINTS[current])
    elif place == 4:
        if current == 3 and sim.time >= player.get('beacon_arrival', 0):
            advance(DONE)
            letter = {'names':'Tussen de naamlichtjes herkende ik de ingang.',
                      'watch':'Naoufal hield de veerlamp voor me omhoog.'}.get(crossing.ending(character),
                        'Ik zag jullie drie boeien door de nevel heen.')
            speak('Ise · eerste postvaart', f'“{letter} Jij mag mijn loodslicht houden.” Ise hangt het lampje aan je riem. '
                  'Op de eerste envelop staat alleen ‘Thuis’. “Voor Reijer”, zegt Ise. “Hij weet wel van wie.”')
        elif current == DONE:
            speak('Het postregister', 'Naast Ises eerste aankomst staat een tweede regel in verse inkt: “Volgende afvaart bij dageraad. Eén plaats vrij.”')
        else:
            sim.tell(player, 'De postboot komt langszij.' if current == 3 else 'Een lege postzak hangt aan een haak. Bij het baken ligt het logboek.')
    else:
        sim.emit('beacon_sound', player=player['id'], sound=str(place))
        player['beacon_strike'] = (place, sim.time)
        if current in (1, 2):
            player.pop('beacon_demo', None)
            score = SCORES[current - 1]
            count = player.get('beacon_count', 0)
            if place != score[count]:
                player['beacon_count'] = 0
                sim.tell(player, 'De toon sterft weg. Probeer deze roep opnieuw of luister bij het baken.')
            elif count + 1 == len(score):
                advance(current + 1)
                if current == 1:
                    sim.tell(player, 'Een bel antwoordt uit de mist. Luister bij het baken naar het tweede sein.')
                else:
                    player['beacon_arrival'] = sim.time + ARRIVAL
                    sim.tell(player, 'Drie boeien lichten op. Aan het water verschijnt een boot!')
            else:
                player['beacon_count'] = count + 1
                sim.tell(player, f'{NAMES[place]} klinkt over de oever. {count + 1} van {len(score)} tonen.')
        elif current == 0:
            sim.tell(player, HINTS[0])
    return True
