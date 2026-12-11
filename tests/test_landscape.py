import math
import unittest

from effects.landscape import stereo_gain


class LandscapeTests(unittest.TestCase):
    def test_world_source_changes_ears_after_half_turn(self):
        player = {'x': 24., 'y': 0., 'z': 0.}
        source = (34., 1.6, 0.)
        left, right = stereo_gain(source, player, 0., 30.)
        self.assertGreater(left, right)
        turned_left, turned_right = stereo_gain(source, player, math.pi, 30.)
        self.assertAlmostEqual(left, turned_right)
        self.assertAlmostEqual(right, turned_left)

    def test_altitude_and_distance_fade_the_brook(self):
        source = (34., 0., 0.)
        player = {'x': 34., 'y': 0., 'z': 0.}
        near = stereo_gain(source, player, 0., 30.)
        self.assertAlmostEqual(near[0], near[1])
        player['y'] = 15.
        self.assertLess(stereo_gain(source, player, 0., 30.)[0], near[0])
        player['y'] = 31.
        self.assertEqual(stereo_gain(source, player, 0., 30.), (0., 0.))
