import copy
import unittest

from multiplayer.server import RoomServer
from player.progression import new_character, validate_profile
from world import beacon
from world.objectives import objectives
from world.simulation import Simulation
from world.terrain import blocked, floor_height


class BeaconTests(unittest.TestCase):
    def setUp(self):
        self.sim = Simulation()
        self.player = self.sim.add_player('local', new_character('Iris', 'air'))

    def use(self, point):
        x,z = point
        self.assertFalse(blocked(x,z))
        self.player.update(x=x,z=z,y=floor_height(x,z))
        self.sim.command('local', {'type':'interact'})

    def test_puzzle_retry_arrival_and_reward_survive_reload(self):
        character=self.player['character']
        self.use(beacon.DOCK)
        self.assertEqual(beacon.stage(character),0)
        self.use(beacon.ORGAN)
        self.use(beacon.ORGAN)
        for i,note in enumerate(beacon.SCORES[0]):
            self.assertEqual(beacon.demo_note(self.player,self.sim.time+beacon.BEAT*(i+.1)),note)
        self.use(beacon.BELLS[0])
        self.use(beacon.BELLS[2])
        self.assertEqual(self.player['beacon_count'],0)
        for score in beacon.SCORES:
            for note in score:
                self.use(beacon.BELLS[note])
        self.assertEqual(beacon.stage(character),3)
        self.use(beacon.DOCK)
        self.assertEqual(beacon.stage(character),3)
        for _ in range(170):
            self.sim.step(1/30)
        self.use(beacon.DOCK)
        self.assertEqual(beacon.stage(character),beacon.DONE)
        self.use(beacon.DOCK)
        self.assertEqual(self.sim.events[-1]['name'],'Het postregister')
        server=RoomServer.__new__(RoomServer)
        server.profiles={character['uid']:dict(copy.deepcopy(character),mistbaken=1)}
        merged=server.room_profile(character)
        self.assertEqual(beacon.stage(merged),beacon.DONE)
        sim=Simulation()
        restored=sim.add_player('solo',validate_profile(merged))
        self.assertEqual(beacon.stage(restored['character']),beacon.DONE)

    def test_personal_signals_and_character_switch(self):
        other=new_character('Mo','earth')
        self.use(beacon.ORGAN)
        self.use(beacon.BELLS[0])
        saved=self.sim.switch_player('local',other)
        self.assertEqual(beacon.stage(self.player['character']),0)
        self.assertNotIn('beacon_count',self.player)
        self.sim.switch_player('local',saved)
        self.assertEqual(beacon.stage(self.player['character']),1)
        for bad in (-1,5,True,'2'):
            with self.assertRaises(ValueError):
                validate_profile(dict(saved,mistbaken=bad))

    def test_pilot_light_finds_remaining_chests_for_its_bearer(self):
        character=self.player['character']
        self.assertNotIn('pilot_light',objectives(self.sim.snapshot(),character))
        character['mistbaken']=beacon.DONE
        chests=[item for item in self.sim.items if item['kind']=='chest']
        for chest in chests:
            self.player.update(x=chest['x'],z=chest['z'])
            objective=objectives(self.sim.snapshot(),character)['pilot_light']
            self.assertEqual(objective.position,(chest['x'],chest['z']))
            self.sim.opened.append(chest['id'])
        self.assertIsNone(objectives(self.sim.snapshot(),character)['pilot_light'].position)
