import math
import unittest

from config import ELEMENTS
from world.echo import BOSS_ID, BOSS_NAME, CENTER, EchoTrial, RADIUS
from world.simulation import distance


class EchoTrialTests(unittest.TestCase):
    def setUp(self):
        self.sim = EchoTrial('air')
        self.p = self.sim.players['local']

    def test_temporary_character_and_gated_commands(self):
        sim, p = self.sim, self.p
        self.assertEqual((p['x'], p['z'], p['yaw']), (-45., 159., 0.))
        self.assertEqual(p['character']['level'], 6)
        self.assertEqual(set(p['character']['skills'].values()), {3})
        self.assertFalse(sim.items or sim.enemies or sim.pool)
        sim.command('local', {'type': 'light'})
        sim.step(.05)
        self.assertEqual((sim.phase, sim.elapsed, p['action']), ('intro', 0., 'idle'))
        self.assertFalse(sim.choose(1))
        self.assertTrue(sim.begin())
        self.assertFalse(sim.begin())
        sim.command('local', {'type': 'travel', 'id': 'haven'})
        sim.command('local', {'type': 'interact'})
        sim.command('local', {'type': 'share_pin', 'point': (1, 5)})
        self.assertEqual(p['z'], 159.)
        self.assertNotIn('shared_pin', p)
        self.assertFalse(sim.quest['started'])

    def test_dash_bounds_and_far_enemy_approach(self):
        sim, p = self.sim, self.p
        sim.begin()
        sim.command('local', {'type': 'input', 'mz': -1})
        sim.command('local', {'type': 'dodge'})
        for _ in range(10):
            sim.step(1/30)
        self.assertAlmostEqual(p['z'], CENTER[1] - RADIUS)
        enemy = next(iter(sim.enemies.values()))
        enemy.update(x=CENTER[0], z=CENTER[1]+16., home_x=CENTER[0], home_z=CENTER[1]+RADIUS)
        sim.step(1/30)
        self.assertAlmostEqual(distance(p, enemy), RADIUS * 2)
        for _ in range(20):
            sim.step(1/30)
        self.assertLess(distance(p, enemy), 23.)

    def test_blessing_requires_an_unbroken_hold_and_pays_once(self):
        sim, p = self.sim, self.p
        sim.begin()
        for enemy in sim.enemies.values():
            enemy['frozen'] = 6.
        x, z, _ = sim.snapshot()['echo']['pool']
        p.update(x=x, z=z, hp=80., energy=0.)
        for _ in range(15):
            sim.step(.05)
        self.assertAlmostEqual(sim.pool[2], .5)
        p['x'] += 2.1
        sim.step(.05)
        self.assertEqual(sim.pool[2], 0.)
        p['x'] = x
        for _ in range(30):
            sim.step(.05)
        self.assertIsNone(sim.pool)
        self.assertEqual((p['hp'], p['energy'], p['shield']), (110., 100., 2.))
        for _ in range(30):
            sim.step(.05)
        self.assertEqual(sim.score, 150)
        self.assertEqual(sum(event['kind'] == 'resonance' for event in sim.events), 1)

    def test_choice_preserves_wounds_and_ultimate_but_clears_combat(self):
        sim, p = self.sim, self.p
        sim.begin()
        p['hp'] = 130.
        sim.command('local', {'type': 'ultimate'})
        sim.command('local', {'type': 'input', 'mx': 1})
        for enemy in sim.enemies.values():
            sim.hurt_enemy(enemy, 9999, p, sim.element)
        sim.step(.05)
        self.assertEqual((sim.phase, sim.kills), ('choice', 2))
        self.assertFalse(sim.enemies or sim.motes or sim.pending or sim.inputs['local'] or sim.pool)
        self.assertEqual(p['character']['inventory']['essence'], 0)
        for index in (-1, 3, 1., False):
            self.assertFalse(sim.choose(index))
        cd = p['cooldowns']['ultimate']
        sim.step(.05)
        self.assertEqual(sim.elapsed, .05)
        self.assertTrue(sim.choose(1))
        self.assertEqual((p['hp'], p['energy'], p['yaw']), (130., 100., 0.))
        self.assertEqual(sim.taken, ['Getij'])
        sim.step(.04)
        self.assertAlmostEqual(p['cooldowns']['ultimate'], cd - .05)

    def test_defeat_is_terminal(self):
        sim = self.sim
        sim.begin()
        for _ in range(1200):
            sim.step(.05)
        self.assertEqual((sim.phase, self.p['hp']), ('lost', 0.))
        end = sim.snapshot()['echo']
        sim.command('local', {'type': 'dodge'})
        sim.step(.05)
        self.assertEqual(sim.snapshot()['echo'], end)
        self.assertFalse(sim.begin() or sim.choose(0))

    def reach_eclipse(self):
        sim = self.sim
        sim.begin()
        for _ in range(3):
            for enemy in sim.enemies.values():
                sim.hurt_enemy(enemy, 9999, self.p, 'air')
            sim.step(.05)
            sim.choose(0)
        boss = sim.enemies[BOSS_ID]
        sim.hurt_enemy(boss, 9999, self.p, 'fire', burn=True)
        sim.step(.05)
        self.assertEqual(boss['hp'], boss['max_hp']/2)
        self.assertIsNotNone(sim.eclipse)
        return boss

    def test_blue_ring_stops_eclipse_and_cannot_repeat(self):
        boss = self.reach_eclipse()
        sim, p = self.sim, self.p
        before = sim.score
        sim.hurt_enemy(boss, 999, p, sim.element)
        self.assertEqual(boss['hp'],boss['max_hp']/2)
        ring = sim.eclipse
        # Reach the rune with movement commands before the shockwave.
        for _ in range(110):
            if not sim.eclipse:
                break
            dx,dz = ring['x']-p['x'], ring['z']-p['z']
            length = max(.01,math.hypot(dx,dz))
            moving = length>1.
            sim.command('local', dict(type='input',mx=dx/length*moving,mz=dz/length*moving))
            sim.step(1/30)
        self.assertIsNone(sim.eclipse)
        self.assertEqual(sim.score,before+250)
        self.assertGreater(boss['timer'],2.)
        sim.hurt_enemy(boss, 9999, p, sim.element)
        sim.step(.05)
        self.assertEqual(sim.phase,'won')

    def test_unbroken_eclipse_hits_once_then_shield_falls(self):
        boss = self.reach_eclipse()
        hp = self.p['hp']
        for _ in range(115):
            self.sim.step(.05)
        self.assertIsNone(self.sim.eclipse)
        self.assertLess(self.p['hp'],hp)
        self.assertEqual(sum(e['kind']=='hurt' for e in self.sim.events),1)
        self.sim.hurt_enemy(boss,100,self.p,'air')
        self.assertLess(boss['hp'],boss['max_hp']/2)

    def test_every_element_can_win_using_only_combat_commands(self):
        for element in ELEMENTS:
            with self.subTest(element=element):
                sim = EchoTrial(element)
                sim.begin()
                p = sim.player
                pools = {sim.pool[:2]}
                for _ in range(1800):
                    if sim.phase == 'choice':
                        sim.choose(sim.wave - 1)
                        pools.add(sim.pool[:2])
                        if sim.wave == 4:
                            self.assertEqual(sim.wave_name, BOSS_NAME)
                            self.assertEqual(sim.enemies[BOSS_ID]['kind'], 'boss')
                    if sim.phase != 'fight':
                        break
                    enemy = min(sim.enemies.values(), key=lambda e: distance(e, p))
                    yaw = math.atan2(enemy['x'] - p['x'], enemy['z'] - p['z'])
                    sim.command('local', {'type': 'input', 'yaw': yaw})
                    if not sim.pending:
                        cd = p['cooldowns']
                        if not cd['ultimate'] and p['energy'] >= 45:
                            sim.command('local', {'type': 'ultimate'})
                        elif not cd['heavy'] and p['energy'] >= 22 and distance(p, enemy) < 8:
                            sim.command('local', {'type': 'heavy'})
                        elif not cd['light']:
                            sim.command('local', {'type': 'light'})
                    sim.step(1/30)
                self.assertEqual((sim.phase, sim.wave, sim.kills), ('won', 4, 10))
                self.assertEqual(len(pools), 4)
                self.assertEqual(sim.taken, [name for name, _ in sim.boons])
                self.assertGreater(sim.score, 0)
                self.assertEqual((p['character']['xp'], p['character']['discovered']), (0, ['haven']))
