"""Soravallei. The watercourse is personal, the market clock is shared."""
import math
from world.rewards import ITEM_LIMIT, give_item

TITLE = 'De watertuinen'
VALLEY = (120., 142.)
FALLS = (120., 164.)
WHEEL = (113.1, 161.7)
CAVE = (120., 170.)
GATES = ((120., 153.), (108., 143.), (132., 143.))
BEDS = ((102., 133.), (114., 133.), (126., 133.), (138., 133.))
NAMES = ('Sneeuwklok', 'Vuurlelie', 'Zonnekroon', 'Maanroos')
HUES = ((.38, .89, 1.), (1., .32, .14), (1., .78, .15), (.84, .5, 1.))
MARKET = ((102., 121.), (110., 121.))
# Each fork chooses one branch. The far end supplies exactly one flower.
CHANNELS = ((FALLS, GATES[0]), (GATES[0], GATES[1]), (GATES[0], GATES[2]),
            (GATES[1], BEDS[0]), (GATES[1], BEDS[1]),
            (GATES[2], BEDS[2]), (GATES[2], BEDS[3]))
COMPLETE = 6


def stage(c):
    return c.get('gardens', 0)


def valid(c):
    return (type(stage(c)) is int and 0 <= stage(c) <= COMPLETE
            and type(c.get('sluices', 0)) is int and 0 <= c.get('sluices', 0) < 8)


def merge(known, incoming):
    if valid(incoming) and stage(incoming) >= stage(known) and 'gardens' in incoming:
        known['gardens'] = stage(incoming)
        known['sluices'] = incoming.get('sluices', 0)


def route(c):
    mask = c.get('sluices', 0)
    fork = 1 + (mask & 1)
    flower = 2*(fork-1) + ((mask >> fork) & 1)
    return fork, flower


def cycle(day_time, merchant=False):
    """Two daily rounds, with a pause at each end of the market."""
    angle = math.tau*(day_time / 270. + (.19 if merchant else 0.))
    return math.sin(angle), math.cos(angle)


def resident(day_time, merchant=False):
    phase, slope = cycle(day_time, merchant)
    x = 106. + 2.8*phase if merchant else 121. + 5.5*phase
    z = 122.6 if merchant else 124.5 + 2.*slope
    return x, z


def arrival(c, day_time):
    x,z = resident(day_time)
    # Keep Nima in view over the player's shoulder, within speaking distance.
    return x + 1.65, z - 2.23


def objective(c, day_time):
    step = stage(c)
    if not step:
        return 'Zoek tuinier Nima bij de marktkramen van Soravallei.', resident(day_time)
    if step <= 4:
        index = step - 1
        fork, flower = route(c)
        name = NAMES[index]
        if index // 2 != fork-1:
            return f'Draai de sluis bij de waterval om het water naar de {name} te leiden.', GATES[0]
        if index != flower:
            return f'Draai de kleine sluis. De {name} heeft water nodig.', GATES[fork]
        return f'Volg de stroom naar de {name} en laat de bloem opengaan.', BEDS[index]
    if step == 5:
        return 'Loop onder de waterval door. Kijk wat er achter het water schuilt.', CAVE
    return 'Het rad draait weer. Bij Mees kun je essentie en relieken ruilen.', resident(day_time, True)


def nearby(p, point, radius=3.1):
    return math.hypot(p['x']-point[0], p['z']-point[1]) <= radius


def contact(p, day_time):
    if not nearby(p, VALLEY, 34.) or p.get('gliding') or p.get('sky_run'):
        return None
    if nearby(p, resident(day_time)):
        return 'nima', 0, 'Praat met Nima'
    if nearby(p, CAVE):
        return 'cave', 0, 'Onderzoek het bronzen nest'
    for i, point in enumerate(GATES):
        if nearby(p, point):
            return 'gate', i, 'Keer de stroom'
    for i, point in enumerate(BEDS):
        if nearby(p, point):
            return 'bed', i, 'Raak de ' + NAMES[i] + ' aan'
    for i, point in enumerate(MARKET):
        if nearby(p, point, 2.8):
            offer = ('Ruil 4 essentie voor 1 reliek', 'Ruil 1 reliek voor 2 drankjes')[i]
            return 'market', i, offer if stage(p['character']) == COMPLETE else 'Bekijk de koopwaar'
    if nearby(p, resident(day_time, True)):
        return 'merchant', 0, 'Praat met Mees'
    return None


