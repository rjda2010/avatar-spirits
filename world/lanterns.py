"""A village trail told through the inscriptions on four wayposts."""
from math import hypot

from world import crossing
from world.rewards import give_item


TITLE = 'Het lichtspoor'
START = {'id': 'haven', 'name': 'De wachtpaal', 'x': -7., 'z': -1.}
LIGHTS = (
    {'id': 'reed', 'name': 'Het rietlicht', 'x': 32., 'z': 34.},
    {'id': 'eave', 'name': 'Het daklicht', 'x': -18., 'z': 24.},
    {'id': 'wing', 'name': 'Het vleugellicht', 'x': 0., 'z': 39.},
)
POSTS = (START, *LIGHTS)
COMPLETE = len(POSTS)
REWARD = 3
CLUES = (
    'Lees de wachtpaal bij de ingang van Haven.',
    'Zoek het rietlicht aan de rivier, voorbij de steiger.',
    'Zoek het daklicht tussen de twee huizen in het westen.',
    'Zoek het vleugellicht bij het zweefplatform van Haven.',
    'Alle drie de lantaarns branden. Bij de wachtpaal hangt een briefje voor je.',
)

AFTER_DARK = {
    'haven': 'Onder de drie tekens hangt een briefje. “Mira droeg de lucifers. Ik mocht de olie dragen. '
             'Pas jaren later begreep ik waarom ze een leeg flesje aan een kind van acht gaf. Dank je dat je onze weg weer hebt aangestoken. — Naoufal”',
    'reed': 'In het riet hangt een stukje lont te drogen. Aan het touwtje zit een etiket in een kinderhandschrift. '
            '“Voor morgen. Vandaag mocht ik hem zelf aansteken.”',
    'eave': 'Iemand heeft een haakje onder de dakrand geschroefd. Er hangt een droge jas aan. '
            'Op de zak staat met krijt één woord. “Leenjas.”',
    'wing': 'Op de achterkant staan kleine streepjes naast een lange kerf. Iemand probeerde steeds hoger te reiken. '
            'Bij het bovenste streepje schreef Mira: “Vandaag kon Naoufal zelf bij de lont.”',
}
RIVER_NOTES = {
    'names': 'Onder de lamp ligt een restje gevouwen papier. “Mijn eerste bootje sloeg om. Op het tweede schreef ik Mira. '
             'Bij dit licht kon ik haar naam nog lezen toen het bootje de bocht om ging.”',
    'watch': 'Onder het rietlicht staat een blikje lampolie. Op het deksel heeft Naoufal geschreven: '
             '“Voor de volgende roeier. Als je dit licht vanaf het water ziet, ben je bijna thuis.”',
}
INSCRIPTIONS = (
    'In het hout staan drie tekens: een riethalm, een dakpan en een vleugel. '
    'Eronder schreef iemand: “Toen ik de weg kwijtraakte in de mist, liet mijn zus drie lichtjes voor me achter. '
    'Het eerste vond ik aan de rivier, voorbij de steiger.”',
    'Het licht valt op een riethalm in het glas. Op de voet staat: '
    '“Aan de oever klonk de regen harder dan mijn voetstappen. Vanaf hier zag ik twee daken in het westen. '
    'Daartussen brandde haar tweede licht.”',
    'Onder de dakpan ligt een veer. “Toen ik tussen de huizen stond, riep mijn zus vanaf het zweefplatform. '
    'Bij het licht met de vleugel durfde ik eindelijk terug te roepen.”',
    'Het derde licht springt aan. Onder het glas staat in twee handschriften: '
    '“Voor wie na ons thuiskomt.” In de voet van de paal vind je drie relikwieën. Ruben kan je er een vaardigheidspunt voor geven.',
)


def progress(character):
    return character.get('lantern_trail', 0)


def valid(value):
    return type(value) is int and 0 <= value <= COMPLETE


def instruction(character):
    return CLUES[progress(character)]


def target(character):
    # Once discovered, the trail is navigated using the physical landmarks.
    return (START['x'], START['z']) if progress(character) == 0 else None


def near(player):
    return next((post for post in POSTS
                 if hypot(player['x'] - post['x'], player['z'] - post['z']) < 3.5), None)


def prompt(player):
    post = near(player)
    if post is None:
        return None
    step = progress(player['character'])
    if post == START:
        return 'Lees de wachtpaal'
    if step > POSTS.index(post):
        return 'Lees de inscriptie'
    return 'Onderzoek de lantaarn'


def visit(sim, player):
    post = near(player)
    if post is None:
        return False
    character = player['character']
    step = progress(character)
    index = POSTS.index(post)
    if index == step:
        character['lantern_trail'] = step + 1
        if step + 1 == COMPLETE:
            give_item(character, 'relic', REWARD)
        if index:
            sim.emit('pickup', x=post['x'], z=post['z'], element='fire')
        sim.emit('lantern_checkpoint', player=player['id'], progress=step + 1)
        text = INSCRIPTIONS[index]
    elif index > step:
        text = 'Het glas blijft donker. ' + instruction(character)
    elif step == COMPLETE:
        text = AFTER_DARK[post['id']]
        if post['id'] == 'reed' and crossing.stage(character) == 'done':
            text = RIVER_NOTES.get(crossing.ending(character), text)
    else:
        text = INSCRIPTIONS[index]
    sim.emit('dialogue', player=player['id'], name=post['name'], text=text)
    return True


def merge_checkpoint(known, incoming):
    candidate = progress(incoming)
    if valid(candidate) and candidate > progress(known):
        known['lantern_trail'] = candidate
        if candidate == COMPLETE:
            # The room keeps its own inventory, including rewards for this trail.
            give_item(known, 'relic', REWARD)
