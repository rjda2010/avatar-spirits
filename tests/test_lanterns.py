import copy
import unittest

from multiplayer.server import RoomServer
from player.progression import new_character, validate_profile
from world import lanterns
from world.objectives import objectives
from world.simulation import Simulation
from world.terrain import height, blocked


class LanternTrailTests(unittest.TestCase):
    def setUp(self):
        self.sim = Simulation()
        self.player = self.sim.add_player('solo', new_character('Linde', 'water'))

    def inspect(self, post):
        x, z = post['x'], post['z']
        self.assertFalse(blocked(x, z))
        self.player.update(x=x, z=z, y=height(x, z))
        self.assertTrue(lanterns.prompt(self.player))
        self.sim.command('solo', {'type': 'interact'})
        self.assertEqual(self.sim.events[-1]['name'], post['name'])

    def test_follow_clues_across_reload_and_claim_once(self):
        character = self.player['character']
        self.assertEqual(objectives(self.sim.snapshot(), character)['lanterns'].position, (-7., -1.))
        self.inspect(lanterns.LIGHTS[0])
        self.assertEqual(lanterns.progress(character), 0)
        self.inspect(lanterns.START)
        self.inspect(lanterns.LIGHTS[2])
        self.assertEqual(lanterns.progress(character), 1)
        self.inspect(lanterns.LIGHTS[0])
        self.assertIn('daklicht', lanterns.instruction(character))
        self.assertIsNone(objectives(self.sim.snapshot(), character)['lanterns'].position)
        self.sim = Simulation(self.sim.persistent())
        self.player = self.sim.add_player('solo', character)
        character = self.player['character']
        other = self.sim.add_player('friend', new_character('Mira', 'earth'))
        self.inspect(lanterns.LIGHTS[1])
        self.inspect(lanterns.LIGHTS[2])
        self.inspect(lanterns.LIGHTS[2])
        self.assertEqual(lanterns.progress(character), lanterns.COMPLETE)
        self.assertEqual(character['inventory']['relic'], lanterns.REWARD)
        self.assertEqual(lanterns.progress(other['character']), 0)
        self.assertEqual([e['progress'] for e in self.sim.events if e['kind'] == 'lantern_checkpoint'], [3, 4])

    def test_rejoining_a_known_room_preserves_checkpoint_and_room_reward(self):
        incoming = self.player['character']
        known = copy.deepcopy(incoming)
        known['inventory']['relic'] = 7
        server = RoomServer.__new__(RoomServer)
        server.profiles = {known['uid']: known}
        incoming['lantern_trail'] = lanterns.COMPLETE
        merged = server.room_profile(incoming)
        server.profiles[known['uid']] = merged
        self.assertEqual(server.room_profile(incoming)['inventory']['relic'], 7 + lanterns.REWARD)
        incoming['lantern_trail'] = 1
        self.assertEqual(lanterns.progress(server.room_profile(incoming)), lanterns.COMPLETE)

    def test_invalid_checkpoint_is_rejected(self):
        for invalid in (-1, 5, True, '2'):
            with self.subTest(value=invalid), self.assertRaises(ValueError):
                validate_profile(dict(self.player['character'], lantern_trail=invalid))
