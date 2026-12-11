import copy,json,math,os,socket,sys,time,unittest
sys.path.insert(0,os.path.dirname(os.path.dirname(__file__)))
from player.animation import BendingAnimator,DURATIONS
from player.progression import new_character,award,needed,max_hp
from world.simulation import Simulation
from world.terrain import height,LANDMARKS,PROPS,blocked
from multiplayer.server import RoomServer
from multiplayer.client import RoomClient
from multiplayer.networking import room_code,decode_code

def wait(fn,timeout=4):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        value=fn()
        if value:return value
        time.sleep(.02)
    raise AssertionError('Condition timed out')

class GameplayTests(unittest.TestCase):
    def setUp(self):
        self.s=Simulation();self.p=self.s.add_player('a',new_character('Test','fire'))
    def tick(self,n=30):
        for _ in range(n):self.s.step(1/30)
    def test_movement_and_obstacle(self):
        self.s.command('a',{'type':'input','mx':1,'mz':0,'yaw':math.pi/2});self.tick();self.assertGreater(self.p['x'],5)
        kind,x,z,scale,_=PROPS[0];self.assertTrue(blocked(x,z))
        self.p.update(x=204.9,z=180);self.tick(120);self.assertLessEqual(self.p['x'],205)
    def test_jump_and_land(self):
        self.s.command('a',{'type':'jump'});self.tick(8);self.assertGreater(self.p['y'],height(self.p['x'],self.p['z'])+.5);self.tick(60);self.assertAlmostEqual(self.p['y'],height(self.p['x'],self.p['z']))
    def test_all_four_arts_damage_and_cooldown(self):
        for el in ('fire','water','earth','air'):
            s=Simulation();p=s.add_player('p',new_character(el,el));s.command('p',{'type':'input','mx':0,'mz':0,'yaw':0});s.enemies={};s.spawn_enemy('target',0,9,'brute')
            s.command('p',{'type':'light'});s.command('p',{'type':'light'});self.assertEqual(len(s.pending),1)
            for _ in range(20):s.step(1/30)
            self.assertLess(s.enemies['target']['hp'],130,el)
            self.assertEqual(p['character']['element'],el)
    def test_early_light_press_chains_once_at_the_normal_cooldown(self):
        for element in ('fire','water','earth','air'):
            with self.subTest(element=element):
                sim=Simulation()
                p=sim.add_player('p',new_character('Test',element))
                sim.enemies.clear()
                sim.command('p',{'type':'light'})
                sim.command('p',{'type':'light'})
                self.assertFalse(p['light_queued'])
                for stage in (2,3):
                    while p['cooldowns']['light']>.14:
                        sim.step(1/30)
                    for _ in range(4):
                        sim.command('p',{'type':'light'})
                    self.assertTrue(p['light_queued'])
                    while p['cooldowns']['light']>1/30:
                        sim.step(1/30)
                        self.assertEqual(p['combo'],stage-1)
                    sim.step(1/30)
                    self.assertEqual(p['combo'],stage)
                    self.assertFalse(p['light_queued'])
                for _ in range(17):
                    sim.step(1/30)
                self.assertEqual(p['action_serial'],3)
                casts=[e for e in sim.events if e['kind']=='cast']
                self.assertEqual(len(casts),3)
                damage=15 * (1.3 if element=='earth' else 1)
                self.assertAlmostEqual(sim.projectiles[-1]['damage'],damage*1.5)
                final_shot=sim.projectiles[-1]
                sim.spawn_enemy('target',final_shot['x'],final_shot['z']+.4,'brute')
                sim.step(1/30)
                hit=next(e for e in reversed(sim.events) if e['kind']=='hit')
                self.assertTrue(hit['finisher'])

    def test_queued_light_clears_on_dodge_loss_of_control_and_character_switch(self):
        for interrupt in ('dodge','menu','switch','knockdown'):
            with self.subTest(interrupt=interrupt):
                sim=Simulation()
                p=sim.add_player('p',new_character('Test','fire'))
                sim.enemies.clear()
                sim.command('p',{'type':'light'})
                for _ in range(7):
                    sim.step(1/30)
                sim.command('p',{'type':'light'})
                self.assertTrue(p['light_queued'])
                if interrupt=='menu':
                    sim.command('p',{'type':'input','cancel_queued':True})
                elif interrupt=='switch':
                    sim.switch_player('p',new_character('Second','earth'))
                elif interrupt=='knockdown':
                    sim.damage_player(p,1000,{})
                else:
                    sim.command('p',{'type':'dodge'})
                for _ in range(20):
                    sim.step(1/30)
                self.assertFalse(p['light_queued'])
                self.assertEqual(len([e for e in sim.events if e['kind']=='cast']),1)
    def test_every_heavy_art_and_utility(self):
        for el in ('fire','water','earth','air'):
            s=Simulation();p=s.add_player('p',new_character(el,el));s.enemies={}
            s.spawn_enemy('one',0,6,'brute');s.spawn_enemy('two',0,9,'brute');s.command('p',{'type':'input','mx':0,'mz':0,'yaw':0})
            s.command('p',{'type':'heavy'})
            for _ in range(15):s.step(1/30)
            self.assertLess(s.enemies['one']['hp'],130,el);self.assertLess(s.enemies['two']['hp'],130,el)
            p['hp']=40;s.command('p',{'type':'ability'})
            if el in ('earth','water'):self.assertGreater(p['shield'],0)
            else:
                before=p['z']
                for _ in range(12):s.step(1/30)
                self.assertGreater(abs(p['z']-before),3)
    def test_damaged_profiles_rejected(self):
        profile=new_character('Bad','fire');del profile['inventory']
        with self.assertRaises(ValueError):self.s.add_player('bad',profile)
    def test_regular_spirits_return_away_from_players(self):
        e=self.s.enemies['spirit0'];self.s.hurt_enemy(e,999,self.p,'fire');e['respawn']=.01;self.p.update(x=180,z=180);self.s.step(1/30);self.assertEqual(e['hp'],e['max_hp'])
    def test_heavy_guard_heal_and_dodge(self):
        self.p['character']['element']='water';self.p['hp']=40;self.s.command('a',{'type':'ability'});self.assertEqual(self.p['hp'],62);self.assertGreater(self.p['shield'],0)
        self.p['shield']=0;self.s.command('a',{'type':'dodge'});self.s.damage_player(self.p,50,{});self.assertEqual(self.p['hp'],62)
    def test_block_reduces_damage(self):
        self.p['block']=True;self.s.damage_player(self.p,40,{});self.assertGreater(self.p['hp'],90)
    def test_tonic_consumed_only_when_it_restores_health(self):
        inventory=self.p['character']['inventory']
        for hp in (100,0):
            self.p['hp']=hp
            self.s.command('a',{'type':'tonic'})
            self.assertEqual((self.p['hp'],inventory['tonic']),(hp,3))
        self.p['hp']=92
        self.s.command('a',{'type':'tonic'})
        self.assertEqual((self.p['hp'],inventory['tonic']),(100,2))
        self.assertEqual(self.s.events[-1]['value'],8)
    def test_level_50_and_skill_validation(self):
        award(self.p['character'],10000000);self.assertEqual(self.p['character']['level'],50);self.assertEqual(self.p['character']['points'],49)
        for _ in range(5):self.s.command('a',{'type':'skill','branch':'offense'})
        self.assertEqual(self.p['character']['skills']['offense'],3);self.assertEqual(self.p['character']['points'],46)
        self.s.command('a',{'type':'skill','branch':'fake'});self.assertEqual(self.p['character']['points'],46)
    def test_locked_advanced_art_and_energy(self):
        self.s.command('a',{'type':'ultimate'});self.assertEqual(self.p['energy'],100)
        self.p['character']['skills']['offense']=2;self.s.command('a',{'type':'ultimate'});self.assertEqual(self.p['energy'],55);self.assertGreater(self.p['cooldowns']['ultimate'],0)
    def test_shared_quest_to_ending_and_save_roundtrip(self):
        b=self.s.add_player('b',new_character('Friend','earth'))
        for lid in ('grove','frost','ember'):
            lm=next(x for x in LANDMARKS if x['id']==lid);self.p.update(x=lm['x'],z=lm['z']);b.update(x=lm['x'],z=lm['z']);self.s.hurt_enemy(self.s.enemies[lid],9999,self.p,'fire');self.s.command('a',{'type':'interact'})
        self.assertEqual(len(self.s.quest['seals']),3);self.assertGreater(b['character']['xp']+b['character']['level']*100,100)
        self.s.hurt_enemy(self.s.enemies['rift'],9999,self.p,'fire');self.assertTrue(self.s.quest['finished'])
        restored=Simulation(json.loads(json.dumps(self.s.persistent())));self.assertTrue(restored.quest['finished']);self.assertEqual(restored.enemies['rift']['hp'],0)
    def test_side_quest_reward_once(self):
        self.p.update(x=6,z=15);c=self.p['character'];self.s.interact(self.p);self.assertTrue(c['side_active']);c['inventory']['essence']=5;self.s.interact(self.p);self.assertTrue(c['side_done']);self.assertEqual(c['inventory']['tonic'],6);self.s.interact(self.p);self.assertEqual(c['inventory']['tonic'],6)
    def test_chest_is_shared_and_not_duplicated(self):
        item=next(x for x in self.s.items if x['kind']=='chest');self.p.update(x=item['x'],z=item['z']);self.s.interact(self.p);self.assertIn(item['id'],self.s.opened);amount=self.p['character']['inventory']['relic'];self.s.interact(self.p);self.assertEqual(amount,self.p['character']['inventory']['relic'])
    def test_death_returns_without_losing_progress(self):
        self.s.damage_player(self.p,999,{});self.assertEqual(self.p['hp'],0);self.tick(160);self.assertGreater(self.p['hp'],0);self.assertLess(abs(self.p['x']),1)
    def test_nan_input_rejected(self):
        self.s.command('a',{'type':'input','mx':float('nan')});self.tick();self.assertTrue(math.isfinite(self.p['x']))
    def test_duplicate_identity_rejected(self):
        with self.assertRaises(ValueError):self.s.add_player('b',copy.deepcopy(self.p['character']))

