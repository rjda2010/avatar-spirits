"""Level 50 progression, permanent element, and three skill branches."""
import json, math, uuid
from config import DATA_ROOT, ELEMENTS, DEFAULT_CONTROLS, HAIRCUTS, WORLD_LIMIT, ROBE_STYLES
from player import storage
from world.terrain import ARCHIVE_BELLS
from world.rewards import ITEM_LIMIT, POINT_LIMIT
from world.flight import valid_records
from world.moonwake import valid_best
from world.crossing import valid as valid_crossing
from world import beacon, starfall, gardens
from world.lanterns import valid as valid_lantern_progress
SAVE_DIR=DATA_ROOT/'saves'
BRANCHES = {'offense':('Focused strike','Flowing combo','Master of force'), 'defense':('Deep reserves','Spirit ward','Unbroken resolve'), 'mobility':('Light feet','Second wind','Boundless path')}

def needed(level): return 80+level*45

def new_character(name,element):
    if element not in ELEMENTS: raise ValueError('Choose one of the four elements.')
    return {'uid':uuid.uuid4().hex,'name':name.strip()[:18] or 'Wayfarer','element':element,'level':1,'xp':0,'points':0,'skills':{b:0 for b in BRANCHES},'inventory':{'essence':0,'tonic':3,'relic':0},'discovered':['haven'],'lore':[],'side_done':False,'side_active':False,'trim':0}

def award(p,amount):
    p['xp']+=max(0,int(amount))
    leveled=False
    while p['level']<50 and p['xp']>=needed(p['level']):
        p['xp']-=needed(p['level']);p['level']+=1;p['points']=min(POINT_LIMIT,p['points']+1);leveled=True
    if p['level']==50:p['xp']=min(p['xp'],needed(50))
    return leveled

def max_hp(p): return 100+(p['level']-1)*7+p['skills']['defense']*18

def validate_world(world):
    """Validate fields consumed by Simulation, including pre-Archive saves."""
    if not isinstance(world, dict) or not any(k in world for k in ('quest','opened','dead','archive')):
        raise ValueError('Incomplete world')
    day = world.get('day_time', 0)
    if type(day) not in (int, float) or not math.isfinite(day):
        raise ValueError('Invalid day time')
    quest = world.get('quest', {})
    archive = world.get('archive', {})
    for section, flags in ((quest, ('started', 'finished')), (archive, ('started', 'completed'))):
        if not isinstance(section, dict) or any(type(section.get(f, False)) is not bool for f in flags):
            raise ValueError('Invalid story checkpoint')
    if 'ending' in quest and not isinstance(quest['ending'], str):
        raise ValueError('Invalid story ending')
    seals = quest.get('seals', [])
    bells = archive.get('bells', [])
    for ids in (seals, bells, world.get('opened', []), world.get('dead', [])):
        if not isinstance(ids, list) or not all(isinstance(item, str) for item in ids):
            raise ValueError('Invalid world objects')
    if len(seals) != len(set(seals)) or set(seals) - {'grove', 'frost', 'ember'}:
        raise ValueError('Invalid seals')
    if len(bells) != len(set(bells)) or set(bells) - {bell['id'] for bell in ARCHIVE_BELLS}:
        raise ValueError('Invalid archive bells')
    if (bells and not archive.get('started')) or (archive.get('completed') and len(bells) != len(ARCHIVE_BELLS)):
        raise ValueError('Invalid Archive checkpoint')
    return world


def save_json(path, data):
    validator = {'character.json':validate_profile, 'world.json':validate_world}.get(path.name)
    storage.write(path, data, validator)


def load_world(notify=None):
    return storage.load(SAVE_DIR/'world.json', validate_world, 'Wereld', notify)


def save_world(world):
    save_json(SAVE_DIR/'world.json', world)


