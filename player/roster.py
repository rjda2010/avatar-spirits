"""Four persistent character slots, with migration of the original single save."""
import copy
from player import progression, storage
MAX_CHARACTERS=4

def remember(roster,profile):
    progression.validate_profile(profile)
    for index,old in enumerate(roster):
        if old['uid']==profile['uid']:
            if old['element']!=profile['element']:raise ValueError('A character cannot change elements.')
            roster[index]=copy.deepcopy(profile);return
    if len(roster)>=MAX_CHARACTERS:raise ValueError('All four character slots are occupied.')
    roster.append(copy.deepcopy(profile))

def _validate_roster(data):
    if (not isinstance(data, dict) or type(data.get('version')) is not int or data['version']!=1
            or not isinstance(data.get('characters'),list) or len(data['characters'])>MAX_CHARACTERS):
        raise ValueError('Invalid roster')
    seen=set()
    for profile in data['characters']:
        progression.validate_profile(profile)
        if profile['uid'] in seen:raise ValueError('Duplicate character')
        seen.add(profile['uid'])
    if data.get('active_uid') is not None and data['active_uid'] not in seen:
        raise ValueError('Invalid active character')


def load_roster_state(active=None, notify=None):
    data=storage.load(progression.SAVE_DIR/'characters.json', _validate_roster, 'Personagelijst', notify)
    roster=data['characters'] if data else []
    active_uid=data.get('active_uid') if data else None
    if active:remember(roster,active)
    elif roster:
        selected=next((p for p in roster if p['uid']==active_uid),roster[0])
        active=copy.deepcopy(selected)
    return roster,active

def load_roster(active=None):
    roster,_=load_roster_state(active)
    return roster

def save_roster(roster,active):
    checked=[]
    for profile in roster:remember(checked,profile)
    if active:remember(checked,active)
    storage.write(progression.SAVE_DIR/'characters.json',
                  {'version':1,'active_uid':active['uid'] if active else None,'characters':checked},
                  _validate_roster)
