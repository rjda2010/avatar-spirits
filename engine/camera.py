"""Third-person orbit camera with screen-relative movement and a collision boom."""
import math
import numpy as np
from world.terrain import height, floor_height, props_in_bounds, ARCHIVE_COLUMNS, GARDEN_COLUMNS, GARDEN_SOLIDS
from world.gardens import MARKET

# How far the lens may rise over a boulder or hill before it pulls in instead.
MAX_LIFT = 3.2


def normalize(v):
    return v / max(np.linalg.norm(v), 1e-6)


def perspective(fov, aspect, near=.12, far=550.):
    f = 1 / math.tan(fov / 2)
    m = np.zeros((4, 4), dtype='f4')
    m[0, 0], m[1, 1] = f / aspect, f
    m[2, 2], m[2, 3] = (far + near) / (near - far), 2 * far * near / (near - far)
    m[3, 2] = -1
    return m


def look_at(eye, target):
    f = normalize(np.array(target) - eye)
    s = normalize(np.cross(f, [0, 1, 0]))
    u = np.cross(s, f)
    m = np.eye(4, dtype='f4')
    m[0, :3], m[1, :3], m[2, :3] = s, u, -f
    m[:3, 3] = -m[:3, :3] @ eye
    return m


class PortraitCamera:
    """A separate lens leaves the player's orbit intact when a scene cuts back."""
    portrait=True

    def __init__(self, x, y, z, yaw, aspect, t, *, speaker=None, subject='person', preview=False):
        self.speaker=speaker
        self.actor_yaw=yaw
        self.hide_viewer=not preview
        relic=subject in ('relic','bell')
        reach=3.22 if subject=='bell' else (2.55 if relic else 3.03)
        focus_y={'bell':1.84,'relic':.79}.get(subject,2.44)
        base=np.array((x,y+focus_y,z),dtype=float)
        front=np.array((math.sin(yaw),0.,math.cos(yaw)))
        side=np.array((-front[2],0.,front[0]))
        if preview:reach=3.25
        rise=.98 if relic else (.38 if preview else .45)
        lift=np.array((0.,rise,0.))
        sway=math.sin(t*.38)*.038
        # Choose a clear side of the actor when a pillar is behind the lens.
        candidates=(base+front*reach+side*(n+sway)+lift for n in (.74,-.74,.04))
        self.eye=max(candidates,key=lambda eye:obstruction_fraction(base,eye))
        forward=normalize(base-self.eye)
        right=normalize(np.cross(forward,[0,1,0]))
        self.target=base-right*.73 if preview else base
        self.distance=float(np.linalg.norm(base-self.eye))
        self.vp=perspective(math.radians(38.5 if not preview else 42.),aspect) @ look_at(self.eye,self.target)


def segment_box(start, delta, low, high):
    """First intersection of a segment and an expanded solid box, or None."""
    enter, leave = 0., 1.
    for axis in range(3):
        if abs(delta[axis]) < 1e-8:
            if not low[axis] <= start[axis] <= high[axis]:
                return None
            continue
        a = (low[axis] - start[axis]) / delta[axis]
        b = (high[axis] - start[axis]) / delta[axis]
        enter, leave = max(enter, min(a, b)), min(leave, max(a, b))
        if enter > leave:
            return None
    return enter


def ground_lift(start, end, padding=.35, samples=24):
    """How far the far end of the boom must rise to pass over hills and boulders.

    Raising the end by L raises a point at fraction t by L*t, so each low sample
    asks for deficit/t. Lifting over a low rock keeps the view instead of
    slamming the lens into the back of the character.
    """
    delta = end - start
    lift = 0.
    for i in range(1, samples + 1):
        t = i / samples
        deficit = (floor_height(start[0]+delta[0]*t,start[2]+delta[2]*t)
                   + padding - (start[1]+delta[1]*t))
        if deficit > 0:
            lift = max(lift, deficit / t)
    return lift


