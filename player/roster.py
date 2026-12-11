"""Four persistent character slots, with migration of the original single save."""
import copy,json
from player import progression
MAX_CHARACTERS=4

def remember(roster,profile):
    progression.validate_profile(profile)
    for index,old in enumerate(roster):
        if old['uid']==profile['uid']:
            if old['element']!=profile['element']:raise ValueError('A character cannot change elements.')
            roster[index]=copy.deepcopy(profile);return
    if len(roster)>=MAX_CHARACTERS:raise ValueError('All four character slots are occupied.')
    roster.append(copy.deepcopy(profile))

def load_roster_state(active=None):
    path=progression.SAVE_DIR/'characters.json';roster=[]
    active_uid=None
    if path.exists():
        try:
            data=json.loads(path.read_text())
            if data.get('version')!=1 or not isinstance(data.get('characters'),list):raise ValueError()
            active_uid=data.get('active_uid')
            for profile in data['characters']:
                if any(p['uid']==profile.get('uid') for p in roster):raise ValueError()
                remember(roster,profile)
        except (ValueError,TypeError,KeyError,AttributeError) as e:
            raise ValueError('Character roster is damaged. Back up saves/characters.json before replacing it.') from e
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
    progression.save_json(progression.SAVE_DIR/'characters.json',{'version':1,'active_uid':active['uid'] if active else None,'characters':checked})
