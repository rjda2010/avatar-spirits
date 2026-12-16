"""Client-side prediction for the local character's walking.

The server stays authoritative. The client tags each movement input with a
sequence number; the server echoes the last one it applied as input_seq. On
every snapshot the predictor starts from the server's position, replays the
inputs the server has not applied yet with the same walk() rules (terrain,
obstacles, step height), and hides small corrections by easing them out.
"""
import math
from collections import deque
from world.simulation import Simulation

STEP = 1 / 30
SNAP_DISTANCE = 4.5
MAX_PENDING = 45
STATE_KEYS = ('x', 'y', 'z', 'vy', 'yaw', 'dash', 'energy', 'block', 'moving', 'gait', 'anim', 'action',
              'speed', 'landing', 'jump_buffer', 'footfalls')


def predictable(p):
    """Walking only: gliding, ferry rides, Moonwake and being down follow the server."""
    return (p['hp'] > 0 and not p.get('gliding') and not p.get('sky_run') and not p.get('ferry_trip')
            and not p.get('moon_flying'))


class Predictor:
    def __init__(self):
        self.seq = 0
        self.pending = deque()
        self.state = None
        self.generation = -1
        self.offset = [0., 0., 0.]
        self.since_send = 0.
        self.current = {}

    def reset(self):
        self.__init__()

    def tag(self, inp):
        """Return the input to send, numbered, and remember it for replay."""
        self.seq += 1
        self.pending.append((self.seq, dict(inp)))
        while len(self.pending) > MAX_PENDING:
            self.pending.popleft()
        self.since_send = 0.
        if self.state is not None:
            # Keep state == authoritative position + every unacknowledged input.
            self.advance(self.state, inp, STEP)
        return {**inp, 'seq': self.seq}

    @staticmethod
    def advance(state, inp, dt):
        state['dash'] = max(0., state.get('dash', 0.) - dt)
        Simulation.walk(None, state, inp, dt)

    def reconcile(self, server, generation):
        """Rebuild the prediction from a fresh server snapshot."""
        if generation == self.generation and self.state is not None:
            return
        self.generation = generation
        ack = server.get('input_seq', 0)
        while self.pending and self.pending[0][0] <= ack:
            self.pending.popleft()
        previous = self.state
        state = {k: server[k] for k in STATE_KEYS if k in server}
        state['character'] = server['character']
        for _, inp in self.pending:
            self.advance(state, inp, STEP)
        if previous is not None:
            error = [previous[k] - state[k] for k in ('x', 'y', 'z')]
            if math.hypot(error[0], error[2]) > SNAP_DISTANCE:
                self.offset = [0., 0., 0.]
            else:
                # Show the old position and let the error melt away over a few frames.
                self.offset = [self.offset[i] + error[i] for i in range(3)]
        self.state = state

    def update(self, server, generation, inp, dt):
        """Return the position to draw for the local character this frame."""
        if not predictable(server):
            self.state = None
            self.pending.clear()
            self.offset = [0., 0., 0.]
            return server['x'], server['y'], server['z'], server['yaw']
        self.reconcile(server, generation)
        self.since_send += dt
        # The part of the current input that has not been sent yet.
        partial = dict(self.state)
        partial['character'] = server['character']
        span = min(self.since_send, STEP)
        if span > 0 and inp:
            self.advance(partial, inp, span)
        decay = math.exp(-dt * 12.)
        self.offset = [v * decay for v in self.offset]
        return (partial['x'] + self.offset[0], partial['y'] + self.offset[1],
                partial['z'] + self.offset[2], partial['yaw'])