def load_profile(notify=None):
    # The roster normally holds a more recent copy than character.json.bak.
    from player.roster import load_roster_state
    return storage.load(SAVE_DIR/'character.json', validate_profile, 'Personage', notify,
                        alternate=lambda: load_roster_state()[1])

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
    current = {'volume':.4, 'sensitivity':.005, 'quality':'high', 'fullscreen':False,
               'camera_motion':True, 'control_hints':True, 'cycle_light':True, 'weather':True,
               'difficulty':'normal', 'lessons':{}, 'resolution':[1280,800], 'shake':'subtle'}
    try:
        values = json.loads((SAVE_DIR/'settings.json').read_text(encoding='utf-8'))
    except (OSError,ValueError,RecursionError):
        values = {}
    if isinstance(values, dict):
        for key, value in values.items():
            if isinstance(current.get(key), bool) and type(value) is not bool:
                continue
            current[key] = value
    resolution=current['resolution']
    if not (isinstance(resolution,list) and len(resolution)==2 and
            all(type(value) is int and 320<=value<=8192 for value in resolution)):
        current['resolution']=[1280,800]
    if current['shake'] not in ('off','subtle','full'):
        current['shake']='subtle'
    if current['difficulty'] not in ('story','normal','expert'):
        current['difficulty'] = 'normal'
    if current['quality'] not in ('ultra','high','medium','low','minimal'):
        current['quality'] = 'high'
    for key, lo, hi, default in [('volume',0,1,.4),('sensitivity',.0001,.1,.005)]:
        value = current[key]
        if type(value) not in (int,float) or not lo <= value <= hi:
            current[key] = default
    steps = current['lessons']
    current['lessons'] = {uid:step for uid,step in steps.items()
                          if len(uid)==32 and type(step) is int and step>=0} if isinstance(steps,dict) else {}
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
 'fire':{'offense':('Innerlijk vuur','Bliksempad','Drakenadem'),'defense':('Warm hart','Gloedwacht','Onblusbaar'),'mobility':('Dansende vlam','Vuurloop','Zonnestap')},
 'water':{'offense':('Maansikkel','Helende regen','Oceaanwoede'),'defense':('Stil water','IJsmantel','Eeuwig getij'),'mobility':('Vloeiende stap','Stroomversnelling','Maanpad')},
 'earth':{'offense':('Bergvuist','Metaalkunst','Aardkracht'),'defense':('Vaste voet','Jadewachter','Levende berg'),'mobility':('Aardgevoel','Steenstap','Padvinder')},
 'air':{'offense':('Opstijgende wind','Hemelstorm','Oog van de storm'),'defense':('Stille geest','Windmantel','Onaantastbaar'),'mobility':('Vederlicht','Wolkenloper','Vrije hemel')},
}

def validate_profile(profile):
    """Reject damaged data at the file/network boundary, before it enters a tick."""
    required=('uid','name','element','level','xp','points','skills','inventory','discovered','lore')
    if not isinstance(profile,dict) or any(k not in profile for k in required):raise ValueError('Incomplete character save')
    if not isinstance(profile['uid'],str) or len(profile['uid'])!=32 or any(c not in '0123456789abcdef' for c in profile['uid']):raise ValueError('Invalid character identity')
    if not isinstance(profile['element'],str) or profile['element'] not in ELEMENTS or not isinstance(profile['name'],str):raise ValueError('Invalid character class or name')
    for flag in ('side_done','side_active','archive_mantle'):
        if flag in profile and type(profile[flag]) is not bool:raise ValueError('Invalid character state')
    profile.setdefault('side_done',False)
    profile.setdefault('side_active',False)
    profile.setdefault('trim',0)
    for k,lo,hi in [('level',1,50),('xp',0,100000000),('points',0,POINT_LIMIT)]:
        if type(profile[k]) is not int or not lo<=profile[k]<=hi:raise ValueError('Invalid character progression')
    if not isinstance(profile['skills'],dict) or any(type(profile['skills'].get(b)) is not int or not 0<=profile['skills'][b]<=3 for b in BRANCHES):raise ValueError('Invalid skill tree')
    if not isinstance(profile['inventory'],dict) or any(type(profile['inventory'].get(k)) is not int or not 0<=profile['inventory'][k]<=ITEM_LIMIT for k in ('tonic','essence','relic')):raise ValueError('Invalid inventory')
    if any(not isinstance(profile[k],list) or not all(isinstance(v,str) for v in profile[k]) for k in ('discovered','lore')):raise ValueError('Invalid discovery journal')
    milestones=profile.get('milestones',[])
    if not isinstance(milestones,list) or len(milestones)>64 or not all(isinstance(v,str) and len(v)<=32 for v in milestones):raise ValueError('Invalid milestones')
    if not valid_records(profile.get('sky_records',{})):raise ValueError('Invalid Sky Trails records')
    if not valid_best(profile.get('moonwake_best',0)):raise ValueError('Invalid Moonwake record')
    if 'crossing' in profile and not valid_crossing(profile['crossing']):raise ValueError('Invalid ferry journal')
    if not gardens.valid(profile):raise ValueError('Invalid water garden checkpoint')
    if not starfall.valid(profile):raise ValueError('Invalid star post checkpoint')
    if not beacon.valid(beacon.stage(profile)):raise ValueError('Invalid beacon checkpoint')
    if not valid_lantern_progress(profile.get('lantern_trail',0)):raise ValueError('Invalid lantern trail')
    if type(profile.get('trim',0)) is not int or profile.get('trim',0) not in range(len(ROBE_STYLES)):
        profile['trim'] = 0
    if 'haircut' in profile and profile['haircut'] not in tuple(HAIRCUTS):raise ValueError('Invalid hairstyle')
    return profile
