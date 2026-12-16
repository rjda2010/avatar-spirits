"""Soravallei route, trading, and per-character garden progress."""
import math
import unittest

from player.progression import new_character
from world import gardens
from world.objectives import objectives
from world.simulation import Simulation
from world.terrain import biome, blocked, height


class GardenTests(unittest.TestCase):
    def setUp(self):
        self.sim = Simulation()
        self.player = self.sim.add_player('host',new_character('Luz','water'))
        self.c = self.player['character']
        self.move(gardens.arrival(self.c,0.))

    def move(self, point):
        x,z = point
        self.assertFalse(blocked(x,z))
        self.player.update(x=x,z=z,y=height(x,z))

    def use(self):
        self.sim.command('host',{'type':'interact'})

    def walk(self, point):
        for _ in range(240):
            dx = point[0]-self.player['x']
            dz = point[1]-self.player['z']
            d = math.hypot(dx,dz)
            if d < 1.8:
                self.sim.command('host',dict(type='input',mx=0,mz=0,cancel_queued=True))
                return
            self.sim.command('host',dict(type='input',mx=dx/d,mz=dz/d,sprint=True))
            self.sim.step(1/30)
        self.fail(f'No clear route to {point}')

    def test_follow_objectives_to_the_nest_then_trade(self):
        self.use()
        self.assertEqual(gardens.stage(self.c),1)
        for _ in range(8):
            target = objectives(self.sim.snapshot(),self.c)['gardens'].position
            self.walk(target)
            self.use()
        self.assertEqual(gardens.stage(self.c),gardens.COMPLETE)
        self.use()
        self.assertEqual(self.c['inventory'],dict(tonic=3,essence=4,relic=1))
        self.walk(gardens.MARKET[0])
        self.use()
        self.use()
        self.assertEqual(self.c['inventory'],dict(tonic=3,essence=0,relic=2))
        # Walk along the front of the solid counters to the red stall.
        x,z = gardens.MARKET[1]
        self.walk((x,z+1.6))
        self.use()
        self.assertEqual(self.c['inventory'],dict(tonic=5,essence=0,relic=1))

    def test_dry_bed_wrong_order_and_idle_trader(self):
        self.c['inventory']['essence'] = 7
        x,z = gardens.MARKET[0]
        self.move((x,z+1.8))
        self.use()
        self.assertEqual(self.c['inventory']['essence'],7)
        self.move(gardens.resident(0.))
        self.use()
        self.move(gardens.GATES[0])
        self.use()
        for bed in gardens.BEDS:
            self.move(bed)
            self.use()
            self.assertEqual(gardens.stage(self.c),1)
        self.assertFalse(gardens.valid(dict(gardens=True)))
        self.assertFalse(gardens.valid(dict(sluices=8)))

    def test_arrival_and_solids(self):
        for time in range(0, 540, 5):
            self.move(gardens.arrival(self.c,time))
            self.assertEqual(gardens.contact(self.player,time)[0], 'nima')
            self.assertFalse(blocked(*gardens.resident(time,True)))
        for point in (*gardens.MARKET,gardens.WHEEL):
            self.assertTrue(blocked(*point))
            self.assertFalse(blocked(*point,altitude=20.))
            self.assertEqual(biome(*point),'earth')

    def test_independent_canals_and_old_saves(self):
        peer = self.sim.add_player('peer',new_character('Sam','air'))
        self.use()
        self.move(gardens.GATES[0])
        self.use()
        self.assertEqual(gardens.route(peer['character']), (1,0))
        self.assertEqual(gardens.route(self.c), (2,2))
        restored = Simulation(self.sim.persistent()).add_player('host', self.c)
        self.assertEqual(gardens.route(restored['character']), (2,2))
        saved = self.c.copy()
        gardens.merge(saved,dict(gardens=0,sluices=0))
        self.assertEqual(saved, self.c)
        gardens.merge(saved,dict(gardens=3,sluices=5))
        self.assertEqual(gardens.stage(saved),3)
        self.assertEqual(gardens.route(saved),(2,3))
