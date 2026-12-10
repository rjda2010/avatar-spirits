import copy
import math
import unittest

from player.progression import new_character
from world.archive import KEEPER_ID
from world.combat import choose_focus, imminent_hit
from world.simulation import Simulation
from world.terrain import ARCHIVE_ARENA


class CombatFocusTests(unittest.TestCase):
    def setUp(self):
        self.world=Simulation()
        self.player=self.world.add_player('p',new_character('Pilot','fire'))
        self.world.enemies.clear()
        self.world.spawn_enemy('spirit',0,6,'brute')
        self.enemy=self.world.enemies['spirit']

    def test_focus_favours_the_view_and_ignores_dormant_or_distant_spirits(self):
        rear={**self.enemy,'id':'behind','z':0.}
        near={**self.enemy,'id':'rift','z':3.}
        far={**self.enemy,'id':'far','z':70.}
        choices=(rear,near,far,self.enemy)
        self.assertEqual(choose_focus(choices,self.player,0,[])['id'],'spirit')
        self.assertEqual(choose_focus(choices,self.player,math.pi,[])['id'],'behind')
        self.assertEqual(choose_focus(choices,self.player,0,['grove','frost','ember'])['id'],'rift')
        self.assertIsNone(choose_focus((far,),self.player,0,[]))

    def test_late_directional_dodge_grants_one_free_empowered_heavy(self):
        p=self.player
        self.enemy.update(state='windup',timer=.18,attack_x=p['x'],attack_z=p['z'])
        self.world.command('p',{'type':'input','mx':1,'mz':0,'yaw':0})
        self.world.command('p',{'type':'dodge'})
        self.assertAlmostEqual(p['yaw'],math.pi/2)
        self.assertGreater(p['counter'],2.)
        self.assertEqual([e['kind'] for e in self.world.events].count('perfect_dodge'),1)
        p['energy']=0.
        self.world.command('p',{'type':'heavy'})
        self.assertEqual(p['counter'],0.)
        self.assertEqual(self.world.pending[-1]['damage'],15*1.65)
        for _ in range(10):self.world.step(1/30)
        self.assertEqual([e['kind'] for e in self.world.events].count('counterstrike'),1)
        self.assertEqual(p['hp'],100.)

    def test_early_dodge_and_safe_zone_do_not_grant_counter(self):
        self.enemy.update(state='windup',timer=.64,attack_x=0,attack_z=2)
        self.world.command('p',{'type':'dodge'})
        self.assertEqual(self.player['counter'],0.)
        e=copy.deepcopy(self.enemy)
        x,z=ARCHIVE_ARENA
        e.update(id=KEEPER_ID,timer=.17,hazards=[{'shape':'ring','x':x,'z':z,'r':14.,'inner':6.}])
        self.assertFalse(imminent_hit(e,{'x':x,'z':z}))
        self.assertTrue(imminent_hit(e,{'x':x+9.,'z':z}))
