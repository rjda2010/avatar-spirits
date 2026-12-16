"""Local navigation for hostile spirits. Only blocked pursuits pay for a path."""
import heapq
import math
from dataclasses import dataclass

from world.terrain import blocked

RADIUS = .65
MAX_VISITS = 180
NEIGHBORS = tuple((dx, dz, math.hypot(dx,dz)) for dx in (-1,0,1)
                  for dz in (-1,0,1) if dx or dz)


@dataclass
class Route:
    goal: tuple
    expires: float
    waypoints: list


def _blocked(sim, x, z):
    return blocked(x,z,RADIUS) or (bool(sim.fields) and sim.wall_at(x,z,RADIUS))


def _plan(sim, enemy, goal):
    """Bounded A* on a metre grid, centred at the actual collision point."""
    ox, oz = enemy['x'], enemy['z']
    start = (0,0)
    frontier = [(0.,0.,start)]
    parent = {start: None}
    costs = {start: 0.}
    occupied = {start: False}

    def obstructed(point):
        if point not in occupied:
            occupied[point] = _blocked(sim,ox+point[0],oz+point[1])
        return occupied[point]

    best = start
    nearest = math.dist((ox,oz), goal)
    for _ in range(MAX_VISITS):
        if not frontier:
            break
        _, cost, here = heapq.heappop(frontier)
        if cost > costs[here]:
            continue
        x, z = here
        distance = math.dist((ox+x,oz+z), goal)
        if distance < nearest:
            nearest, best = distance, here
            if nearest <= .85:
                break
        for dx, dz, length in NEIGHBORS:
            point = (x+dx,z+dz)
            total = cost+length
            if total >= costs.get(point, math.inf):
                continue
            px, pz = ox+x+dx, oz+z+dz
            if obstructed(point):
                continue
            # A walkable diagonal endpoint can still clip a corner of a house.
            if dx and dz and (obstructed((x+dx,z)) or obstructed((x,z+dz))):
                continue
            if here == start:
                # Reject a first step grazing a curved rock face; otherwise the
                # same unusable route would be generated again next frame.
                if any(_blocked(sim,ox+dx*f,oz+dz*f) for f in (.1,.25,.5,.75,.9)):
                    continue
            elif _blocked(sim,px-dx*.5,pz-dz*.5):
                continue
            parent[point] = here
            costs[point] = total
            heapq.heappush(frontier, (total+math.dist((px,pz),goal), total, point))
    steps = []
    while best != start:
        steps.append((ox+best[0], oz+best[1]))
        best = parent[best]
    return Route(goal, sim.time+(6. if steps else .55), steps)


def advance(sim, enemy, tx, tz, stride):
    """Walk directly when possible, and reuse detours until the target moves."""
    eid = enemy['id']
    goal = (tx,tz)
    route = sim.routes.get(eid)
    if route and (sim.time >= route.expires or math.dist(route.goal,goal) > 3.):
        sim.routes.pop(eid)
        route = None
    if route:
        if not route.waypoints:
            return
        tx,tz = route.waypoints[-1]
    dx, dz = tx-enemy['x'], tz-enemy['z']
    distance = math.hypot(dx,dz)
    scale = min(1., stride/max(.001,distance))
    nx, nz = enemy['x']+dx*scale, enemy['z']+dz*scale
    if _blocked(sim,nx,nz):
        # A newly raised wall may cover the spirit's original position.
        if sim.fields and sim.wall_at(enemy['x'],enemy['z']) and not blocked(nx,nz,RADIUS):
            enemy.update(x=nx, z=nz)
        else:
            sim.routes[eid] = _plan(sim, enemy, goal)
        return
    enemy.update(x=nx, z=nz, yaw=math.atan2(dx,dz))
    if route and distance <= stride:
        route.waypoints.pop()
        if not route.waypoints:
            sim.routes.pop(eid)


def approach(sim, enemy, target, distance, stride):
    tx, tz = target['x'], target['z']
    if enemy['kind']=='wing' and distance>4 and enemy['id'] not in sim.routes:
        # Bank around a moving target, then close for the actual strike.
        side = 1 if sum(map(ord,enemy['id'])) % 2 else -1
        tx += side*(target['z']-enemy['z'])*.45
        tz -= side*(target['x']-enemy['x'])*.45
    advance(sim, enemy, tx, tz, stride)


def retreat(sim, enemy, target, dt):
    """Wisps create space during recovery while continuing to face the player."""
    dx, dz = target['x']-enemy['x'], target['z']-enemy['z']
    distance = math.hypot(dx,dz)
    if not .01 < distance < 7.:
        return
    scale = dt*(1.15 if enemy['slow'] else 2.5)/distance
    x, z = enemy['x']-dx*scale, enemy['z']-dz*scale
    if not _blocked(sim,x,z):
        enemy.update(x=x, z=z, yaw=math.atan2(dx,dz))
