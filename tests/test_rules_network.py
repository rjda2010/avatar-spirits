"""Regression tests for 1.9: healing never revives, and one bad peer cannot stop a room."""
import json,math,os,socket,sys,time,unittest
from unittest.mock import patch
sys.path.insert(0,os.path.dirname(os.path.dirname(__file__)))
from player.progression import new_character,max_hp,validate_profile
from world.simulation import Simulation
from multiplayer.server import RoomServer
from multiplayer.client import RoomClient
from multiplayer.networking import decode,ProtocolError,room_code,decode_code,packet
from multiplayer.prediction import Predictor
from tests.test_game import wait


def down(sim,p):
    sim.damage_player(p,10_000,{})
    assert p['hp']==0 and p['down']>0


class DownedPlayersStayDown(unittest.TestCase):
    def setUp(self):
        self.s=Simulation()
        self.fire=self.s.add_player('fire',new_character('Fire','fire'))
        self.water=self.s.add_player('water',new_character('Water','water'))
        for e in self.s.enemies.values():e['hp']=0;e['respawn']=1e9
        self.water.update(x=self.fire['x']+2,z=self.fire['z'])

    def tick(self,n):
        for _ in range(n):self.s.step(1/30)

    def test_skill_point_does_not_revive(self):
        self.fire['character']['points']=1
        down(self.s,self.fire)
        self.s.command('fire',{'type':'skill','branch':'defense'})
        self.assertEqual(self.fire['hp'],0)
        self.assertEqual(self.fire['character']['skills']['defense'],0)
        self.assertEqual(self.fire['character']['points'],1)
        self.tick(5);self.assertEqual(self.fire['hp'],0)

    def test_offense_upgrade_preserves_existing_wounds(self):
        self.fire['character']['points']=1;self.fire['hp']=50.
        self.s.command('fire',{'type':'skill','branch':'offense'})
        self.assertEqual(self.fire['hp'],50.)

    def test_level_up_does_not_revive(self):
        down(self.s,self.fire)
        self.s.xp(self.fire,5000)
        self.assertGreater(self.fire['character']['level'],1)
        self.assertEqual(self.fire['hp'],0)

    def test_level_up_refills_an_active_character(self):
        self.fire['hp']=10.
        self.s.xp(self.fire,5000)
        self.assertEqual(self.fire['hp'],max_hp(self.fire['character']))

    def test_healing_rain_skips_downed_allies_but_heals_active_ones(self):
        self.water['character']['skills']['offense']=2
        third=self.s.add_player('third',new_character('Earth','earth'))
        third.update(x=self.water['x']-2,z=self.water['z'],hp=30.)
        down(self.s,self.fire)
        self.s.command('water',{'type':'input','mx':0,'mz':0,'yaw':0})
        self.s.command('water',{'type':'ultimate'})
        self.tick(30)
        self.assertEqual(self.fire['hp'],0,'a downed ally must wait for respawn')
        self.assertEqual(third['hp'],80.,'an active ally is still healed by 50')
        self.assertTrue(any(e['kind']=='heal' and e.get('player')=='third' for e in self.s.events))

    def test_tonic_does_not_revive(self):
        down(self.s,self.fire)
        tonics=self.fire['character']['inventory']['tonic']
        self.s.command('fire',{'type':'tonic'})
        self.assertEqual(self.fire['hp'],0);self.assertEqual(self.fire['character']['inventory']['tonic'],tonics)

    def test_normal_respawn_restores_full_health_at_haven(self):
        self.fire.update(x=-40.,z=30.)
        down(self.s,self.fire)
        self.fire['character']['points']=1
        self.s.command('fire',{'type':'skill','branch':'defense'})
        self.s.xp(self.fire,5000)
        self.tick(5*30+5)
        self.assertEqual(self.fire['hp'],max_hp(self.fire['character']))
        self.assertLess(math.hypot(self.fire['x'],self.fire['z']-2),1.)
        self.assertEqual(self.fire['down'],0.)

    def test_heal_helper_never_overheals(self):
        self.fire['hp']=95.
        self.assertEqual(self.s.heal(self.fire,50),5.)
        self.assertEqual(self.s.heal(self.fire,-3),0.)


