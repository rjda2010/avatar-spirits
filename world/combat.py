"""Combat targeting and the danger zones used by a last-moment dodge."""
import math
from dataclasses import dataclass

from world.archive import KEEPER_ID, inside_hazard
from world.terrain import ARCHIVE_ARENA

@dataclass(frozen=True)
class Difficulty:
    damage: float
    warning: float
    recovery: float


DIFFICULTIES = {
    'story': Difficulty(.6, 1.32, 1.24),
    'normal': Difficulty(1., 1., 1.),
    'expert': Difficulty(1.38, .82, .78),
}

NOVA_INNER_RADIUS = 8.
NOVA_OUTER_RADIUS = 13.
LIGHT_BUFFER_SECONDS = .15
COMBO_WINDOW = 1.3


def combo_stage(player, now):
    return player['combo'] if now - player['last_attack'] < COMBO_WINDOW else 0


def windup_duration(enemy, warning=None):
    base = 1.15 if enemy['kind'] in ('boss','final') else .8
    return enemy.get('windup',base) if warning is None else base*warning


def can_focus(enemy, player, seals, reach):
    return (enemy['hp']>0 and (enemy['id']!='rift' or len(seals)>=3)
            and math.hypot(enemy['x']-player['x'],enemy['z']-player['z'])<=reach)


def choose_focus(enemies, player, yaw, seals):
    def priority(enemy):
        x,z=enemy['x']-player['x'],enemy['z']-player['z']
        delta=(math.atan2(x,z)-yaw+math.pi)%math.tau-math.pi
        return math.hypot(x,z)+abs(delta)*7.
    return min((e for e in enemies if can_focus(e,player,seals,35.)),key=priority,default=None)


def impact_radius(enemy):
    return 6.5 if enemy['kind'] in ('boss','final') else (3. if enemy['kind']=='wisp' else 2.8)


def imminent_hit(enemy, player):
    if enemy['hp']<=0 or enemy.get('frozen', 0.) > 0 or enemy['state']!='windup' or not 0.<enemy['timer']<=.23:
        return False
    x,z=player['x'],player['z']
    if enemy['id']==KEEPER_ID:
        return (math.dist((x,z),ARCHIVE_ARENA)<24.
                and any(inside_hazard(x,z,h) for h in enemy['hazards']))
    if math.hypot(x-enemy['attack_x'],z-enemy['attack_z'])<impact_radius(enemy):
        return True
    if any(math.hypot(x-h['x'],z-h['z'])<h['r'] for h in enemy['hazards']):
        return True
    return (enemy['kind'] in ('boss','final') and enemy['phase']==2
            and NOVA_INNER_RADIUS < math.hypot(enemy['x']-x,enemy['z']-z) < NOVA_OUTER_RADIUS)
