import math
import unittest

from player.progression import new_character, validate_profile
from world import flight
from world.simulation import Simulation
from world.terrain import NPCS, height


class FlightTests(unittest.TestCase):
    def setUp(self):
        self.sim=Simulation()
        for enemy in self.sim.enemies.values():
            enemy['hp']=0.
            enemy['respawn']=300.
        self.player=self.sim.add_player('local',new_character('Wayfarer','water'))

    def command(self,action,**args):
        self.sim.command('local',{'type':action,**args})

    def learn(self):
        orin=next(npc for npc in NPCS if npc['id']=='orin')
        x,z=orin['x'],orin['z']
        self.player.update(x=x,z=z,y=height(x,z))
        self.command('interact')
        self.assertTrue(flight.has_glider(self.player['character']))

    def fly(self,course):
        self.command('flight_travel',id=course.key)
        self.command('interact')
        self.assertEqual(self.player['sky_run']['course'],course.key)
        for _ in range(1900):
            run=self.player['sky_run']
            if run is None:
                break
            x,y,z=course.gates[run['gate']]
            dx,dz=x-self.player['x'],z-self.player['z']
            length=max(.01,math.hypot(dx,dz))
            self.command('input',mx=dx/length,mz=dz/length,block=self.player['y']>y+1.7)
            self.sim.step(1/30)
        result=self.player['sky_result']
        self.assertIsNotNone(result)
        self.assertEqual(result['status'],'Finish')
        return result

    def land(self):
        self.command('jump')
        self.command('input',mx=0.,mz=0.)
        for _ in range(115):
            self.sim.step(1/30)
        self.assertFalse(self.player['gliding'])

    def test_legacy_character_learns_the_wing_and_can_fold_it(self):
        self.command('flight_travel',id='haven')
        self.assertEqual(self.player['x'],0.)
        self.learn()
        self.command('jump')
        for _ in range(4):
            self.sim.step(1/30)
        self.command('jump')
        self.assertTrue(self.player['gliding'])
        self.command('jump')
        self.assertFalse(self.player['gliding'])

    def test_each_route_is_reachable_with_normal_input(self):
        self.learn()
        for course in flight.COURSES.values():
            with self.subTest(course=course.key):
                result=self.fly(course)
                self.assertLessEqual(result['ms'],course.gold)
                self.land()
        records=self.player['character']['sky_records']
        self.assertEqual(set(records),set(flight.COURSES))
        validate_profile(self.player['character'])

    def test_repeating_course_does_not_duplicate_the_first_clear_reward(self):
        self.learn()
        course=flight.COURSES['haven']
        first=self.fly(course)
        self.assertTrue(first['first'])
        relics=self.player['character']['inventory']['relic']
        self.land()
        second=self.fly(course)
        self.assertFalse(second['first'])
        self.assertEqual(self.player['character']['inventory']['relic'],relics)
        self.assertEqual(self.player['character']['sky_records'][course.key],min(first['ms'],second['ms']))

    def test_flight_blocks_fast_travel_and_switching_until_landing(self):
        self.learn()
        self.command('flight_travel',id='haven')
        self.command('interact')
        self.command('flight_travel',id='marsh')
        self.assertEqual(self.player['sky_run']['course'],'haven')
        with self.assertRaisesRegex(ValueError,'Land before'):
            self.sim.switch_player('local',new_character('Other','air'))
        self.command('interact')
        self.assertEqual(self.player['sky_result']['status'],'Run ended')
        self.land()
        self.sim.switch_player('local',new_character('Other','air'))
        self.assertFalse(flight.has_glider(self.player['character']))