class OldSavesStillLoad(unittest.TestCase):
    def test_1_8_1_character_and_world_round_trip(self):
        # Exact shape written by version 1.8.1.
        character={'uid':'889aac8a3d3a43cd8835d3c35e22ef73','name':'Wayfarer','element':'fire','level':1,'xp':0,'points':0,
                   'skills':{'offense':0,'defense':0,'mobility':0},'inventory':{'essence':0,'tonic':3,'relic':0},
                   'discovered':['haven'],'lore':[],'side_done':False,'side_active':False,'trim':0,'crossing':{'stage':'taro'}}
        world={'quest':{'started':False,'seals':[],'finished':False},'archive':{'started':False,'bells':[],'completed':False},'opened':[],'dead':[]}
        validate_profile(character)
        s=Simulation(json.loads(json.dumps(world)));p=s.add_player('local',character)
        self.assertEqual(p['hp'],max_hp(character))
        self.assertEqual(json.loads(json.dumps(s.persistent()))['quest'],world['quest'])


class DecoderTests(unittest.TestCase):
    def test_hostile_lines_raise_protocol_errors_only(self):
        for line in (b'['*200000,b'{"type":'+b'['*5000+b']'*5000+b'}',b'\xff\xfe',b'not json',b'[1,2]',b'{"no":"type"}',b'{"type":1}',b'x'*300000):
            with self.assertRaises(ProtocolError):decode(line)
        self.assertEqual(decode(b'{"type":"input","mx":1}')['mx'],1)

    def test_room_code_still_round_trips(self):
        code,nonce=room_code('192.168.4.20',47652)
        self.assertEqual(decode_code(code),('192.168.4.20',47652,nonce))


