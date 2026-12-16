"""One personal inventory follows a character between solo play and co-op."""
import copy
from player.progression import validate_profile
from world import beacon, crossing, lanterns, tidesong, starfall, gardens
from world.moonwake import remember_solo_flight


def revision(c):
    value = c.get('revision',0)
    return value if type(value) is int and 0 <= value < 2**53 else 0


def record_change(profile, previous):
    """Advance the counter once per changed snapshot, never on a read."""
    if previous and previous != profile:
        profile['revision'] = max(revision(profile),revision(previous))+1


def progression(c):
    # Legacy saves have no counter. Earned XP and total skill points never decrease.
    return (c['level'],c['xp'],sum(c['skills'].values())+c['points'],
            sum(c['skills'].values()),revision(c))


def reconcile(known, incoming):
    if known is None:
        return validate_profile(incoming)
    if incoming.get('element') != known['element']:
        raise ValueError('Een personage kan niet van element wisselen.')
    try:
        local = validate_profile(copy.deepcopy(incoming))
    except (ValueError,TypeError,KeyError):
        return copy.deepcopy(known)
    # Copy consumables as a single transaction. Taking individual maxima would
    # refund spent ingredients and let players repeat trades by reconnecting.
    newer, other = (local,known) if progression(local)>progression(known) else (known,local)
    result = copy.deepcopy(newer)
    remember_solo_flight(result,other)
    tidesong.merge(result,other)
    crossing.merge_checkpoint(result,other)
    lanterns.merge_checkpoint(result,other)
    legacy = other is local and not revision(known)
    if gardens.stage(other)>gardens.stage(result) or (legacy and other.get('sluices',0)!=result.get('sluices',0)):
        gardens.merge(result,other)
    if (starfall.stage(result)<starfall.DONE and
            (starfall.stage(other)>starfall.stage(result) or
             legacy and starfall.stage(other)==starfall.stage(result)
             and other.get('star_dials',2)!=result.get('star_dials',2))):
        result['star_post'] = starfall.stage(other)
        result['star_dials'] = other.get('star_dials',2)
    if beacon.stage(other)>beacon.stage(result):
        result['mistbaken'] = beacon.stage(other)
    for key in ('discovered','lore'):
        result[key] = list(dict.fromkeys(result[key]+other[key]))
    for course, milliseconds in other.get('sky_records',{}).items():
        records = result.setdefault('sky_records',{})
        records[course] = min(records.get(course,milliseconds), milliseconds)
    if other.get('side_done'):
        result.update(side_done=True,side_active=False)
    for key in ('trim','haircut','lio_resting','archive_mantle'):
        if key in local:
            result[key] = local[key]
    return validate_profile(result)
