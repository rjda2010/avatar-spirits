"""Level 50 progression, permanent element, and three skill branches."""
import json, os, tempfile, uuid
from config import ROOT, ELEMENTS, DEFAULT_CONTROLS, HAIRCUTS, WORLD_LIMIT
from world.flight import valid_records
from world.moonwake import valid_best
from world.crossing import valid as valid_crossing
from world import beacon
from world.lanterns import valid as valid_lantern_progress
SAVE_DIR=ROOT/'saves'
BRANCHES = {'offense':('Focused strike','Flowing combo','Master of force'), 'defense':('Deep reserves','Spirit ward','Unbroken resolve'), 'mobility':('Light feet','Second wind','Boundless path')}

def needed(level): return 80+level*45

def new_character(name,element):
    if element not in ELEMENTS: raise ValueError('Choose one of the four elements.')
    return {'uid':uuid.uuid4().hex,'name':name.strip()[:18] or 'Wayfarer','element':element,'level':1,'xp':0,'points':0,'skills':{b:0 for b in BRANCHES},'inventory':{'essence':0,'tonic':3,'relic':0},'discovered':['haven'],'lore':[],'side_done':False,'side_active':False,'trim':0}

def award(p,amount):
    p['xp']+=max(0,int(amount))
    leveled=False
    while p['level']<50 and p['xp']>=needed(p['level']):
        p['xp']-=needed(p['level']);p['level']+=1;p['points']+=1;leveled=True
    if p['level']==50:p['xp']=min(p['xp'],needed(50))
    return leveled

def max_hp(p): return 100+(p['level']-1)*7+p['skills']['defense']*18

def save_json(path,data):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(data, indent=2)
    temp = tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent,
                                       prefix=path.stem+'-', suffix='.tmp', delete=False)
    try:
        with temp:
            temp.write(data)
        os.replace(temp.name, path)
    finally:
        if os.path.exists(temp.name):
            os.unlink(temp.name)


def load_profile():
    path=SAVE_DIR/'character.json'
    if not path.exists():return None
    try:
        p=json.loads(path.read_text())
        if p['element'] not in ELEMENTS or len(p['uid'])!=32:raise ValueError('Invalid character')
        p.setdefault('side_active',False);p.setdefault('trim',0)
        return validate_profile(p)
    except (ValueError,KeyError,TypeError) as e:
        raise ValueError('Character save is damaged. Back up saves/character.json before creating a new character.') from e

def save_profile(p):save_json(SAVE_DIR/'character.json',p)

def bind_key(controls, action, key):
    """Swap an occupied key so every action stays reachable."""
    for other, assigned in controls.items():
        if assigned == key:
            controls[other] = controls[action]
            break
    controls[action] = key


RESOLUTIONS=((1024,640),(1280,800),(1440,900),(1600,900),(1920,1080))


def settings():
    current={'volume':.4,'sensitivity':.005,'quality':'high','fullscreen':False,'resolution':[1280,800],'shake':'subtle'}
    try:current.update(json.loads((SAVE_DIR/'settings.json').read_text()))
    except (OSError,ValueError):pass
    if current.get('shake') not in ('off','subtle','full'):current['shake']='subtle'
    if not isinstance(current.get('fullscreen'),bool):current['fullscreen']=False
    res=current.get('resolution')
    if not (isinstance(res,list) and len(res)==2 and all(type(v) is int and 640<=v<=7680 for v in res)):
        current['resolution']=[1280,800]
    saved=current.get('controls',{})
    controls=DEFAULT_CONTROLS.copy()
    if isinstance(saved,dict):
        for action,key in saved.items():
            if action in controls and isinstance(key,str) and key:
                bind_key(controls,action,key)
    current['controls']=controls
    saved_pins = current.get('map_pins')
    current['map_pins'] = {
        uid: point for uid, point in saved_pins.items()
        if isinstance(point, list) and len(point) == 2
        and all(type(value) is int and abs(value) <= WORLD_LIMIT for value in point)
    } if isinstance(saved_pins, dict) else {}
    return current

ELEMENT_BRANCHES = {
 'fire':{'offense':('Inner flame','Lightning path','Dragon’s breath'),'defense':('Warm heart','Ember guard','Unquenchable'),'mobility':('Dancing flame','Burning momentum','Sunstep')},
 'water':{'offense':('Moonlit edge','Healing rain','Ocean’s fury'),'defense':('Still waters','Ice mantle','Endless tide'),'mobility':('Flowing step','River current','Moon’s passage')},
 'earth':{'offense':('Mountain fist','Metalbending','Tectonic force'),'defense':('Rooted stance','Jade guardian','Living mountain'),'mobility':('Ground sense','Stone stride','Pathmaker')},
 'air':{'offense':('Rising gale','Sky tempest','Eye of the storm'),'defense':('Quiet mind','Wind mantle','Untouchable'),'mobility':('Featherstep','Cloudwalker','Unbound sky')},
}

def validate_profile(profile):
    """Reject damaged data at the file/network boundary, before it enters a tick."""
    required=('uid','name','element','level','xp','points','skills','inventory','discovered','lore')
    if not isinstance(profile,dict) or any(k not in profile for k in required):raise ValueError('Incomplete character save')
    if not isinstance(profile['uid'],str) or len(profile['uid'])!=32 or any(c not in '0123456789abcdef' for c in profile['uid']):raise ValueError('Invalid character identity')
    if profile['element'] not in ELEMENTS or not isinstance(profile['name'],str):raise ValueError('Invalid character class or name')
    for k,lo,hi in [('level',1,50),('xp',0,100000000),('points',0,10000)]:
        if type(profile[k]) is not int or not lo<=profile[k]<=hi:raise ValueError('Invalid character progression')
    if not isinstance(profile['skills'],dict) or any(type(profile['skills'].get(b)) is not int or not 0<=profile['skills'][b]<=3 for b in BRANCHES):raise ValueError('Invalid skill tree')
    if not isinstance(profile['inventory'],dict) or any(type(profile['inventory'].get(k)) is not int or not 0<=profile['inventory'][k]<=10000000 for k in ('tonic','essence','relic')):raise ValueError('Invalid inventory')
    if any(not isinstance(profile[k],list) or not all(isinstance(v,str) for v in profile[k]) for k in ('discovered','lore')):raise ValueError('Invalid discovery journal')
    milestones=profile.get('milestones',[])
    if not isinstance(milestones,list) or len(milestones)>64 or not all(isinstance(v,str) and len(v)<=32 for v in milestones):raise ValueError('Invalid milestones')
    if not valid_records(profile.get('sky_records',{})):raise ValueError('Invalid Sky Trails records')
    if not valid_best(profile.get('moonwake_best',0)):raise ValueError('Invalid Moonwake record')
    if 'crossing' in profile and not valid_crossing(profile['crossing']):raise ValueError('Invalid ferry journal')
    if not beacon.valid(beacon.stage(profile)):raise ValueError('Invalid beacon checkpoint')
    if not valid_lantern_progress(profile.get('lantern_trail',0)):raise ValueError('Invalid lantern trail')
    if 'haircut' in profile and profile['haircut'] not in tuple(HAIRCUTS):raise ValueError('Invalid hairstyle')
    return profile
