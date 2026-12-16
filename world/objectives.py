"""Journal objectives derived from the shared world and current character."""
from dataclasses import dataclass
from math import atan2, degrees
from world import beacon, crossing, lanterns, tidesong, starfall, gardens

from world.archive import KEEPER_ID, can_wear_mantle
from world.flight import COURSES, has_glider
from world.terrain import LANDMARKS, ARCHIVE, ARCHIVE_BELLS, ARCHIVE_CACHE, ARCHIVE_ENTRY, ARCHIVE_ARENA, NPCS

SHRINES = ('grove', 'frost', 'ember')
LANDMARK_BY_ID = {landmark['id']: landmark for landmark in LANDMARKS}
NPC_BY_ID = {npc['id']: npc for npc in NPCS}


@dataclass(frozen=True)
class Objective:
    title: str
    instruction: str
    position: tuple[float, float] | None = None


def destination(place):
    return place['x'], place['z']


WAYPOINTS = {
    f'waypoint:{place["id"]}': Objective(place['name'], 'Follow the compass to your waypoint.', destination(place))
    for place in LANDMARKS
}


def objectives(snapshot, character, pin=None):
    """The automatic story objective and any currently trackable alternatives."""
    quest = snapshot['quest']
    available = {}
    if pin is not None:
        available['pin'] = Objective('Mijn kaartspeld', 'Volg de speld naar de plek die je hebt gemarkeerd.', pin)
    for ally in snapshot.get('players', ()):
        if ally.get('shared_pin'):
            name = ally['character']['name']
            available['party:'+ally['id']] = Objective('Speld van '+name, 'Ga naar het verzamelpunt.', tuple(ally['shared_pin']))
    witnesses={npc['id']:(npc['x'],npc['z']) for npc in crossing.cast(character)}
    if quest['finished']:
        story = archive_objective(snapshot,character)
    elif not quest['started']:
        story = Objective('Keeper Reijer', 'Spreek met Reijer in Lantern Haven.', witnesses['sena'])
    else:
        enemies = {enemy['id']: enemy for enemy in snapshot['enemies']}
        for shrine in SHRINES:
            if shrine in quest['seals']:
                continue
            landmark = LANDMARK_BY_ID[shrine]
            guardian = enemies.get(shrine)
            if guardian and guardian['hp'] > 0:
                instruction = 'Bevrijd de aangetaste wachter.'
                position = destination(guardian)
            else:
                instruction = 'Ga naar het heiligdom en herstel de echo.'
                position = destination(landmark)
            available[shrine] = Objective(landmark['name'], instruction, position)
        story = next((available[key] for key in SHRINES if key in available), Objective(
            'The Hollow Between', 'Bevrijd Nahl van de duisternis.',
            destination(enemies.get('rift', LANDMARK_BY_ID['rift'])),
        ))
    moon=Objective(tidesong.TITLE,tidesong.instruction(character,quest),tidesong.destination(character,quest))
    if tidesong.stone_ready(character,quest) or ('frost' in quest['seals'] and len(quest['seals'])<3
            and not quest['finished'] and tidesong.stage(character)!='done'):
        story=moon
    available['story'] = story
    available['moonwake'] = moon
    available['lanterns'] = Objective(lanterns.TITLE, lanterns.instruction(character), lanterns.target(character))
    bearer = next((p for p in snapshot.get('players', ()) if p['character'].get('uid') == character.get('uid')), None)
    step = starfall.stage(character)
    hint, point = starfall.objective(character, bearer is not None and 'star_until' in bearer)
    available['starfall'] = Objective(starfall.CHAPTERS[starfall.chapter(step)], hint, point)
    hint, point = gardens.objective(character, snapshot.get('day_time', 0.))
    available['gardens'] = Objective(gardens.TITLE, hint, point)
    stage = beacon.stage(character)
    available['beacon'] = Objective(beacon.TITLE, beacon.HINTS[stage], beacon.DOCK if stage>=3 else beacon.ORGAN)
    if stage == beacon.DONE:
        if bearer:
            unopened = (item for item in snapshot['items'] if item['kind']=='chest' and item['id'] not in snapshot['opened'])
            nearest = min(unopened, key=lambda item: (item['x']-bearer['x'])**2+(item['z']-bearer['z'])**2, default=None)
            hint = 'Volg het gouden licht naar de dichtstbijzijnde ongeopende kist.' if nearest else 'Alle schatkisten zijn gevonden.'
            available['pilot_light'] = Objective('Ises loodslicht', hint, destination(nearest) if nearest else None)
    current = crossing.stage(character)
    available['crossing'] = Objective(crossing.TITLE, crossing.instructions(character), crossing.point(current))
    available.update(WAYPOINTS)
    if snapshot.get('archive',{}).get('started'):
        available['waypoint:archive'] = Objective(ARCHIVE['name'],'Follow the compass to the eastern entrance.',ARCHIVE_ENTRY)
    if has_glider(character):
        for course in COURSES.values():
            available['sky:'+course.key]=Objective(course.title,'Follow the compass to the launch platform.',course.launch)
    else:
        available['sky:orin']=Objective('Silkwing Glider','Speak with Ruben about his wing.',witnesses['orin'])

    essence = character['inventory']['essence']
    if character['side_done']:
        return available
    if not character['side_active']:
        taro = Objective('A Small Kindness', 'Vraag Naoufal naar de verdwenen stemmen.', witnesses['taro'])
    elif essence < 5:
        taro = Objective('A Small Kindness', f'Verzamel essentie door geesten te bevrijden ({essence}/5).')
    else:
        taro = Objective('A Small Kindness', 'Breng vijf eenheden essentie naar Naoufal.', witnesses['taro'])
    available['taro'] = taro
    return available


def archive_objective(snapshot, character):
    archive = snapshot.get('archive', {})
    if not archive.get('started'):
        sena=next(npc for npc in crossing.cast(character) if npc['id']=='sena')
        return Objective(ARCHIVE['name'],'Speak with Keeper Reijer about the bells.',destination(sena))
    if archive.get('completed'):
        if can_wear_mantle(character):
            return Objective(ARCHIVE['name'],'The lost names have been restored.')
        return Objective('The restored records','Read the records to claim your reward.',ARCHIVE_CACHE)
    if 'archive' not in character['discovered']:
        return Objective(ARCHIVE['name'],'Open the atlas and travel to the Archive.',ARCHIVE_ENTRY)
    bells=archive['bells']
    for bell in ARCHIVE_BELLS:
        if bell['id'] not in bells:
            return Objective(bell['name'],f'Wake the three bells ({len(bells)}/3).',destination(bell))
    keeper=next((enemy for enemy in snapshot['enemies'] if enemy['id']==KEEPER_ID),None)
    return Objective('The Bellkeeper','Dodge each opening attack, then strike.',
                     destination(keeper) if keeper else ARCHIVE_ARENA)


def bearing_offset(yaw, dx, dz):
    """Signed degrees to a point, positive toward screen right."""
    return (degrees(yaw - atan2(dx, dz)) + 180) % 360 - 180
