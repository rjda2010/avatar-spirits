"""Campaign rules shared by local play and the room server."""
from world import beacon, crossing, gardens, lanterns, starfall, story, tidesong
from world.archive import KEEPER_ID, can_wear_mantle
from world.simulation import Simulation
from world.story_text import ARCHIVE_END, OPENING


class Campaign(Simulation):
    """Keep each character on their route while sharing world encounters."""

    def __init__(self, saved=None, difficulty='normal'):
        super().__init__(saved, difficulty)
        self.quest['campaign'] = True
        self.waiting = {}
        self.refresh()

    def chapter(self, player):
        state = {'quest': self.quest, 'archive': self.archive.snapshot()}
        return story.current(state, player['character'])

    def unlocked(self, p, key):
        return key not in story.INDEX or story.INDEX[key] <= story.INDEX[self.chapter(p)]

    def permit(self, p, key):
        if self.unlocked(p, key):
            return True
        self.tell(p, 'Eerst verder met ‘' + story.TITLES[self.chapter(p)] + '’. Kijk in je reisdagboek.')
        return False

    def refresh(self):
        # A companion can help in an active encounter. A future boss cannot
        # be killed by exploring early or by an area effect from a nearby trail.
        active = set()
        for p in self.players.values():
            chapter = self.chapter(p)
            active.add(chapter)
            p['ferry_focus'] = chapter == 'crossing'
            p['tide_focus'] = chapter in ('moonwake', 'rift')
        for key in ('grove', 'frost', 'ember', 'rift', 'archive'):
            eid = KEEPER_ID if key == 'archive' else key
            if key in active:
                if eid in self.waiting:
                    self.enemies[eid] = self.waiting.pop(eid)
            elif eid in self.enemies and self.enemies[eid]['hp'] > 0:
                self.waiting[eid] = self.enemies.pop(eid)

    def add_player(self, pid, profile):
        p = super().add_player(pid, profile)
        p['message_time'] = 0.
        self.refresh()
        return p

    def switch_player(self, pid, profile):
        if self.players[pid].get('echo_active'):
            raise ValueError('Verlaat eerst de Echokring.')
        previous = super().switch_player(pid, profile)
        self.refresh()
        return previous

    def step(self, dt):
        super().step(dt)
        # Flight records and Lio's checkpoints can change without pressing E.
        self.refresh()

    def travel(self, p, place, launch_pad=False):
        if not isinstance(place, str):
            return
        key = ('sky' if place == 'orin' else 'sky:'+place) if launch_pad else place
        if self.permit(p, key):
            super().travel(p, place, launch_pad)

    def command(self, pid, cmd):
        p = self.players.get(pid)
        if not p or not isinstance(cmd, dict):
            return
        kind = cmd.get('type')
        if p.get('echo_active'):
            if kind in ('echo_finish', 'echo_leave'):
                p.pop('echo_active')
                if kind == 'echo_finish' and 'echo_aren' not in p['character']['lore']:
                    p['character']['lore'].append('echo_aren')
            return
        if kind in ('ferry_visit', 'ferry_reply', 'ferry_track'):
            if not self.unlocked(p, 'crossing'):
                return
        elif kind in ('tide_visit', 'tide_reply', 'tide_track'):
            if not self.unlocked(p, 'moonwake'):
                return
            if tidesong.near(p, tidesong.STONE) and not self.permit(p, 'rift'):
                return
        elif kind == 'toggle_lio' and not self.unlocked(p, 'starfall'):
            return
        super().command(pid, cmd)
        if kind in ('tide_reply', 'ferry_reply', 'tide_track', 'ferry_track'):
            self.refresh()

    def briefing(self, p):
        # Simulation has marked the briefing as read by this point.
        key = self.chapter(p)
        if key == 'done':
            return 'Vanmorgen zag ik Nahl en Aren bij de pomp. Ze dragen de kruik weer samen. Vandaag heb ik hun namen naast elkaar in het veerboek gezet. Bestemming? Thuis.'
        if key == 'archive':
            return self.archive.briefing(self, p)
        if key == 'lanterns':
            return OPENING
        return story.LEADS[key]

    def interact(self, p):
        if p.get('echo_active'):
            return
        read = can_wear_mantle(p['character'])
        super().interact(p)
        self.refresh()
        if not read and can_wear_mantle(p['character']):
            self.emit('dialogue', player=p['id'], name='De laatste bladzijde', text=ARCHIVE_END)

    def visit_chapters(self, p):
        if tidesong.near(p, story.FINALE, 4.):
            if self.permit(p, 'echo'):
                self.inputs[p['id']] = {}
                self.stop_motion(p)
                p.update(echo_active=True, block=False, dash=0., action_serial=p['action_serial']+1)
                self.emit('echo_enter', player=p['id'])
            return True
        if self.unlocked(p, 'crossing') and crossing.visit(self, p, True):
            return True
        if self.unlocked(p, 'moonwake'):
            if tidesong.near(p, tidesong.STONE) and not self.permit(p, 'rift'):
                return True
            if tidesong.visit(self, p, True):
                return True
        if gardens.contact(p, self.day_time):
            return not self.permit(p, 'gardens') or gardens.visit(self, p)
        if starfall.prompt(p):
            return not self.permit(p, 'starfall') or starfall.visit(self, p)
        if beacon.location(p) is not None:
            return not self.permit(p, 'beacon') or beacon.visit(self, p)
        if lanterns.near(p):
            return not self.permit(p, 'lanterns') or lanterns.visit(self, p)
        return False
