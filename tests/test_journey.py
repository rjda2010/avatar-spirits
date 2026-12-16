"""Regression checks for shared movement, combat and co-op map pins."""
import math
import unittest

from multiplayer.client import RoomClient
from multiplayer.server import RoomServer
from player.progression import new_character
from tests.test_game import wait
from world.objectives import objectives
from world.simulation import Simulation
from world.terrain import floor_height


class JourneyTests(unittest.TestCase):
    def setUp(self):
        self.sim = Simulation()
        self.player = self.sim.add_player('local', new_character('River','water'))

    def test_sprint_acceleration_braking_and_focus_loss(self):
        p = self.player
        self.sim.command('local', dict(type='input', mx=1., mz=1., sprint=True))
        self.sim.step(1/30)
        self.assertTrue(0 < p['speed'] < 6.2)
        for _ in range(5):
            self.sim.step(1/30)
        self.assertAlmostEqual(p['speed'], 6.2*1.52)
        self.assertAlmostEqual(p['x'], p['z']-2.)
        self.sim.command('local', dict(type='input', mx=0, mz=0))
        self.sim.step(1/30)
        self.assertTrue(0 < p['speed'] < 6.2*1.52)
        self.sim.command('local', dict(type='input', cancel_queued=True))
        self.sim.step(1/30)
        self.assertFalse(p['moving'])
        self.assertEqual(p['speed'], 0.)

    def test_buffered_jump_just_before_landing(self):
        p = self.player
        floor = floor_height(p['x'],p['z'])
        p.update(y=floor+.27, vy=-6.)
        self.sim.command('local', dict(type='jump'))
        self.assertLess(p['vy'], 0)
        self.sim.step(1/30)
        self.sim.step(1/30)
        self.assertGreater(p['vy'], 0)
        self.assertEqual(p['jump_buffer'], 0.)
        for _ in range(30):
            self.sim.step(1/30)
        self.assertEqual(p['y'], floor)

    def test_resonance_spent_at_release_once(self):
        p = self.player
        enemy = self.sim.enemies['grove']
        p['energy'] = 40
        for _ in range(3):
            self.sim.hurt_enemy(enemy, 4, p, 'water', finisher=True)
        self.assertEqual(p['energy'], 64)
        self.sim.command('local', dict(type='heavy'))
        self.assertEqual(p['resonance'], 3)
        for _ in range(8):
            self.sim.step(1/30)
        self.assertEqual(p['resonance'], 0)
        self.assertAlmostEqual(self.sim.projectiles[0]['damage'], 15*2.7*1.4)
        self.assertEqual(sum(event['kind']=='resonance' for event in self.sim.events), 1)

    def test_room_pin_visible_to_peer_and_cleared_on_switch(self):
        server = RoomServer(host='127.0.0.1',port=0,advertise='127.0.0.1',persist=False).start()
        self.addCleanup(server.stop)
        a = RoomClient(server.code,new_character('Sun','fire'))
        self.addCleanup(a.close)
        b = RoomClient(server.code,new_character('Mist','air'))
        self.addCleanup(b.close)
        wait(lambda: a.pid and b.snapshot and len(b.snapshot['players'])==2)
        self.assertEqual(len({(p['x'],p['z']) for p in b.snapshot['players']}),2)
        def destinations():
            return objectives(b.snapshot,b.profile)
        key = 'party:'+a.pid
        self.assertNotIn(key,destinations())
        a.send(dict(type='share_pin',point=[18,-14]))
        wait(lambda: key in destinations())
        self.assertEqual(destinations()[key].position,(18,-14))
        a.send(dict(type='switch_character',profile=new_character('Stone','earth')))
        wait(lambda: key not in destinations())
        self.assertFalse(server.error)

    def test_brewing_requires_three_essences_for_each_tonic(self):
        items = self.player['character']['inventory']
        items['essence'] = 5
        for _ in range(2):
            self.sim.command('local', {'type':'brew'})
        self.assertEqual((items['tonic'], items['essence']), (4,2))

    def test_cycle_and_dye_survive_reload(self):
        self.sim.command('local', {'type':'dye','style':4})
        self.sim.command('local', {'type':'dye','style':-1})
        self.sim.step(1/30)
        reloaded = Simulation(self.sim.persistent())
        player = reloaded.add_player('local',self.player['character'])
        self.assertEqual(player['character']['trim'], 4)
        self.assertEqual(reloaded.day_time,self.sim.day_time)
        self.assertEqual(Simulation({'opened':[]}).day_time,0.)

    def test_all_inscriptions_are_personal_and_pay_out_once(self):
        friend = self.sim.add_player('guest',new_character('Guest','fire'))
        for p in (self.player,friend):
            for item in self.sim.items:
                if item['kind'] != 'lore':
                    continue
                p.update(x=item['x'],z=item['z'])
                self.sim.interact(p)
                score = p['character']['xp']
                self.sim.interact(p)
                self.assertEqual(p['character']['xp'],score)
            self.assertEqual(set(p['character']['lore']),{'lore0','lore1','lore2','lore3'})

    def test_invalid_pin_is_ignored(self):
        for point in ([True,0], [1,math.inf], [206,-12], {}, [3]):
            self.sim.command('local', dict(type='share_pin',point=point))
            self.assertNotIn('shared_pin',self.player)
