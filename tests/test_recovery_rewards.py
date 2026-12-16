"""Health and persistence boundaries shared by solo play and co-op."""
import unittest

from player.progression import max_hp, new_character, needed, validate_profile
from world import gardens, lanterns, starfall
from world.rewards import ITEM_LIMIT, POINT_LIMIT
from world.simulation import Simulation
from world.terrain import ARCHIVE_CACHE, NPCS, height


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.sim = Simulation()
        self.player = self.sim.add_player('me', new_character('Luz', 'water'))
        self.c = self.player['character']
        self.bag = self.c['inventory']

    def use(self, x, z):
        self.player.update(x=x, z=z, y=height(x,z))
        self.sim.command('me', {'type':'interact'})

    def test_only_defense_increases_health_when_learning(self):
        self.player['hp'] = 36
        self.c['points'] = 3
        for branch, hp in (('offense',36), ('mobility',36), ('defense',54)):
            self.sim.command('me', dict(type='skill',branch=branch))
            self.assertEqual(self.player['hp'], hp)
            self.assertEqual(max_hp(self.c)-hp, 64)
        self.assertEqual(self.c['points'], 0)

    def test_shared_xp_and_learning_do_not_cancel_respawn(self):
        friend = self.sim.add_player('friend', new_character('Sam','air'))
        self.c['xp'] = needed(1)-1
        self.sim.damage_player(self.player, 999, {})
        self.sim.hurt_enemy(self.sim.enemies['spirit0'], 999, friend, 'air')
        self.assertEqual((self.c['level'], self.c['points']), (2,1))
        self.assertEqual(self.player['hp'], 0)
        for branch in self.c['skills']:
            self.sim.command('me', dict(type='skill', branch=branch))
        self.assertEqual(sum(self.c['skills'].values()), 0)
        self.assertEqual(self.c['points'], 1)
        for _ in range(149):
            self.sim.step(1/30)
        self.assertEqual(self.player['hp'], 0)
        for _ in range(2):
            self.sim.step(1/30)
        self.assertEqual(self.player['hp'], max_hp(self.c))
        self.assertEqual(self.player['down'], 0)
        self.assertGreater(self.player['invuln'], 0)

    def test_full_inventory_does_not_break_chapter_saves(self):
        self.bag.update(relic=ITEM_LIMIT-1, tonic=ITEM_LIMIT, essence=ITEM_LIMIT)
        self.c['star_post'] = starfall.CHOICE
        self.use(*starfall.ALTARS[0])
        self.assertEqual(self.c['star_post'], starfall.DONE)
        self.assertEqual(self.bag['relic'], ITEM_LIMIT)
        self.c['gardens'] = 5
        self.use(*gardens.CAVE)
        self.assertEqual(self.c['gardens'], gardens.COMPLETE)
        lanterns.merge_checkpoint(self.c, {'lantern_trail': lanterns.COMPLETE})
        self.sim.hurt_enemy(self.sim.enemies['spirit0'], 999, self.player, 'water')
        self.use(22,4)
        self.assertIn('chest1', self.sim.opened)
        self.assertTrue(all(n == ITEM_LIMIT for n in self.bag.values()))
        validate_profile(self.c)

    def test_rewards_and_trading_respect_skill_point_capacity(self):
        self.c['points'] = POINT_LIMIT-1
        self.bag.update(tonic=ITEM_LIMIT-1,relic=3)
        self.sim.archive.started = self.sim.archive.completed = True
        self.use(*ARCHIVE_CACHE)
        self.assertEqual(self.bag['tonic'], ITEM_LIMIT)
        self.assertEqual(self.c['points'], POINT_LIMIT)
        ruben = next(n for n in NPCS if n['id']=='orin')
        self.use(ruben['x'], ruben['z'])
        self.assertEqual(self.bag['relic'], 3)
        restored = Simulation().add_player('me', self.c)
        self.assertEqual(restored['character']['points'], POINT_LIMIT)
