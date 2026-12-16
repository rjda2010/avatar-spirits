"""Headless checks for contacts and transitions in the rendered skeleton."""
import math
import unittest

from player.animation import BendingAnimator, DURATIONS, RELEASE
from world.terrain import floor_height


def pose(element='water', **state):
    return BendingAnimator.sample(dict(character={'element':element}, **state), 0.)


def point(sample, side, name):
    return sample.point(sample.joints[side][name])


class MotionPolishTests(unittest.TestCase):
    def test_support_foot_stays_planted_through_walk_and_sprint(self):
        for element in RELEASE:
            for stride in (.5, 1., 1.45):
                with self.subTest(element=element, stride=stride):
                    for phase in range(32):
                        sample = pose(element, motion_stride=stride, gait=math.tau*phase/32)
                        side = 1 if phase<16 else -1
                        self.assertAlmostEqual(point(sample, side, 'ankle')[1], .17, delta=.001)
                        if phase in (8, 24):
                            self.assertGreater(point(sample, -side, 'ankle')[1], .28)

    def test_old_snapshot_holds_the_jump_at_zero_velocity(self):
        apex = pose(x=0., z=2., y=floor_height(0.,2.)+1.1, vy=0.)
        self.assertEqual(apex, pose(air_pose=1., vy=0.))
        self.assertGreater(point(apex,-1,'ankle')[1], .4)

    def test_jump_releases_crouch_before_the_next_apex(self):
        heights = [pose(landing=t).joints[1]['hip'][1] for t in (.23,.19,.15,.08,0.)]
        self.assertEqual(heights[0], heights[-1])
        self.assertGreater(heights[0], heights[1])
        self.assertGreater(heights[1], heights[2])
        self.assertLess(heights[2], heights[3])
        self.assertLess(heights[3], heights[-1])
        self.assertEqual(pose(landing=.15, air_pose=1.), pose(air_pose=1.))

    def test_midair_dash_does_not_flip_the_elbows(self):
        duration = DURATIONS['ability']
        for element in ('air','fire'):
            previous = pose(element, air_pose=1.)
            for frame in range(1,241):
                current = pose(element, air_pose=1., action='ability', anim_length=duration,
                               anim=duration*(1.-frame/240))
                for side in (-1,1):
                    delta = math.dist(point(previous,side,'elbow'), point(current,side,'elbow'))
                    self.assertLess(delta, .12, (element,side,frame))
                previous = current

    def test_water_sweep_mirrors_with_the_leading_arm(self):
        duration = DURATIONS['light']
        state = dict(action='light',anim_length=duration,anim=duration*.62)
        first, second = pose(combo=1, **state), pose(combo=2, **state)
        for side in (-1,1):
            x,y,z = point(first,side,'hand')
            self.assertLess(math.dist((-x,y,z),point(second,-side,'hand')), 1e-6)

    def test_reach_yields_to_guard_jump_glide_and_element_release(self):
        for state in (dict(guard_pose=1.), dict(air_pose=1.), dict(gliding=True),
                      dict(action='heavy',anim_length=.86,anim=.54)):
            with self.subTest(state=state):
                self.assertEqual(pose(reach=1., **state), pose(**state))
        self.assertEqual(pose(reach=1.), pose(reach=2.))
        self.assertEqual(pose(reach=-1.), pose())


if __name__ == '__main__':
    unittest.main()