def obstruction_fraction(start, end):
    """Sweep a padded camera through terrain, trunks, rocks, and village walls."""
    delta = end - start
    fraction = 1.
    padding = .24
    for i in range(1, 41):
        t = i / 40
        if start[1]+delta[1]*t < floor_height(start[0]+delta[0]*t,start[2]+delta[2]*t)+padding:
            fraction = max(0., (i - 1) / 40)
            break
    for kind, x, z, scale, _ in props_in_bounds(start[0],start[2],end[0],end[2]):
        if kind not in ('tree', 'maple'):
            continue  # Boulders are tested against their real surface above.
        radius = .36 * scale + padding
        if x + radius < min(start[0], end[0]) or x - radius > max(start[0], end[0]):
            continue
        if z + radius < min(start[2], end[2]) or z - radius > max(start[2], end[2]):
            continue
        base = height(x, z)
        top = base + 4.6 * scale
        hit = segment_box(start, delta, (x-radius, base-padding, z-radius),
                          (x+radius, top+padding, z+radius))
        if hit is not None:
            fraction = min(fraction, hit)
    for x, z in [(-12, 15), (12, 23), (-13, 29)]:
        base = height(x, z)
        boxes = [((x-3-padding, base-padding, z-2.7-padding),
                  (x+3+padding, base+3.5+padding, z+2.7+padding)),
                 ((x-3.9-padding, base+3.5-padding, z-3.5-padding),
                  (x+3.9+padding, base+4.8+padding, z+3.5+padding))]
        for low, high in boxes:
            hit = segment_box(start, delta, low, high)
            if hit is not None:
                fraction = min(fraction, hit)
    # Canvas extends beyond the counters. The boom may pass underneath it.
    for x,z in MARKET:
        if max(start[0],end[0])<x-2.7 or min(start[0],end[0])>x+2.7:
            continue
        base = height(x,z)
        hit = segment_box(start,delta,(x-2.63,base+3.57,z-1.94),(x+2.63,base+4.9,z+1.94))
        if hit is not None:
            fraction = min(fraction,hit)
    for x,z,width,depth,tall in GARDEN_SOLIDS:
        if x+width+padding<min(start[0],end[0]) or x-width-padding>max(start[0],end[0]):
            continue
        base=height(x,z)
        hit=segment_box(start,delta,(x-width-padding,base-padding,z-depth-padding),
                        (x+width+padding,base+tall+padding,z+depth+padding))
        if hit is not None:
            fraction=min(fraction,hit)
    for x,z,width,tall in (*ARCHIVE_COLUMNS, *GARDEN_COLUMNS):
        radius=width+.15+padding
        if x+radius<min(start[0],end[0]) or x-radius>max(start[0],end[0]):
            continue
        if z+radius<min(start[2],end[2]) or z-radius>max(start[2],end[2]):
            continue
        base=height(x,z)
        hit=segment_box(start,delta,(x-radius,base-padding,z-radius),(x+radius,base+tall+.62,z+radius))
        if hit is not None:
            fraction=min(fraction,hit)
    return fraction


