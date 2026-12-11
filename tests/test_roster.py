import copy, tempfile, unittest, time
from pathlib import Path
from unittest.mock import patch
from player.progression import new_character,max_hp,save_profile,load_profile
from player.roster import load_roster,load_roster_state,save_roster,remember
from world.simulation import Simulation
from multiplayer.server import RoomServer
from multiplayer.client import RoomClient
from tests.test_game import wait

class RosterTests(unittest.TestCase):
    def test_missing_active_file_recovers_last_played_slot(self):
        with tempfile.TemporaryDirectory() as folder,patch('player.progression.SAVE_DIR',Path(folder)):
            roster=[new_character(el,el) for el in ('air','water','earth','fire')]
            save_roster(roster,roster[2])
            restored,active=load_roster_state(load_profile())
            self.assertEqual(restored,roster)
            self.assertEqual(active,roster[2])
            self.assertIsNot(active,restored[2])

    def test_legacy_migration_and_independent_saves(self):
        with tempfile.TemporaryDirectory() as folder,patch('player.progression.SAVE_DIR',Path(folder)):
            fire=new_character('Original','fire');fire.update(level=7,xp=123);fire['inventory']['relic']=4;save_profile(fire)
            roster=load_roster(load_profile());self.assertEqual(roster,[fire])
            water=new_character('River','water');remember(roster,water);save_roster(roster,water);save_profile(water)
            restored=load_roster(load_profile());self.assertEqual(len(restored),2);self.assertEqual(restored[0],fire)
            self.assertEqual(load_profile()['uid'],water['uid'])
            changed=copy.deepcopy(fire);changed['element']='air'
            with self.assertRaises(ValueError):remember(roster,changed)
    def test_four_slots_and_corrupt_roster_not_silently_replaced(self):
        roster=[]
        for el in ('fire','water','earth','air'):remember(roster,new_character(el,el))
        with self.assertRaises(ValueError):remember(roster,new_character('Fifth','fire'))
        with tempfile.TemporaryDirectory() as folder,patch('player.progression.SAVE_DIR',Path(folder)):
            path=Path(folder)/'characters.json';path.write_text('damaged')
            with self.assertRaises(ValueError):load_roster()
            self.assertEqual(path.read_text(),'damaged')
    def test_switch_keeps_location_world_health_and_cooldowns(self):
        s=Simulation();fire=new_character('Fire','fire');p=s.add_player('p',fire);p['hp']=40;p['energy']=28;p['cooldowns']['heavy']=2.1
        s.quest['started']=True;s.opened=['chest1'];water=new_character('Water','water');water['level']=8
        before=(p['x'],p['y'],p['z']);previous=s.switch_player('p',water)
        self.assertEqual(previous,fire);self.assertEqual(p['id'],'p');self.assertEqual((p['x'],p['y'],p['z']),before)
        self.assertAlmostEqual(p['hp']/max_hp(water),.4);self.assertEqual(p['energy'],28);self.assertEqual(p['cooldowns']['heavy'],2.1)
        self.assertTrue(s.quest['started']);self.assertEqual(s.opened,['chest1']);self.assertEqual(p['character']['element'],'water')
    def test_threat_death_and_duplicate_character_rejected(self):
        s=Simulation();p=s.add_player('p',new_character('Fire','fire'));other=new_character('Water','water')
        s.spawn_enemy('nearby',p['x']+2,p['z'],'stalker')
        with self.assertRaises(ValueError):s.switch_player('p',other)
        s.enemies['nearby']['hp']=0;p['hp']=0
        with self.assertRaises(ValueError):s.switch_player('p',other)
        p['hp']=100;s.add_player('friend',other)
        with self.assertRaises(ValueError):s.switch_player('p',other)
    def test_multiplayer_switch_broadcast_and_authoritative_return(self):
        server=RoomServer(host='127.0.0.1',port=0,advertise='127.0.0.1',persist=False).start()
        fire=new_character('Fire','fire');water=new_character('Water','water');clients=[]
        try:
            a=RoomClient(server.code,fire);b=RoomClient(server.code,new_character('Friend','earth'));clients=[a,b]
            wait(lambda:a.pid and b.pid and b.snapshot and len(b.snapshot['players'])==2)
            server.sim.players[a.pid]['character']['inventory']['relic']=9
            a.send({'type':'switch_character','profile':water})
            wait(lambda:b.snapshot and any(p['id']==a.pid and p['character']['uid']==water['uid'] for p in b.snapshot['players']))
            ack=wait(lambda:not a.updates.empty());reply=a.updates.get_nowait();self.assertEqual(reply['previous']['inventory']['relic'],9)
            a.send({'type':'switch_character','profile':fire})
            wait(lambda:any(p['id']==a.pid and p['character']['uid']==fire['uid'] for p in b.snapshot['players']))
            self.assertEqual(server.sim.players[a.pid]['character']['inventory']['relic'],9)
            server.sim.spawn_enemy('near',1,2,'wisp');a.send({'type':'switch_character','profile':water})
            wait(lambda:any(e.get('type')=='switch_denied' for e in drain(a.updates)))
            self.assertFalse(a.error);self.assertEqual(server.sim.players[a.pid]['character']['uid'],fire['uid'])
        finally:
            for client in clients:client.close()
            server.stop()

def drain(q):
    result=[]
    while not q.empty():result.append(q.get_nowait())
    return result

if __name__=='__main__':unittest.main()
