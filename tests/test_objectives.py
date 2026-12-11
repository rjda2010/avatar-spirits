import math
import unittest

from player.progression import new_character
from world.objectives import LANDMARK_BY_ID, NPC_BY_ID, SHRINES, bearing_offset, objectives
from world.simulation import Simulation


class ObjectiveTests(unittest.TestCase):
    def setUp(self):
        self.sim = Simulation()
        self.player = self.sim.add_player('local', new_character('Wayfarer', 'water'))
        self.character = self.player['character']

    def choices(self, character=None):
        return objectives(self.sim.snapshot(), character or self.character)

    def talk_to(self, npc):
        self.player.update(x=NPC_BY_ID[npc]['x'], z=NPC_BY_ID[npc]['z'])
        self.sim.interact(self.player)

    def test_story_uses_current_guardian_then_shrine_then_next_echo(self):
        self.assertEqual(self.choices()['story'].title, 'Keeper Reijer')
        self.assertNotIn('frost', self.choices())
        self.talk_to('sena')

        guardian = self.sim.enemies['grove']
        guardian['x'] += 4
        self.assertEqual(self.choices()['story'].position, (guardian['x'], guardian['z']))
        self.assertIn('frost', self.choices())
        guardian['hp'] = 0
        shrine = LANDMARK_BY_ID['grove']
        self.assertEqual(self.choices()['grove'].position, (shrine['x'], shrine['z']))

        self.player.update(x=shrine['x'], z=shrine['z'])
        self.sim.interact(self.player)
        self.assertNotIn('grove', self.choices())
        self.assertEqual(self.choices()['story'], self.choices()['frost'])

    def test_restored_echoes_and_ending_resume_from_world_save(self):
        self.sim.quest.update(started=True, seals=list(SHRINES))
        self.sim = Simulation(self.sim.persistent())
        self.assertEqual(self.choices()['story'].title, 'The Hollow Between')
        self.sim.quest['finished'] = True
        self.assertEqual(self.choices()['story'].title, 'The Drowned Archive')
        sena = NPC_BY_ID['sena']
        self.assertEqual(self.choices()['story'].position, (sena['x'], sena['z']))
        cave = LANDMARK_BY_ID['cave']
        self.assertEqual(self.choices()['waypoint:cave'].position, (cave['x'], cave['z']))

    def test_taro_tracks_the_current_characters_essence(self):
        self.assertIsNotNone(self.choices()['taro'].position)
        self.talk_to('taro')
        self.assertIsNone(self.choices()['taro'].position)
        self.assertIn('0/5', self.choices()['taro'].instruction)

        self.character['inventory']['essence'] = 5
        self.assertIsNotNone(self.choices()['taro'].position)
        self.talk_to('taro')
        self.assertNotIn('taro', self.choices())
        other = new_character('Companion', 'air')
        self.assertIsNotNone(self.choices(other)['taro'].position)

    def test_compass_uses_camera_right_on_both_headings(self):
        self.assertEqual(bearing_offset(0, -1, 0), 90)
        self.assertEqual(bearing_offset(math.pi, 1, 0), 90)
        self.assertEqual(bearing_offset(math.pi, -1, 0), -90)
        self.assertAlmostEqual(bearing_offset(math.tau - .01, 0, 1), -math.degrees(.01))