class RoomSurvivesBadPeers(unittest.TestCase):
    def setUp(self):
        self.server=RoomServer(host='127.0.0.1',port=0,advertise='127.0.0.1',persist=False).start()
        self.clients=[]

    def tearDown(self):
        for client in self.clients:client.close()
        self.server.stop()

    def raw(self,payload,hello=True):
        sock=socket.create_connection(('127.0.0.1',self.server.port),timeout=3)
        if hello:
            sock.sendall(packet({'type':'hello','nonce':self.server.nonce,'version':__import__('config').VERSION,
                                 'profile':new_character('Raw','air')}))
            time.sleep(.15)
        sock.sendall(payload)
        return sock

    def test_malformed_messages_drop_only_the_sender(self):
        friend=RoomClient(self.server.code,new_character('Friend','earth'));self.clients.append(friend)
        wait(lambda:friend.pid and friend.snapshot)
        hostile=[self.raw(b'['*200000+b'\n',hello=False),self.raw(b'\xff\xfe\n'),self.raw(b'{"type":'+b'['*3000+b'\n'),
                 self.raw(b'{"type":"skill","branch":{"a":[1]}}\n'),self.raw(b'{"type":"input","mx":1e999}\n')]
        time.sleep(.4)
        self.assertTrue(self.server.running);self.assertFalse(self.server.error)
        generation=friend.generation
        wait(lambda:friend.generation>generation+3)
        self.assertFalse(friend.error)
        # Four broken messages are dropped; an infinite movement value is merely ignored.
        self.assertEqual(len(friend.snapshot['players']),2)
        self.assertTrue(all(math.isfinite(p['x']) for p in self.server.sim.players.values()))
        for sock in hostile:sock.close()

    def test_unexpected_command_error_is_confined_to_one_peer(self):
        friend=RoomClient(self.server.code,new_character('Friend','earth'));self.clients.append(friend)
        victim=RoomClient(self.server.code,new_character('Victim','fire'));self.clients.append(victim)
        wait(lambda:friend.pid and victim.pid)
        original=self.server.sim.command
        def broken(pid,cmd):
            if cmd.get('type')=='interact':raise RuntimeError('simulated bug')
            return original(pid,cmd)
        with patch.object(self.server.sim,'command',broken):
            victim.send({'type':'interact'})
            wait(lambda:victim.error)
        self.assertTrue(self.server.running)
        generation=friend.generation
        wait(lambda:friend.generation>generation+2 and len(friend.snapshot['players'])==1)
        self.assertFalse(friend.error)

    def test_version_mismatch_and_unreachable_rooms_are_explained(self):
        with patch('multiplayer.client.VERSION','0.0.1'):
            old=RoomClient(self.server.code,new_character('Old','water'));self.clients.append(old)
            wait(lambda:old.error)
        self.assertEqual(old.error_code,'version')
        self.assertIn('0.0.1',old.error);self.assertIn(__import__('config').VERSION,old.error)
        probe=socket.socket();probe.bind(('127.0.0.1',0));port=probe.getsockname()[1];probe.close()
        code,_=room_code('127.0.0.1',port)
        lost=RoomClient(code,new_character('Lost','air'));self.clients.append(lost)
        wait(lambda:lost.error)
        self.assertEqual(lost.error_code,'unreachable');self.assertIn('niet bereikbaar',lost.error)

    def test_delta_snapshots_keep_every_event_and_full_state(self):
        a=RoomClient(self.server.code,new_character('A','fire'));b=RoomClient(self.server.code,new_character('B','water'))
        self.clients+= [a,b]
        wait(lambda:a.pid and b.pid and b.snapshot and len(b.snapshot['players'])==2)
        self.assertEqual(len(b.snapshot['items']),len(self.server.sim.items))
        first=self.server.sim.seq
        for _ in range(6):
            a.send({'type':'input','mx':0,'mz':0,'yaw':0});a.send({'type':'light'});time.sleep(.6)
        wait(lambda:sum(1 for e in b.snapshot['events'] if e['id']>first and e['kind']=='cast')>=6,timeout=6)
        ids=[e['id'] for e in b.snapshot['events']]
        self.assertEqual(ids,sorted(ids));self.assertEqual(len(ids),len(set(ids)))
        self.assertEqual(b.snapshot['players'][0]['character']['uid'] in (a.profile['uid'],b.profile['uid']),True)
        self.server.sim.opened.append('chest1')
        wait(lambda:'chest1' in b.snapshot['opened'])
        self.assertEqual(len(b.snapshot['items']),len(self.server.sim.items))

    def test_departure_is_immediate_and_rejoin_restores_progress(self):
        hero=new_character('Hero','earth')
        a=RoomClient(self.server.code,hero);b=RoomClient(self.server.code,new_character('B','air'))
        self.clients+= [a,b]
        wait(lambda:a.pid and b.pid and len(self.server.sim.players)==2)
        self.server.sim.players[a.pid]['character']['inventory']['relic']=4
        a.close();wait(lambda:len(self.server.sim.players)==1,timeout=1.)
        again=RoomClient(self.server.code,hero);self.clients.append(again)
        wait(lambda:again.pid and again.snapshot and any(p['id']==again.pid for p in again.snapshot['players']))
        me=next(p for p in again.snapshot['players'] if p['id']==again.pid)
        self.assertEqual(me['character']['inventory']['relic'],4)


class PredictionTests(unittest.TestCase):
    def test_replayed_inputs_match_the_authoritative_walk(self):
        server=Simulation();p=server.add_player('me',new_character('Me','air'))
        for e in server.enemies.values():e['hp']=0
        predictor=Predictor();snapshots=[]
        latency=4  # server applies an input four ticks after it is sent
        queue=[]
        drawn=None
        for tick in range(90):
            inp={'mx':math.sin(tick*.05),'mz':math.cos(tick*.05),'yaw':0.,'block':False}
            snap={**p,'character':p['character']}
            drawn=predictor.update(json.loads(json.dumps(snap)),tick,inp,1/30)
            queue.append(predictor.tag(inp))
            if len(queue)>latency:
                server.command('me',{'type':'input',**queue.pop(0)})
            server.step(1/30)
        # Let the server catch up with the same inputs, then compare.
        for cmd in queue:server.command('me',{'type':'input',**cmd});server.step(1/30)
        snap=json.loads(json.dumps({**p,'character':p['character']}))
        final=predictor.update(snap,999,{},1/30)
        self.assertLess(math.hypot(final[0]-p['x'],final[2]-p['z'])-math.hypot(predictor.offset[0],predictor.offset[2]),.05)
        self.assertLess(math.hypot(drawn[0]-p['x'],drawn[2]-p['z']),1.5)

    def test_prediction_stands_aside_when_down_or_gliding(self):
        server=Simulation();p=server.add_player('me',new_character('Me','fire'))
        predictor=Predictor()
        p['hp']=0
        self.assertEqual(predictor.update(dict(p),1,{'mx':1,'mz':0},1/30)[:3],(p['x'],p['y'],p['z']))


