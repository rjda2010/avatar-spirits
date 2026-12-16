"""De sterrenpost. Character checkpoints persist, individual attempts run on the host."""
import math
from world.rewards import give_item

TITLE = 'De sterrenpost'
CHAPTERS = ('De brief zonder adres', 'De vlucht van Lio', 'De sterrenregen')
DESK = (-16., 62.)
DIALS = ((-9., 70.), (-16., 73.), (-23., 70.))
NAMES = ('Veer', 'Oog', 'Staart')
MASKS = (3, 7, 6)
GATES = ((-16., 82.), (-30., 95.), (-22., 111.), (-40., 122.), (-54., 137.), (-45., 154.))
COURT = GATES[-1]
PADS = ((-38., 161.), (-52., 164.), (-45., 171.))
FALLS = (0, 2, 1, 0, 1)
ALTARS = ((-39., 179.), (-51., 179.))
FIRST_RUN = 2
FIRST_FALL = FIRST_RUN + len(GATES) - 1
CHOICE = FIRST_FALL + len(FALLS)
DONE = CHOICE + 1
FLAME_TIME = 4.6
FALL_TIME = 4.2


def stage(c):
    return c.get('star_post', 0)


def valid(c):
    step = stage(c)
    mask = c.get('star_dials', 2)
    return (type(c.get('lio_resting', False)) is bool and type(step) is int and 0 <= step <= DONE+1 and
            type(mask) is int and 0 <= mask < 8 and (step != 1 or mask != 7))


def chapter(step):
    return int(step >= FIRST_RUN) + int(step >= FIRST_FALL)


def close(p, point, radius=2.8):
    return math.hypot(p['x']-point[0], p['z']-point[1]) <= radius


def checkpoint(c):
    step = stage(c)
    if step <= 1:
        return DESK
    if step < FIRST_FALL:
        return GATES[step-FIRST_RUN]
    if step < CHOICE:
        return COURT
    return (-45., 176.) if step == CHOICE else ALTARS[step-DONE]


def objective(c, running=False):
    step = stage(c)
    if step == 0:
        return 'Lees de brief onder de koperen maan in de zuidelijke weide.', DESK
    if step == 1:
        return 'Laat alle drie de sterren branden. Elke schijf keert ook zijn buren om.', DIALS[1]
    if step < FIRST_FALL:
        number = step-FIRST_RUN
        if running:
            return f'Poort {number+1} van 5. Ren door de gouden boog voor het licht dooft.', GATES[number+1]
        return 'Roep Lio bij de boog. Sprint daarna naar de volgende poort.', GATES[number]
    if step < CHOICE:
        if running:
            return 'Blijf in de gouden cirkel tot de ster landt. Volg dan de volgende.', PADS[FALLS[step-FIRST_FALL]]
        return 'Roep de sterrenregen op bij de laatste poort.', COURT
    if step == CHOICE:
        return 'Kies waar de brief thuishoort. Goud brengt hem naar Haven, blauw naar de hemel.', checkpoint(c)
    if step == DONE:
        return 'Reijer heeft de brief. Lio verlicht de nacht boven het dorpsplein.', (0., 10.)
    return 'De sterren dragen de brief. Kijk omhoog bij de sterrenwacht.', COURT


def prompt(p):
    step = stage(p['character'])
    if step <= 1 and close(p, DESK):
        return 'Lees de brief van Ise' if not step else 'Herlees de aanwijzing'
    if step == 1:
        for i, point in enumerate(DIALS):
            if close(p, point):
                return 'Draai de schijf van de ' + NAMES[i].lower()
    if FIRST_RUN <= step < CHOICE and 'star_until' not in p and close(p, checkpoint(p['character']), 3.25):
        return 'Roep Lio' if step < FIRST_FALL else 'Laat de sterren vallen'
    if step == CHOICE:
        if close(p, ALTARS[0]):
            return 'Geef de brief aan Reijer'
        if close(p, ALTARS[1]):
            return 'Stuur de brief naar de hemel'
    if step >= DONE and close(p, ALTARS[step-DONE]):
        return 'Lees het antwoord'
    return None


def save(sim, p, step):
    p['character']['star_post'] = step
    sim.emit('star_checkpoint', player=p['id'], stage=step)


