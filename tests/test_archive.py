import math
import unittest

from player.progression import new_character
from world.archive import ARCHIVE_MEMORY, KEEPER_ID, KEEPER_HEALTH, inside_hazard
from world.objectives import NPC_BY_ID, objectives
from world.simulation import Simulation
from world.terrain import ARCHIVE_ARENA, ARCHIVE_BELLS, ARCHIVE_CACHE, ARCHIVE_ENTRY, height


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.world = Simulation({'quest':{'started':True,'seals':['grove','frost','ember'],'finished':True},
                                 'dead':['grove','frost','ember','rift']})
        self.player = self.world.add_player('local',new_character('Reader','water'))

    def move(self, point, player=None):
        x,z=point
        player=self.player if player is None else player
        player.update(x=x,z=z,y=height(x,z))

    def interact(self):
        self.world.command('local',{'type':'interact'})

    def start_chapter(self):
        sena=NPC_BY_ID['sena']
        self.move((sena['x'],sena['z']))
        self.interact()

    def ring(self, index):
        bell=ARCHIVE_BELLS[index]
        self.move((bell['x'],bell['z']))
        self.interact()

    def start_battle(self):
        self.start_chapter()
        for index in range(3):
            self.ring(index)
        self.move((ARCHIVE_ARENA[0]+8,ARCHIVE_ARENA[1]))
        return self.world.enemies[KEEPER_ID]

    def test_legacy_world_and_bell_checkpoints(self):
        self.world.command('local',{'type':'travel','id':'archive'})
        self.assertEqual((self.player['x'],self.player['z']),(0,2))
        self.start_chapter()
        self.world.command('local',{'type':'travel','id':'archive'})
        self.assertEqual((self.player['x'],self.player['z']),ARCHIVE_ENTRY)
        self.world.step(1/30)
        self.assertIn('archive',self.player['character']['discovered'])
        self.ring(0)
        self.ring(0)
        self.assertEqual(self.world.archive.bells,['reed'])
        self.assertEqual(objectives(self.world.snapshot(),self.player['character'])['story'].title,'Silt Bell')
        checkpoint=self.world.persistent()
        self.world=Simulation(checkpoint)
        self.player=self.world.add_player('local',self.player['character'])
        self.ring(1)
        self.ring(2)
        self.assertIn(KEEPER_ID,self.world.enemies)
        self.assertIn(KEEPER_ID,Simulation(self.world.persistent()).enemies)

    def test_all_phases_reward_and_character_specific_cosmetic(self):
        keeper=self.start_battle()
        def wait_for_opening():
            self.player['invuln']=10.
            for _ in range(130):
                if not keeper['guarded']:return
                self.world.step(1/30)
            self.fail('The keeper never opened its guard')

        for phase,hp in ((2,640),(3,320)):
            self.world.hurt_enemy(keeper,9999,self.player,'water')
            self.assertEqual(keeper['hp'],hp+1)
            wait_for_opening()
            self.world.hurt_enemy(keeper,9999,self.player,'water')
            self.assertEqual((keeper['phase'],keeper['hp'],keeper['state']),(phase,hp,'phase_change'))
            self.world.hurt_enemy(keeper,9999,self.player,'water')
            self.assertEqual(keeper['hp'],hp)
            for _ in range(48):
                self.world.step(1/30)
        wait_for_opening()
        self.world.hurt_enemy(keeper,9999,self.player,'water')
        self.assertTrue(self.world.archive.completed)
        self.assertNotIn(KEEPER_ID,Simulation(self.world.persistent()).enemies)
        self.move(ARCHIVE_CACHE)
        self.interact()
        character=self.player['character']
        self.assertIn(ARCHIVE_MEMORY,character['lore'])
        before=character['inventory']['tonic']
        self.interact()
        self.assertEqual(character['inventory']['tonic'],before)
        self.world.command('local',{'type':'archive_mantle'})
        self.assertTrue(character['archive_mantle'])
        self.world.command('local',{'type':'archive_mantle'})
        self.assertFalse(character['archive_mantle'])
        other=self.world.add_player('other',new_character('Friend','earth'))
        self.world.command('other',{'type':'archive_mantle'})
        self.assertNotIn('archive_mantle',other['character'])
        self.move(ARCHIVE_CACHE,other)
        self.world.command('other',{'type':'interact'})
        self.assertIn(ARCHIVE_MEMORY,other['character']['lore'])

    def test_wipe_restarts_encounter_at_entrance_without_losing_bells(self):
        keeper=self.start_battle()
        self.world.hurt_enemy(keeper,55,self.player,'water')
        self.world.damage_player(self.player,999,keeper)
        for _ in range(161):
            self.world.step(1/30)
        self.assertEqual((self.player['x'],self.player['z']),ARCHIVE_ENTRY)
        self.assertEqual(len(self.world.archive.bells),3)
        self.assertEqual(self.world.enemies[KEEPER_ID]['hp'],KEEPER_HEALTH)

    def test_hazard_shapes_leave_safe_space(self):
        ring={'shape':'ring','x':0.,'z':0.,'inner':6.,'r':14.}
        self.assertFalse(inside_hazard(0,0,ring))
        self.assertTrue(inside_hazard(9,0,ring))
        self.assertFalse(inside_hazard(15,0,ring))
        lane={'shape':'lane','x':0.,'z':0.,'angle':math.pi/2,'width':2.,'length':15.}
        self.assertTrue(inside_hazard(12,1,lane))
        self.assertFalse(inside_hazard(12,3,lane))
        self.assertFalse(inside_hazard(16,1,lane))
