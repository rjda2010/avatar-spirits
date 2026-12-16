"""Checkpoint, retry and per-character rules for De sterrenpost."""
import unittest
from multiplayer.server import RoomServer
from player.progression import new_character, validate_profile
from world import starfall as story
from world.objectives import objectives
from world.simulation import Simulation
from world.terrain import height


class StarPostTests(unittest.TestCase):
    def setUp(self):
        self.sim = Simulation()
        self.p = self.sim.add_player('a', new_character('Iris', 'air'))
        self.c = self.p['character']

    def move(self, point):
        self.p.update(x=point[0], z=point[1], y=height(*point))

    def use(self, point):
        self.move(point)
        self.sim.command('a', {'type':'interact'})

    def expire(self):
        self.sim.time = self.p['star_until']
        self.sim.step(1/30)

    def test_old_profile_dials_and_timeout(self):
        self.assertEqual(story.stage(self.c), 0)
        self.use(story.DESK)
        self.use(story.DIALS[0])
        self.assertEqual(self.c['star_dials'], 1)
        self.use(story.DIALS[2])
        self.assertEqual(story.stage(self.c), story.FIRST_RUN)
        self.use(story.GATES[0])
        self.expire()
        self.assertNotIn('star_until', self.p)
        self.use(story.GATES[0])
        self.move(story.GATES[1])
        self.sim.step(1/30)
        saved = Simulation().add_player('a', validate_profile(self.c))
        self.assertNotIn('star_until', saved)
        self.assertEqual(story.checkpoint(saved['character']), story.GATES[1])

    def test_missed_star_retry_and_single_reward(self):
        self.c['star_post'] = story.FIRST_FALL
        self.use(story.COURT)
        self.expire()
        self.assertEqual(story.stage(self.c), story.FIRST_FALL)
        for index in story.FALLS:
            target = objectives(self.sim.snapshot(), self.c)['starfall']
            self.assertEqual(target.position, story.PADS[index])
            self.move(target.position)
            self.expire()
        self.assertNotIn('star_until', self.p)
        self.use(story.ALTARS[0])
        self.use(story.ALTARS[0])
        self.use(story.ALTARS[1])
        self.assertEqual(story.stage(self.c), story.DONE)
        self.assertEqual(self.c['inventory']['relic'], 3)
        self.assertEqual(self.c['xp'], 55)

    def test_room_and_switch_keep_progress_personal(self):
        self.c['star_post'] = story.FIRST_RUN
        self.use(story.GATES[0])
        other = new_character('Bo', 'earth')
        self.sim.switch_player('a', other)
        self.sim.step(1/30)
        self.assertNotIn('star_until', self.p)
        self.assertEqual(story.stage(self.p['character']), 0)
        server = RoomServer.__new__(RoomServer)
        server.profiles = {self.c['uid']:dict(self.c, star_post=story.DONE)}
        merged = server.room_profile(dict(self.c, star_post=story.DONE+1))
        self.assertEqual(story.stage(merged), story.DONE)
        for invalid in (False, -1, 15, '3'):
            with self.assertRaises(ValueError):
                validate_profile(dict(self.c, star_post=invalid))
