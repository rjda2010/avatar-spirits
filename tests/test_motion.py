"""Headless pose tests using actual movement commands and the rendering sampler."""
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from player.animation import BendingAnimator, DURATIONS, RELEASE, two_bone
from player.progression import new_character
from world.simulation import Simulation


def points(pose):
    return [pose.point(joint) for side in (-1,1) for joint in pose.joints[side].values()]


class MotionTests(unittest.TestCase):
    def setUp(self):
        self.sim = Simulation()
        self.sim.enemies.clear()
        self.p = self.sim.add_player('p', new_character('Echo','water'))

    def sample(self):
        return BendingAnimator.sample(self.p,self.sim.time)

    def advance(self,n=1):
        for _ in range(n):
            self.sim.step(1/30)
        return self.sample()

    def test_sprint_turn_and_stop_ease_while_controls_stay_responsive(self):
        self.sim.command('p',dict(type='input',mx=0,mz=1,sprint=True))
        self.advance()
        self.assertLess(self.p['motion_stride'],self.p['stride'])
        self.advance(13)
        self.assertGreater(self.p['motion_stride'],1.25)
        self.sim.command('p',dict(type='input',mx=1,mz=0))
        turning = self.advance()
        self.assertLess(turning.root_roll,0.)
        self.assertAlmostEqual(self.p['yaw'],math.pi/2)
        self.sim.command('p',dict(type='input',mx=0,mz=0))
        self.advance(3)
        self.assertFalse(self.p['moving'])
        self.assertGreater(self.p['motion_stride'],0.)
        self.advance(20)
        self.assertEqual(self.p['motion_stride'],0.)

    def test_jump_holds_pose_across_apex_and_compresses_on_landing(self):
        self.sim.command('p',dict(type='jump'))
        samples = []
        for _ in range(20):
            pose = self.advance()
            if abs(self.p['vy'])<1.:
                self.assertEqual(self.p['air_pose'],1.)
                self.assertGreater(pose.joints[-1]['ankle'][1],.32)
                samples.append(pose.joints[1]['hand'])
        self.assertGreaterEqual(len(samples),2)
        self.assertLess(math.dist(samples[0],samples[-1]),.14)
        landed = self.advance(5)
        self.assertGreater(self.p['landing'],0.)
        self.assertLess(landed.joints[1]['hip'][1],1.18)
        self.assertAlmostEqual(self.advance(8).joints[1]['hip'][1],1.27)

    def test_airborne_cast_keeps_the_strike(self):
        self.sim.command('p',dict(type='jump'))
        self.advance(5)
        self.sim.command('p',dict(type='heavy'))
        pose = self.advance(7)
        self.assertEqual(self.p['air_pose'],1.)
        self.assertGreater(pose.aura,.8)
        self.assertGreater(pose.joints[1]['hand'][2],.6)
        self.assertGreater(pose.joints[-1]['ankle'][1],.35)

    def test_interaction_reaches_forward_and_returns_to_rest(self):
        rest = points(self.sample())
        positions = []
        for n in range(11):
            self.p['reach'] = n/10
            pose = self.sample()
            positions.append(pose.point(pose.joints[1]['hand'])[2])
        self.assertGreater(positions[-1]-positions[0],.65)
        self.assertEqual(positions,sorted(positions))
        self.p['reach'] = 0.
        self.assertEqual(rest,points(self.sample()))

    def test_all_casts_start_and_end_in_the_underlying_pose(self):
        self.p.update(motion_stride=.85,gait=1.5)
        for element in RELEASE:
            self.p['character']['element'] = element
            self.p.update(anim=0.)
            neutral = points(self.sample())
            for action,duration in DURATIONS.items():
                with self.subTest(element=element,action=action):
                    self.p.update(action=action,anim_length=duration)
                    for progress in (0.,.99999):
                        self.p['anim'] = duration*(1.-progress)
                        delta = max(map(math.dist,neutral,points(self.sample())))
                        self.assertLess(delta,.001)

    def test_ik_remains_finite_with_parallel_pole_and_coincident_target(self):
        root = (0.,0.,0.)
        for target in (root,(0.,0.,.62)):
            middle,end = two_bone(root,target,.4,.36,(0.,0.,.4))
            self.assertAlmostEqual(math.dist(root,middle),.4)
            self.assertAlmostEqual(math.dist(middle,end),.36)


if __name__ == '__main__':
    unittest.main()