class AnimationTests(unittest.TestCase):
    def test_every_element_has_finite_continuous_full_body_poses(self):
        for el in ('fire','water','earth','air'):
            p=Simulation().add_player('p',new_character('Test',el))
            for action,duration in DURATIONS.items():
                p.update(action=action,anim_length=duration)
                previous=None
                for i in range(61):
                    p['anim']=duration*(1-i/60)
                    pose=BendingAnimator.sample(p,i/60)
                    for side in (-1,1):
                        j=pose.joints[side]
                        for point in j.values():self.assertTrue(all(math.isfinite(v) for v in pose.point(point)))
                        for a,b,length in [('shoulder','elbow',.40),('elbow','hand',.36),('hip','knee',.56),('knee','ankle',.55)]:
                            self.assertAlmostEqual(math.dist(j[a],j[b]),length,places=5)
                    hand=pose.point(pose.joints[1]['hand'])
                    if previous and i<60:self.assertLess(math.dist(hand,previous),.55,(el,action,i))
                    previous=hand
    def test_cancelled_windup_does_not_deal_damage(self):
        s=Simulation();p=s.add_player('p',new_character('Test','earth'));s.command('p',{'type':'light'});self.assertEqual(len(s.pending),1)
        s.command('p',{'type':'dodge'})
        for _ in range(10):s.step(1/30)
        self.assertEqual(len(s.projectiles),0)

