import copy
import unittest
from pathlib import Path
import tempfile
from unittest.mock import patch
from multiplayer.server import RoomServer

from player.continuity import reconcile, record_change
from player.progression import new_character, award
from world import gardens, starfall
from world.objectives import SHRINES, objectives
from world.simulation import Simulation


class ContinuityTests(unittest.TestCase):
    def setUp(self):
        self.room = new_character('Luz','water')
        self.local = copy.deepcopy(self.room)

    def test_solo_completion_does_not_forfeit_or_duplicate_rewards(self):
        c = self.local
        c.update(star_post=starfall.DONE, gardens=gardens.COMPLETE)
        c['lore'].append('lore3')
        c['inventory']['relic'] += 4
        award(c,480)
        c['skills']['offense'] = 1
        c['points'] -= 1
        merged = reconcile(self.room,c)
        for key in ('level','xp','points','skills','inventory','lore','gardens','star_post'):
            self.assertEqual(merged[key],c[key])
        self.assertEqual(reconcile(merged,c),merged)

    def test_spent_ingredients_are_not_refunded_on_reentry(self):
        self.room.update(gardens=6,revision=19)
        self.room['inventory'].update(essence=4,relic=0)
        c = copy.deepcopy(self.room)
        c['inventory'].update(essence=0,relic=1)
        record_change(c,self.room)
        self.assertEqual(c['revision'],20)
        merged = reconcile(self.room,c)
        self.assertEqual(merged['inventory'],c['inventory'])
        self.assertEqual(reconcile(merged,self.room)['inventory'],c['inventory'])
        record_change(c,merged)
        self.assertEqual(c['revision'],20)

    def test_stale_character_cannot_change_element_or_erase_skills(self):
        self.room['skills']['defense']=1
        self.local['points']=1
        self.assertEqual(reconcile(self.room,self.local)['skills']['defense'],1)
        self.local['element']='fire'
        with self.assertRaises(ValueError):
            reconcile(self.room,self.local)

    def test_room_save_recovery_is_transactional(self):
        with tempfile.TemporaryDirectory() as tmp, patch('multiplayer.server.DATA_ROOT',Path(tmp)):
            def host():
                return RoomServer(host='127.0.0.1',port=0,advertise='127.0.0.1')
            server = host()
            path = server.saved_path
            try:
                player = server.sim.add_player('host',self.room)
                player['character']['inventory']['relic'] = 7
                server.save()
                server.sim.quest['started'] = True
                server.save()
            finally:
                server.listener.close()
                server.selector.close()
            path.write_bytes(b'{')
            recovered = host()
            try:
                self.assertTrue(recovered.recovery_notice)
                self.assertFalse(recovered.sim.quest['started'])
                self.assertEqual(recovered.room_profile(self.room)['inventory']['relic'],7)
                self.assertEqual(path.read_bytes(),b'{')
                recovered.save()
                self.assertTrue(list(path.parent.glob('multiplayer_world.json.corrupt-*')))
            finally:
                recovered.listener.close()
                recovered.selector.close()

    def test_pins_never_replace_the_story(self):
        sim=Simulation()
        player = sim.add_player('local',self.local)
        friend = sim.add_player('friend',new_character('Pip','air'))
        sim.quest['started']=True
        for seals in ([],list(SHRINES)):
            sim.quest['seals']=seals
            friend.pop('shared_pin',None)
            target=objectives(sim.snapshot(),player['character'])['story']
            friend['shared_pin']=(12,33)
            choices=objectives(sim.snapshot(),player['character'],(-10,6))
            self.assertEqual(choices['story'],target)
            self.assertEqual(choices['party:friend'].position,(12,33))
            self.assertEqual(choices['pin'].position,(-10,6))
