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
# Dodging inside a danger area during its last PERFECT_WINDOW seconds opens a counter.
# 0.32 s (was 0.23) leaves room for reaction time and a 20 Hz snapshot in co-op.
PERFECT_WINDOW = .32
DODGE_BUFFER_SECONDS = .18
BURN_SECONDS = 3.
# Each element dodges differently: air glides furthest and recovers fastest,
# earth rolls short but braces behind a brief stone guard.
DODGE = {
    'fire': {'dash': .23, 'cooldown': .75},
    'water': {'dash': .25, 'cooldown': .75},
    'earth': {'dash': .18, 'cooldown': .85},
    'air': {'dash': .30, 'cooldown': .60},
}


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


def danger_shapes(enemy):
    """Every area an enemy's current windup will hit, in one shape vocabulary.

    Damage, the perfect-dodge check and the ground warnings all read this, so
    what the player sees is exactly what can hurt them.
    """
    if enemy['hp']<=0 or enemy['state']!='windup':
        return []
    if enemy['id']==KEEPER_ID or enemy.get('shaped'):
        return list(enemy['hazards'])
    shapes=[{'shape':'circle','x':enemy['attack_x'],'z':enemy['attack_z'],'r':impact_radius(enemy)}]
    shapes+=[{'shape':'circle','x':h['x'],'z':h['z'],'r':h['r']} for h in enemy.get('hazards',())]
    if enemy['kind'] in ('boss','final') and enemy['phase']==2:
        shapes.append({'shape':'ring','x':enemy['x'],'z':enemy['z'],'r':NOVA_OUTER_RADIUS,'inner':NOVA_INNER_RADIUS})
    return shapes


def windup_progress(enemy):
    total=enemy.get('windup') if (enemy['id']==KEEPER_ID or enemy.get('shaped')) else windup_duration(enemy)
    return max(0.,min(1.,1.-enemy['timer']/max(.01,total or 1.)))


def in_perfect_window(enemy):
    return enemy['hp']>0 and enemy['state']=='windup' and 0.<enemy['timer']<=PERFECT_WINDOW


def imminent_hit(enemy, player):
    if enemy.get('frozen', 0.) > 0 or not in_perfect_window(enemy):
        return False
    x,z=player['x'],player['z']
    if enemy['id']==KEEPER_ID and math.dist((x,z),ARCHIVE_ARENA)>=24.:
        return False
    return any(inside_hazard(x,z,h) for h in danger_shapes(enemy))
