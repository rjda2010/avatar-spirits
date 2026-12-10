import copy
import unittest
from world import crossing
from world.simulation import Simulation
from world.objectives import objectives
from player.progression import new_character, validate_profile
from multiplayer.server import RoomServer


class CrossingTests(unittest.TestCase):
    def setUp(self):
        self.sim=Simulation()
        self.p=self.sim.add_player('a',new_character('Reiziger','air'))

    def cmd(self,kind,**args):
        self.sim.command('a',{'type':kind,**args})

    def visit(self):
        current=crossing.stage(self.p['character'])
        x,z=crossing.point(current)
        self.p.update(x=x,z=z)
        self.cmd('ferry_visit')
        return self.sim.events[-1].get('scene')

    def reply(self,scene,answer='continue'):
        self.cmd('ferry_reply',scene=scene,answer=answer)

    def until(self,current):
        while crossing.stage(self.p['character'])!=current:
            scene=self.visit()
            if scene=='signal':
                for note in crossing.SIGNAL:self.reply(scene,note)
            elif scene=='wreck':
                for clue in (*crossing.EVIDENCE,'continue'):self.reply(scene,clue)
            else:self.reply(scene)

    def test_bench_keeps_both_discoveries_in_either_order(self):
        self.until('wreck')
        self.visit();self.reply('wreck','glass');self.reply('wreck')
        self.assertNotIn('clues',self.p['character']['crossing'])
        self.reply('wreck','lift');self.reply('wreck','glass')
        self.cmd('ferry_leave')
        record=copy.deepcopy(self.p['character'])
        validate_profile(record)
        self.sim=Simulation();self.p=self.sim.add_player('a',record);self.visit()
        self.assertEqual(self.p['character']['crossing']['clues'],['lift','glass'])
        self.reply('wreck');self.assertEqual(crossing.stage(self.p['character']),'wreck')
        self.reply('wreck','count');self.reply('wreck')
        self.assertEqual(crossing.stage(self.p['character']),'orin')

    def test_missing_record_and_early_cancel_preserve_old_save(self):
        self.sim.quest['finished']=True
        self.assertNotIn('crossing',self.p['character'])
        self.assertEqual(self.visit(),'sena')
        self.cmd('ferry_leave')
        self.reply('sena')
        self.assertNotIn('crossing',self.p['character'])
        self.assertIn('Nahl',crossing.scene_pages('sena',self.sim.quest,{})[0][1])
        self.assertEqual(objectives(self.sim.snapshot(),self.p['character'])['crossing'].position,(-4.,8.))

    def test_dialogue_requires_right_actor_and_location(self):
        self.reply('sena')
        self.assertNotIn('crossing',self.p['character'])
        self.visit();self.p['x']=100
        self.reply('sena')
        self.assertEqual(crossing.stage(self.p['character']),'sena')
        self.visit();self.reply('sena');self.reply('sena')
        self.assertEqual(crossing.stage(self.p['character']),'taro')

    def test_signal_retry_and_separate_players(self):
        ally=self.sim.add_player('b',new_character('Ander','water'))
        self.until('signal')
        self.visit();self.reply('signal','high')
        self.assertEqual(self.p['ferry_beats'],0)
        self.reply('signal','low');self.reply('signal','high')
        self.assertEqual(self.p['ferry_beats'],0)
        for note in crossing.SIGNAL:self.reply('signal',note)
        self.assertEqual(crossing.stage(self.p['character']),'choice')
        self.assertEqual(crossing.stage(ally['character']),'sena')
        self.assertEqual(crossing.point('choice'),next((n['x'],n['z']) for n in crossing.cast(self.p['character']) if n['id']=='sena'))

    def finish(self,result):
        self.until('choice')
        self.visit();self.reply('choice','continue')
        self.assertEqual(crossing.stage(self.p['character']),'choice')
        self.reply('choice',result)
        self.reply(self.visit())
        return self.p['character']

    def test_night_ferry_crosses_both_directions_after_reload(self):
        char=copy.deepcopy(self.finish('watch'))
        self.sim=Simulation(self.sim.persistent());self.p=self.sim.add_player('a',char)
        self.p.update(x=crossing.LANDING[0],z=crossing.LANDING[1]);self.cmd('interact')
        self.cmd('jump');self.assertEqual(self.p['vy'],0.)
        for bank in (crossing.FAR_BANK,crossing.LANDING):
            for _ in range(170):self.sim.step(1/30)
            self.assertIsNone(self.p['ferry_trip']);self.assertTrue(crossing.nearby(self.p,bank,.2))
            self.cmd('interact')

    def test_lights_have_repeatable_launch_and_single_reward(self):
        c=self.finish('names')
        before=copy.deepcopy(c)
        self.p.update(x=crossing.LANDING[0],z=crossing.LANDING[1])
        self.cmd('interact');self.assertEqual(self.p['ferry_lights'],self.sim.time)
        self.reply('home_names');self.assertEqual(c,before)
        self.assertTrue(crossing.valid(c['crossing']))

    def test_personal_journal_and_hair_survive_room_reentry(self):
        old=copy.deepcopy(self.p['character'])
        self.cmd('haircut',style='plaits')
        c=self.finish('names')
        dummy=RoomServer.__new__(RoomServer);dummy.profiles={c['uid']:old}
        restored=dummy.room_profile(c)
        self.assertEqual(restored['crossing'],c['crossing'])
        self.assertEqual(restored['haircut'],'plaits')
        old.update(crossing={'stage':'home','ending':'other'})
        with self.assertRaises(ValueError):validate_profile(old)

    def test_original_quests_can_be_tracked_midchapter(self):
        self.until('taro');self.cmd('ferry_track',active=False)
        self.p.update(x=6.,z=15.);self.cmd('interact')
        self.assertTrue(self.p['character']['side_active'])
        self.assertEqual(self.sim.events[-1]['kind'],'dialogue')

    def test_room_combines_mid_inspection_clues(self):
        profile={'crossing':{'stage':'wreck','clues':['lift','count']}}
        crossing.merge_checkpoint(profile,{'crossing':{'stage':'wreck','clues':['lift','glass']}})
        self.assertEqual(profile['crossing']['clues'],['lift','count','glass'])
        crossing.merge_checkpoint(profile,{'crossing':{'stage':'taro'}})
        self.assertEqual(profile['crossing']['stage'],'wreck')
