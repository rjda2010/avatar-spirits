import copy
import json
import unittest

from player.progression import new_character
from world import tidesong
from world.moonwake import MOONCALF, Moonwake
from world.objectives import objectives
from world.simulation import Simulation


class TideStoryTests(unittest.TestCase):
    def setUp(self):
        self.sim=Simulation()
        self.p=self.sim.add_player('pilot',new_character('Lio','air'))
        self.c=self.p['character']

    def place(self,pos):
        self.p['x'],self.p['z']=pos

    def speak(self,node,answer='continue'):
        self.sim.command('pilot',{'type':'tide_visit'})
        self.assertEqual(self.p['tide_node'],node)
        self.sim.command('pilot',dict(type='tide_reply',node=node,answer=answer))

    def test_existing_companion_finishes_after_nahl_without_replaying(self):
        self.sim.quest.update(started=True,finished=True,seals=['grove','ember','frost'])
        self.c.update(moonwake_best=1330)
        self.c['lore'].append(MOONCALF)
        self.place(tidesong.sena_position(self.c));self.speak('invite')
        self.assertEqual(tidesong.stage(self.c),'answer')
        self.place(tidesong.SHELL);self.speak('answer')
        self.place(tidesong.sena_position(self.c));self.speak('report')
        self.assertEqual(tidesong.stage(self.c),'done')
        self.assertEqual(self.c['moonwake_best'],1330)
        self.assertNotIn('pilot',self.sim.moon_runs)
        self.assertFalse(tidesong.stone_ready(self.c,self.sim.quest))

    def test_cancelled_and_separate_room_flights(self):
        wing=self.sim.add_player('wing',new_character('Pax','earth'))
        wing['x'],wing['z']=tidesong.SHELL
        self.c['lore'].append(tidesong.INVITED)
        self.place(tidesong.SHELL);self.speak('sail')
        run=self.sim.moon_runs['pilot']
        self.sim.command('pilot',{'type':'moon_skip'})
        self.sim.command('wing',{'type':'input','mx':1,'mz':0,'yaw':0})
        self.sim.step(1/30)
        self.assertGreater(wing['x'],tidesong.SHELL[0])
        self.assertNotIn('moon_view',self.sim.snapshot('wing'))
        target=run.target
        run.x,run.y,run.distance=target.x,target.y,target.distance-40.
        self.sim.command('pilot',{'type':'moon_call'})
        view=json.loads(json.dumps(self.sim.snapshot('pilot')['moon_view']))
        mirror=Moonwake();mirror.read_view(view)
        self.assertEqual(mirror.last_cast[2],target)
        self.assertEqual(mirror.freed,1)
        self.sim.command('pilot',{'type':'moon_leave'})
        self.assertEqual((self.p['x'],self.p['z']),tidesong.SHELL)
        self.assertEqual(tidesong.stage(self.c),'sail')
        self.assertNotIn(MOONCALF,self.c['lore'])
        self.speak('sail')
        self.assertEqual(self.sim.moon_runs['pilot'].freed,0)

    def test_rift_checks_position_shrines_and_awards_shared_ending_once(self):
        self.c['lore'].extend((MOONCALF,tidesong.INVITED,tidesong.ANSWERED,tidesong.SONG))
        ally=self.sim.add_player('ally',new_character('Ami','water'))
        initial=copy.deepcopy(ally['character'])
        self.place(tidesong.STONE)
        self.sim.free_nahl(self.p,through_song=True)
        self.assertFalse(self.sim.quest['finished'])
        self.sim.quest.update(started=True,seals=['grove','frost','ember'])
        self.assertEqual(objectives(self.sim.snapshot(),self.c)['story'].position,tidesong.STONE)
        self.sim.command('pilot',{'type':'tide_visit'})
        self.place((0,2))
        self.sim.command('pilot',dict(type='tide_reply',node='rift',answer='continue'))
        self.assertFalse(self.sim.quest['finished'])
        self.place(tidesong.STONE);self.speak('rift')
        self.assertEqual(self.sim.quest['ending'],'tidesong')
        self.assertEqual(self.sim.enemies['rift']['hp'],0)
        self.assertEqual(self.c['inventory']['essence'],4)
        self.assertGreater(ally['character']['level'],initial['level'])
        before=copy.deepcopy(self.c)
        self.sim.free_nahl(self.p,through_song=True)
        self.assertEqual(self.c,before)
        self.assertTrue(Simulation(self.sim.persistent()).quest['finished'])
