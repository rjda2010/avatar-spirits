"""Regression coverage for the authoritative spells, navigation and telegraphs."""
import json
import math
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from effects.particles import Effects
from engine import element_fx
from player.progression import new_character
from world import elements
from world.simulation import Simulation, distance
from world.terrain import blocked


class ElementTests(unittest.TestCase):
    def battle(self, element, kind='brute', z=8., difficulty='normal'):
        self.sim = Simulation(difficulty=difficulty)
        self.player = self.sim.add_player('p', new_character('Echo', element))
        self.sim.enemies.clear()
        self.sim.spawn_enemy('test', 0., z, kind)
        self.enemy = self.sim.enemies['test']

    def cast(self, kind):
        self.sim.command('p', {'type':kind})

    def tick(self, count):
        for _ in range(count):
            self.sim.step(1/30)

    def verify_combo(self, name):
        matches = [e for e in self.sim.events if e['kind']=='element_combo' and e['art']==name]
        self.assertEqual(len(matches),1)
        effects = Effects()
        effects.event(matches[0])
        self.assertGreater(len(effects.particles),0)

    def test_fire_field_bonus_damage_pulses_and_expiration(self):
        self.battle('fire')
        self.cast('heavy')
        self.tick(10)
        before = self.enemy['hp']
        burn_tick = self.enemy['burn_dps'] * .5
        self.cast('light')
        self.tick(9)
        self.verify_combo('ignite')
        self.assertAlmostEqual(before-self.enemy['hp'], 15*1.55)
        self.tick(8)
        self.assertAlmostEqual(before-self.enemy['hp'], 15*(1.55+.16)+burn_tick)
        self.tick(70)
        self.assertFalse(self.sim.fields)

    def test_wave_slows_and_lance_pauses_a_telegraphed_attack(self):
        self.battle('water', 'wisp', z=7.)
        self.enemy.update(state='windup', timer=1.5)
        self.cast('ability')
        self.assertEqual(self.enemy['slow'],0.)
        self.tick(21)
        self.assertGreater(self.enemy['slow'],0.)
        self.cast('heavy')
        self.tick(12)
        self.verify_combo('freeze')
        self.assertGreater(self.enemy['frozen'],1.)
        remaining = self.enemy['timer']
        self.tick(25)
        self.assertEqual(self.enemy['timer'],remaining)
        self.tick(28)
        self.assertLess(self.enemy['timer'],remaining)

    def test_boss_takes_lance_bonus_without_freezing(self):
        self.battle('water','boss')
        self.cast('ability')
        self.tick(24)
        self.cast('heavy')
        self.tick(16)
        self.assertAlmostEqual(self.enemy['hp'],300-15*2.7*1.35)
        self.assertFalse(self.enemy.get('frozen'))

    def test_earth_wall_blocks_spirits_and_shatters_on_command(self):
        self.battle('earth','wisp')
        self.cast('ability')
        self.assertTrue(self.sim.wall_at(0.,5.2))
        wall = self.sim.fields['p']
        self.assertFalse(elements.wall_intercepts(wall,dict(x=10,z=6),self.player))
        hp = self.player['hp']
        self.tick(58)
        self.assertEqual(self.player['hp'],hp)
        self.assertIn('wall_block',[e['kind'] for e in self.sim.events])
        self.cast('heavy')
        self.tick(10)
        self.verify_combo('shatter')
        self.assertFalse(self.sim.fields)
        self.assertLess(self.enemy['hp'],55-15*2.3)

    def test_air_vortex_rotates_then_boosts_a_vault(self):
        self.battle('air', z=10.)
        self.cast('heavy')
        self.tick(12)
        self.assertGreater(abs(self.enemy['x']),.05)
        before = self.player['energy']
        self.cast('ability')
        self.verify_combo('lift')
        self.assertAlmostEqual(self.player['energy'],before-25+12)
        self.assertEqual(self.player['vy'],12.)
        ground = self.player['y']
        self.tick(9)
        self.assertGreater(self.player['y'],ground+2.)

    def test_fields_replicate_render_and_clear_on_disconnect(self):
        for element in elements.DURATIONS:
            with self.subTest(element=element):
                self.battle(element)
                self.cast('ability' if element in ('earth','water') else 'heavy')
                self.tick(13)
                snapshot = json.loads(json.dumps(self.sim.snapshot()))
                self.assertEqual(snapshot['fields'][0]['element'],element)
                self.assertNotIn('fields', self.sim.persistent())
                renderer = Mock(preset={'effects':.5})
                lights = []
                element_fx.fields(renderer,snapshot,1.,lambda *args:True, lights)
                self.assertEqual(len(lights),1)
                self.assertTrue(renderer.add.called or renderer.sprites.add.called)
                del self.sim.players['p']
                self.tick(1)
                self.assertFalse(self.sim.fields)

    def test_difficulty_changes_windup_damage_and_recovery(self):
        for setting, warning, damage, recovery in (
                ('story',1.32,.6,1.24),('normal',1.,1.,1.),('expert',.82,1.38,.78)):
            self.battle('air', 'wisp', difficulty=setting)
            before = self.player['hp']
            self.enemy['timer'] = 0.
            self.tick(1)
            self.assertAlmostEqual(self.enemy['timer'],.8*warning)
            self.tick(math.ceil(.8*warning*30)+1)
            self.assertAlmostEqual(before-self.player['hp'],13*damage)
            self.assertEqual(self.enemy['state'],'recover')
            self.assertAlmostEqual(self.enemy['timer'],recovery,delta=.04)
        self.assertEqual(Simulation(difficulty=[]).difficulty, 'normal')

    def test_phase_transition_does_not_add_unannounced_nova(self):
        self.battle('air', 'boss')
        self.enemy['timer'] = 0.
        self.tick(1)
        self.enemy['hp'] = 100
        self.tick(35)
        self.assertNotIn('nova',[e['kind'] for e in self.sim.events])
        self.tick(1)
        self.assertEqual(self.enemy['phase'],2)

    def test_pursuit_detours_around_haven_house(self):
        for i in range(16):
            angle = i*math.tau/16
            dx, dz = 8*math.sin(angle), 8*math.cos(angle)
            with self.subTest(angle=angle):
                self.battle('air','stalker')
                self.player.update(x=-12.-dx, z=15.-dz)
                self.enemy.update(x=-12.+dx, z=15.+dz)
                if blocked(self.enemy['x'],self.enemy['z'],.65) or blocked(self.player['x'],self.player['z'],.65):
                    continue
                for _ in range(240):
                    self.tick(1)
                    self.assertFalse(blocked(self.enemy['x'],self.enemy['z'],.65))
                    if self.enemy['state']=='windup':
                        break
                self.assertLess(distance(self.enemy,self.player),2.5)

    def test_particle_budget_also_applies_to_wall_blocks(self):
        effects = Effects()
        for _ in range(140):
            effects.event(dict(kind='wall_block',element='earth',x=0.,z=0.))
        self.assertEqual(len(effects.particles),1600)

    def test_pursuit_cannot_cross_a_wall(self):
        self.battle('earth','stalker')
        self.cast('ability')
        for _ in range(100):
            self.tick(1)
            self.assertFalse(self.sim.wall_at(self.enemy['x'],self.enemy['z']))
        self.assertLess(distance(self.enemy,self.player),2.5)


if __name__ == '__main__':
    unittest.main()