class Camera:
    MIN_PITCH = math.radians(-55)
    MAX_PITCH = 1.10
    KEY_YAW_SPEED = math.radians(120)
    KEY_PITCH_SPEED = math.radians(70)

    def __init__(self):
        self.yaw, self.pitch, self.distance = math.pi, .34, 9.5
        self.target = np.array([0., 1., 2.])
        self.eye = np.array([0., 6., 12.])
        self.vp = np.eye(4, dtype='f4')
        self.shake = 0.
        self.impact_at = -1.
        self.impact_strength = 0.
        self.motion = True
        self.lead = 0.
        self.boom_distance = self.distance
        self.clear_distance = self.distance
        self.lift = 0.

    def orbit(self, dx, dy, sensitivity):
        # Looking along +Z, screen-right is -X (cross(forward, world-up)).
        self.yaw = (self.yaw - dx * sensitivity) % math.tau
        self.pitch = max(self.MIN_PITCH, min(self.MAX_PITCH, self.pitch + dy * sensitivity))

    def orbit_keys(self, right, down, dt):
        self.orbit(right * self.KEY_YAW_SPEED, down * self.KEY_PITCH_SPEED, dt)

    def zoom(self, steps):
        self.distance = max(4., min(22., self.distance - steps * .8))

    def movement_axes(self, forward, right):
        sn, cs = math.sin(self.yaw), math.cos(self.yaw)
        x, z = sn * forward - cs * right, cs * forward + sn * right
        length = max(1., math.hypot(x, z))
        return x / length, z / length

    def reset(self, p):
        self.target = np.array([p['x'], p['y'] + 1.8, p['z']], dtype=float)
        self.yaw, self.pitch, self.distance = 0., .24, 8.8
        self.boom_distance = self.clear_distance = self.distance
        self.lift = 0.
        self.shake = 0.
        self.impact_at = -1.
        self.impact_strength = 0.
        self.lead = 0.

    def update(self, p, dt, aspect, time):
        dt = max(0., dt)
        goal = np.array([p['x'], p['y'] + 1.8, p['z']])
        speed = 1. if p.get('gliding') else .65 if p.get('sprinting') and p.get('moving') else 0.
        self.lead += (speed - self.lead) * (1. - math.exp(-5. * dt))
        if self.motion:
            goal[0] += math.sin(p.get('yaw', self.yaw)) * self.lead
            goal[2] += math.cos(p.get('yaw', self.yaw)) * self.lead
        # Snap after teleport/fast travel; do not fly across the whole world.
        if np.linalg.norm(goal - self.target) > 12:
            self.target = goal
        else:
            self.target += (goal - self.target) * (1 - math.exp(-18 * dt))
        self.boom_distance += (self.distance - self.boom_distance) * (1 - math.exp(-10 * dt))
        direction = np.array([-math.sin(self.yaw) * math.cos(self.pitch),
                              math.sin(self.pitch),
                              -math.cos(self.yaw) * math.cos(self.pitch)])
        end = self.target + direction * self.boom_distance
        # Rise over low boulders and bumps first; only pull in for what is left.
        wanted = ground_lift(self.target, end)
        wanted = wanted if wanted <= MAX_LIFT else 0.
        if wanted > self.lift:
            self.lift = wanted
        else:
            self.lift += (wanted - self.lift) * (1 - math.exp(-5 * dt))
        lifted = direction * self.boom_distance + np.array([0., self.lift, 0.])
        boom = float(np.linalg.norm(lifted))
        direction = lifted / max(boom, 1e-6)
        end = self.target + lifted
        fraction = obstruction_fraction(self.target, end)
        safe = boom if fraction == 1. else max(.35, boom * fraction - .08)
        if safe < self.clear_distance:
            self.clear_distance = safe  # Pull in immediately before hitting a wall.
        else:
            self.clear_distance += (safe - self.clear_distance) * (1 - math.exp(-7 * dt))
        eye = self.target + direction * self.clear_distance
        self.shake = max(0, self.shake - dt * 1.8)
        if self.motion:
            eye[0] += math.sin(time * 84) * self.shake * .07
            eye[1] += math.cos(time * 71) * self.shake * .05
        self.eye = eye
        # A short lens push on a confirmed heavy hit, then ease back towards the sprint FOV.
        pulse = max(0., 1.-(time-self.impact_at)/.19)**2 * self.impact_strength
        fov = 61. + (5. * self.lead - 1.65 * pulse if self.motion else 0.)
        self.vp = perspective(math.radians(fov), aspect) @ look_at(eye, self.target)

    def project(self, x, y, z, w, h):
        p = self.vp @ np.array([x, y, z, 1])
        if p[3] <= .1:
            return None
        q = p[:3] / p[3]
        if abs(q[0]) > 1.2 or abs(q[1]) > 1.2:
            return None
        return ((q[0] + 1) * w / 2, (1 - q[1]) * h / 2)