class NetworkTests(unittest.TestCase):
    def test_room_codes(self):
        for ip in ('127.0.0.1','192.168.1.42','10.8.0.2'):
            code,nonce=room_code(ip,47652);self.assertEqual(decode_code(code),(ip,47652,nonce))
        with self.assertRaises(ValueError):decode_code('bad')
    def test_four_clients_movement_combat_shared_quests_late_join_and_disconnect(self):
        server=RoomServer(host='127.0.0.1',port=0,advertise='127.0.0.1',persist=False).start();clients=[]
        try:
            for i,el in enumerate(('fire','water','earth','air')):clients.append(RoomClient(server.code,new_character('Friend'+str(i),el)))
            wait(lambda:all(c.pid and c.snapshot and len(c.snapshot['players'])==4 for c in clients))
            c=clients[0];p=server.sim.players[c.pid];before=p['x'];c.send({'type':'input','mx':1,'mz':0,'yaw':math.pi/2});time.sleep(.25);self.assertGreater(p['x'],before+1)
            # No input packets: the server must stop a disconnected/frozen controller.
            time.sleep(.7);x=p['x'];time.sleep(.15);self.assertAlmostEqual(x,p['x'])
            c.send({'type':'light'});wait(lambda:any(e['kind']=='cast' for e in clients[1].snapshot['events']))
            server.sim.quest['started']=True;server.sim.quest['seals']=['grove'];wait(lambda:all(x.snapshot['quest']['seals']==['grove'] for x in clients))
            server.sim.damage_player(p,20,{});wait(lambda:next(x for x in clients[2].snapshot['players'] if x['id']==c.pid)['hp']<100)
            rejected=RoomClient(server.code,new_character('Fifth','fire'));wait(lambda:rejected.error);self.assertIn('full',rejected.error);rejected.close()
            clients[-1].close();wait(lambda:len(server.sim.players)==3)
            late=RoomClient(server.code,new_character('Late','air'));clients.append(late);wait(lambda:late.snapshot and late.snapshot['quest']['seals']==['grove'])
        finally:
            for client in clients:client.close()
            server.stop()
        self.assertFalse(server.running);self.assertFalse(server.error)

if __name__=='__main__':unittest.main(verbosity=2)