class GroveEncounterAndCombatTests(unittest.TestCase):
    def setUp(self):
        self.s=Simulation()
        for eid,e in self.s.enemies.items():
            if eid!='grove':e['hp']=0;e['respawn']=1e9

    def tick(self,n=1):
        for _ in range(n):self.s.step(1/30)

    def test_grove_guardian_telegraph_perfect_dodge_stagger_and_phases(self):
        p=self.s.add_player('a',new_character('Tester','fire'))
        g=self.s.enemies['grove']
        p.update(x=g['x']+2.,z=g['z']+6.)
        # Wait until the guardian begins a shaped windup.
        for _ in range(180):
            self.tick()
            if g['state']=='windup':break
        self.assertEqual(g['state'],'windup')
        self.assertTrue(g['hazards'])
        self.assertTrue(any(e['kind']=='windup' and e.get('enemy')=='grove' for e in self.s.events))
        # Advance into the white-hot perfect dodge window and dodge inside the shape.
        from world.combat import in_perfect_window, imminent_hit
        for _ in range(120):
            if in_perfect_window(g):break
            self.tick()
        self.assertTrue(imminent_hit(g,p))
        self.s.command('a',{'type':'dodge'})
        self.assertGreater(p['counter'],2.)
        self.assertEqual(p['cooldowns']['heavy'],0.)
        # Counterstrike interrupts the windup and staggers the guardian.
        yaw=math.atan2(g['x']-p['x'],g['z']-p['z'])
        self.s.command('a',{'type':'input','mx':0,'mz':0,'yaw':yaw})
        self.s.command('a',{'type':'heavy'})
        self.tick(15)
        self.assertEqual(g['state'],'stagger')
        self.assertTrue(g['vulnerable'])
        self.assertEqual(g['hazards'],[])
        # Vulnerable window deals 25% more damage.
        before=g['hp']
        self.s.hurt_enemy(g,20.,p,'water')
        self.assertAlmostEqual(before-g['hp'],25.,places=3)
        # Crossing half health triggers phase 2 cleanly.
        g['state']='idle';g['vulnerable']=False;g['hp']=g['max_hp']*.52
        self.s.hurt_enemy(g,40.,p,'water')
        self.assertEqual(g['phase'],2)
        self.assertEqual(g['state'],'phase_change')

    def test_elements_differ_and_feedback_events_fire(self):
        # Fire heavy burns; earth dodge gives brief shield; air dodge is fastest/furthest.
        from world.combat import DODGE
        self.assertGreater(DODGE['air']['dash'],DODGE['earth']['dash'])
        self.assertLess(DODGE['air']['cooldown'],DODGE['earth']['cooldown'])
        fire=self.s.add_player('f',new_character('F','fire'))
        earth=self.s.add_player('e',new_character('E','earth'))
        self.s.spawn_enemy('dummy',0.,6.,'brute')
        dummy=self.s.enemies['dummy']
        fire.update(x=0.,z=2.)
        self.s.command('f',{'type':'input','mx':0,'mz':0,'yaw':0.})
        self.s.command('f',{'type':'heavy'})
        self.tick(15)
        self.assertGreater(dummy.get('burn',0.),0.)
        hp_after_hit=dummy['hp']
        self.tick(30)
        self.assertLess(dummy['hp'],hp_after_hit,'fire burn ticks should continue dealing damage')
        # Earth dodge braces with brief stone shield; blocking emits a block event.
        self.s.command('e',{'type':'dodge'})
        self.assertGreaterEqual(earth['shield'],.4)
        earth['invuln']=0.;earth['block']=True
        self.s.damage_player(earth,30.,dummy)
        self.assertTrue(any(ev['kind']=='block' and ev['element']=='earth' for ev in self.s.events))
        # Whiffing an area attack while in combat emits a whiff event.
        fire.update(x=0.,z=2.);fire['cooldowns']['heavy']=0.;fire['energy']=100.
        self.s.command('f',{'type':'input','mx':0,'mz':0,'yaw':math.pi})
        self.s.command('f',{'type':'heavy'})
        self.tick(15)
        self.assertTrue(any(ev['kind']=='whiff' and ev['element']=='fire' for ev in self.s.events))

    def test_early_xp_pacing_and_first_briefing_once(self):
        p=self.s.add_player('a',new_character('New','air'))
        p.update(x=-4.,z=8.)
        self.s.interact(p)
        xp_after_first=p['character']['xp']
        self.assertGreater(xp_after_first,0)
        self.s.interact(p)
        self.assertEqual(p['character']['xp'],xp_after_first,'first briefing XP is awarded only once')
        self.s.spawn_enemy('w',0.,0.,'wisp');self.s.spawn_enemy('b',0.,0.,'brute')
        p.update(x=0.,z=0.,character={**p['character'],'xp':0,'level':1})
        self.s.hurt_enemy(self.s.enemies['w'],999.,p,'air');wisp_xp=p['character']['xp']
        p['character']['xp']=0;p['character']['level']=1
        self.s.hurt_enemy(self.s.enemies['b'],999.,p,'air');brute_xp=p['character']['xp']
        self.assertGreater(brute_xp,wisp_xp)