def speak(sim, p, name, text):
    sim.emit('dialogue', player=p['id'], name=name, text=text, star=True)


def answer(sim, p, step):
    if step == DONE:
        speak(sim, p, 'Reijer · bij het ochtendlicht',
              '“Mijn zus schreef altijd op de achterkant van een kaart. Ik had de hele hemel afgezocht. En hier, onder haar duimafdruk, staat ons huis.” Die nacht branden er twee rijen lichtjes boven het plein.')
    else:
        speak(sim, p, 'Handschrift op de hemel',
              'Lio vouwt de brief open tussen de sterren. Er verschijnt een antwoord in dezelfde blauwe inkt. “Reijer, ik heb de lamp gezien. Je mag nu gaan slapen.” Boven de sterrenwacht blijft een vleugel van licht hangen.')


def visit(sim, p):
    if not prompt(p):
        return False
    c = p['character']
    step = stage(c)
    if step <= 1 and close(p, DESK):
        if not step:
            save(sim, p, 1)
        opening = ('Herken je de envelop met ‘Thuis’ erop?' if c.get('mistbaken') == 4
                   else 'Er zat een brief in mijn postzak met maar één woord erop. Thuis.')
        speak(sim, p, 'Ise · een gescheurde envelop',
              opening + ' Toen ik hem opende, vloog er een lichtmot uit. Lio zoekt de afzender. Laat de drie sterren samen schijnen. Wie één schijf draait, keert ook de sterren ernaast om.')
    elif step == 1:
        index = next(i for i, point in enumerate(DIALS) if close(p, point))
        mask = c.get('star_dials', 2) ^ MASKS[index]
        c['star_dials'] = mask
        if mask == 7:
            sim.xp(p, 90)
            save(sim, p, FIRST_RUN)
            speak(sim, p, 'De eerste regel · 90 XP',
                  '“Lieve broer, van boven lijkt de rivier op een draad van zilver.” Lio trekt de draad strak tussen de poorten. Roep hem onder de eerste boog en sprint door de volgende. Elke boog geeft hem nieuw licht.')
        else:
            save(sim, p, 1)
    elif step < CHOICE:
        p['star_until'] = sim.time + (FLAME_TIME if step < FIRST_FALL else FALL_TIME)
        sim.emit('star_begin', player=p['id'])
    elif step == CHOICE:
        ending = DONE if close(p, ALTARS[0]) else DONE+1
        give_item(c, 'relic', 3)
        sim.xp(p, 180)
        save(sim, p, ending)
        answer(sim, p, ending)
    else:
        answer(sim, p, step)
    return True


def tick(sim, p):
    if 'star_until' not in p:
        return
    step = stage(p['character'])
    remaining = p['star_until'] - sim.time
    if step < FIRST_FALL:
        if not close(p, GATES[step-FIRST_RUN+1], 3.):
            if remaining <= 0:
                p.pop('star_until')
                sim.tell(p, 'Lio rust uit bij de vorige boog. Roep hem daar opnieuw.')
            return
        if step+1 == FIRST_FALL:
            p.pop('star_until')
            sim.xp(p, 120)
            speak(sim, p, 'De tweede regel · 120 XP',
                  '“Laat de lamp nog even aan. Ik zie je huis.” Op de envelop verschijnen vijf gaatjes. Roep hier de sterrenregen op. Ga in de gouden cirkel staan en vang elk lichtje op wanneer het landt.')
        else:
            p['star_until'] = sim.time + FLAME_TIME
    else:
        if not close(p, COURT, 29.):
            p.pop('star_until')
            return
        if remaining > 0:
            return
        p['star_until'] = sim.time + FALL_TIME
        if not close(p, PADS[FALLS[step-FIRST_FALL]], 3.2):
            sim.tell(p, 'Gemist. Dezelfde ster valt opnieuw.')
            return
        if step+1 == CHOICE:
            p.pop('star_until')
            speak(sim, p, 'De laatste regel',
                  '“Als je dit leest, wijs me dan de weg naar huis.” De inkt is nog nat. Leg de brief bij de gouden zon voor Reijer of bij de blauwe maan voor zijn zus. Lio wacht op je keuze.')
    save(sim, p, step+1)
