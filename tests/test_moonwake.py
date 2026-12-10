import copy
import unittest

from player.progression import new_character, validate_profile
from world.moonwake import MAX_SCORE, MOONCALF, Moonwake, SPIRES, remember_solo_flight, squall_center


class MoonwakeTests(unittest.TestCase):
    def test_missed_lantern_waits_and_offbeat_cast_can_be_retried(self):
        flight=Moonwake()
        flight.skip_intro()
        for _ in range(1800):flight.step(1/30,1.,1.,True)
        self.assertEqual(flight.freed,0)
        self.assertAlmostEqual(flight.distance,SPIRES[0].distance-31,places=3)
        flight.cast()
        self.assertFalse(flight.last_cast[-1])
        for _ in range(60):flight.step(1/30)
        flight.x,flight.y=flight.target.x,flight.target.y
        flight.cast()
        self.assertEqual(flight.freed,1)
        target=flight.target
        flight.x,flight.y,flight.distance=target.x,target.y,target.distance-40
        flight.time=target.period*2.5
        flight.cooldown=0.
        flight.cast()
        self.assertEqual(flight.freed,1)
        flight.step(target.period*.5)
        flight.cast()
        self.assertEqual(flight.freed,2)

    def test_squall_is_resolved_once_and_surge_protects_pilot(self):
        for boost in (True,False):
            flight=Moonwake()
            flight.skip_intro()
            x,y,d=squall_center(0,0.)
            flight.x,flight.y,flight.distance=x,y,d-.1
            flight.speed=18.
            for _ in range(20):flight.step(1/30,surge=boost)
            self.assertEqual(flight.hits,0 if boost else 1)
            self.assertEqual(flight.events.count('slipstream' if boost else 'squall'),1)

    def test_complete_flight_at_different_frame_rates_and_save_reward_once(self):
        for fps in (20,60):
            profile=new_character('Pilot','water')
            flight=Moonwake()
            flight.claim(profile)
            self.assertNotIn(MOONCALF,profile['lore'])
            for _ in range(fps*100):
                target=flight.target
                dx=(target.x-flight.x)/5 if target else 0
                dy=(target.y-flight.y)/5 if target else 0
                flight.step(1/fps,dx,dy)
                if flight.aligned and flight.listening:flight.cast()
                if flight.phase=='complete':break
            self.assertEqual(flight.phase,'complete')
            flight.claim(profile)
            flight.claim(profile)
            self.assertEqual(profile['lore'].count(MOONCALF),1)
            self.assertEqual(profile['moonwake_best'],flight.score)
            self.assertLessEqual(flight.score,MAX_SCORE)
            self.assertIs(validate_profile(profile),profile)
            record=profile['moonwake_best']
            flight.perfect=0
            flight.claim(profile)
            self.assertEqual(profile['moonwake_best'],record)

    def test_solo_reward_travels_to_an_existing_room_profile(self):
        known=new_character('Pilot','air')
        local=copy.deepcopy(known)
        local.update(moonwake_best=1230,level=28)
        local['lore'].append(MOONCALF)
        remember_solo_flight(known,local)
        self.assertEqual(known['level'],1)
        self.assertIn(MOONCALF,known['lore'])
        self.assertEqual(known['moonwake_best'],1230)
        local['moonwake_best']=MAX_SCORE+1
        with self.assertRaises(ValueError):validate_profile(local)


if __name__=='__main__':
    unittest.main()