class ThreePlayerCoopTests(unittest.TestCase):
    def test_host_plus_two_clients_move_fight_disconnect_and_rejoin(self):
        server=RoomServer(host='127.0.0.1',port=0,advertise='127.0.0.1',persist=False).start()
        host_char=new_character('Host','fire');ally1_char=new_character('Ally1','water');ally2_char=new_character('Ally2','earth')
        clients=[]
        try:
            host=RoomClient(server.code,host_char)
            c1=RoomClient(server.code,ally1_char)
            c2=RoomClient(server.code,ally2_char)
            clients=[host,c1,c2]
            wait(lambda:all(c.pid and c.snapshot and len(c.snapshot['players'])==3 for c in clients))
            # All three move together.
            for idx,c in enumerate(clients):
                c.send({'type':'input','mx':1. if idx%2==0 else -1.,'mz':0.,'yaw':0.,'seq':1})
            time.sleep(.25)
            for c in clients:
                p=server.sim.players[c.pid]
                self.assertGreater(abs(p['x']),.5)
            # Fight a shared spirit together near the spawn point.
            server.sim.spawn_enemy('coop_spirit',0.,8.,'brute')
            for c in clients:
                p=server.sim.players[c.pid];p.update(x=0.,z=4.)
                c.send({'type':'input','mx':0.,'mz':0.,'yaw':0.,'seq':2})
                c.send({'type':'light'})
            wait(lambda:all(any(e['id']=='coop_spirit' and e['hp']<e['max_hp'] for e in c.snapshot['enemies']) for c in clients))
            # Client 2 disconnects cleanly and reconnects with progress preserved.
            server.sim.players[c2.pid]['character']['inventory']['relic']=3
            c2.close()
            wait(lambda:len(server.sim.players)==2 and all(len(c.snapshot['players'])==2 for c in (host,c1)))
            c2_again=RoomClient(server.code,ally2_char);clients.append(c2_again)
            wait(lambda:c2_again.pid and c2_again.snapshot and len(c2_again.snapshot['players'])==3)
            rejoined=next(p for p in c2_again.snapshot['players'] if p['id']==c2_again.pid)
            self.assertEqual(rejoined['character']['inventory']['relic'],3)
        finally:
            for c in clients:c.close()
            server.stop()
        self.assertFalse(server.error)


if __name__=='__main__':unittest.main(verbosity=2)
