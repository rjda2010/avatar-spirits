"""One route for new games, old saves and shared worlds.

World milestones belong to the party. Personal quests and records follow
the hero. A later achievement in a legacy save counts when its turn arrives.
"""
from world import beacon, crossing, flight, gardens, lanterns, starfall, tidesong
from world.archive import can_wear_mantle
from world.story_text import ORDER, TITLES, TEXT, LEADS

FINALE = (-45., 166.)
INDEX = {key: i for i, key in enumerate((*ORDER, 'done'))}


def done(snapshot, character, key):
    quest = snapshot.get('quest', {})
    seals = quest.get('seals', ())
    finished = quest.get('finished', False)
    if key == 'reijer':
        return bool(quest.get('started') or seals or finished)
    if key == 'lanterns':
        return lanterns.progress(character) == lanterns.COMPLETE
    if key in ('grove', 'frost', 'ember'):
        return finished or key in seals
    if key == 'taro':
        return character.get('side_done', False)
    if key == 'crossing':
        return crossing.stage(character) == 'done'
    if key == 'beacon':
        return beacon.stage(character) == beacon.DONE
    if key == 'moonwake':
        return tidesong.stage(character) == 'done'
    if key == 'gardens':
        return gardens.stage(character) == gardens.COMPLETE
    if key == 'cave':
        return 'cave_secret' in character.get('lore', ())
    if key == 'sky':
        return flight.has_glider(character)
    if key.startswith('sky:'):
        return key[4:] in character.get('sky_records', {})
    if key == 'starfall':
        return starfall.stage(character) >= starfall.DONE
    if key == 'rift':
        return finished
    if key == 'archive':
        return snapshot.get('archive', {}).get('completed', False) and can_wear_mantle(character)
    if key == 'echo':
        return 'echo_aren' in character.get('lore', ())
    return False


def current(snapshot, character):
    return next((key for key in ORDER if not done(snapshot, character, key)), 'done')


def unlocked(snapshot, character, key):
    return INDEX.get(key, -1) <= INDEX[current(snapshot, character)]