def visit(sim, p):
    action = contact(p, sim.day_time)
    if not action:
        return False
    kind, index, _ = action
    c = p['character']
    step = stage(c)
    bag = c['inventory']

    def say(name, words):
        speaker = {'nima':'nima','market':'mees','merchant':'mees','cave':'kingfisher'}.get(kind)
        sim.emit('dialogue', player=p['id'], name=name, text=words, speaker=speaker)

    def save():
        sim.emit('gardens_checkpoint', player=p['id'])
        sim.emit('pickup', x=p['x'], z=p['z'], element='water')

    if kind == 'nima':
        if not step:
            c['gardens'] = 1
            save()
            say('Nima · tuinier', 'Hoor je de waterval? Gisteren kon ik hier geen woord verstaan door het geratel van ons rad. Nu slaapt zelfs mijn kleinste bloem. Volg het water naar de Sneeuwklok en raak haar aan. Keer daarna de stroom bij de bronzen sluizen.')
        elif step == COMPLETE:
            say('Nima · tuinier', 'Dat tikje om de acht tellen? Mijn vader maakte één schoep iets te kort. Ik heb het zo gelaten. Dan weet ik altijd welk rad ik hoor.')
        else:
            say('Nima · tuinier', objective(c, sim.day_time)[0] + ' De blauwe lijn in je dagboek laat zien waar het water nu loopt.')
    elif kind == 'merchant' or (kind == 'market' and step < COMPLETE):
        if step < COMPLETE:
            say('Mees · koopman', 'Zonder stromend water blijft de pers stil. Als Nima de tuin weer laat bloeien, ruil ik vier druppels essentie voor een reliek. Bij de rode kraam krijg je twee drankjes voor een reliek.')
        else:
            say('Mees · koopman', 'De pers loopt als een zonnetje. Ruil bij de blauwe kraam vier druppels essentie voor één reliek, of bij de rode één reliek voor twee drankjes.')
    elif kind == 'market':
        price, cost, goods, count = (('essence', 4, 'relic', 1), ('relic', 1, 'tonic', 2))[index]
        if bag[price] < cost:
            sim.tell(p, ('Je hebt vier druppels essentie nodig.', 'Je hebt een reliek nodig.')[index])
        elif bag[goods] + count > ITEM_LIMIT:
            sim.tell(p, 'Je tas zit vol.')
        else:
            bag[price] -= cost
            bag[goods] += count
            save()
            sim.tell(p, ('Mees geeft je één reliek.', 'Mees geeft je twee genezende drankjes.')[index])
    elif step == 0:
        sim.tell(p, 'Nima wacht op je, aan de rand van de tuin.')
    elif kind == 'gate':
        c['sluices'] = c.get('sluices', 0) ^ (1 << index)
        save()
        sim.tell(p, 'Het water stroomt naar de ' + NAMES[route(c)[1]] + '.')
    elif kind == 'bed':
        if index < step-1:
            sim.tell(p, 'De ' + NAMES[index] + ' staat in bloei.')
        elif index != step-1:
            sim.tell(p, 'De ' + NAMES[step-1] + ' moet eerst opengaan.')
        elif route(c)[1] != index:
            sim.tell(p, 'Het bed is droog. Keer de stroom bij de sluizen.')
        else:
            c['gardens'] += 1
            sim.xp(p, 40)
            save()
            if index == 3:
                say('De Maanroos', 'Een veer valt uit de laatste bloem. Ze zweeft dwars door het gordijn van water. Daarachter klinkt één enkele tik van een houten schoep.')
            else:
                sim.tell(p, 'De ' + NAMES[index] + ' bloeit. Nu de ' + NAMES[index+1] + '.')
    elif step == 5:
        c['gardens'] = COMPLETE
        give_item(c,'essence',4)
        give_item(c,'relic',1)
        sim.xp(p, 140)
        save()
        say('Het bronzen nest', 'Een jonge ijsvogel tilt zijn kop op. Je schuift het nest van de as op de warme steen ernaast. Het rad komt op gang. De koopman wenkt je vanuit zijn kraam. Je vindt vier druppels essentie en een reliek tussen de veren.')
    else:
        sim.tell(p, 'De ijsvogel slaapt.' if step == COMPLETE else 'Het nest zit vast. Er ontbreken nog bloemen in de tuin.')
    return True
