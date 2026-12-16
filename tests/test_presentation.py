"""Visual and audio invariants that can run without a display or audio device."""
import math
from types import SimpleNamespace
import unittest

import numpy as np
from effects.resonance import accents, drizzle
from engine import element_fx, garden_scene, spirits, weather
from engine.camera import obstruction_fraction
from engine.character_models import torso_transform
from engine.ground_cover import GroundCover
from engine.renderer import Renderer
from player.animation import Pose
from world.terrain import garden_planted, props_in_bounds, PROPS


class PresentationTests(unittest.TestCase):
    def test_weather_follows_region_and_wraps_at_midnight(self):
        self.assertGreater(weather.climate(78,0,0).rain,.7)
        self.assertGreater(weather.climate(78,-72,-84).snow,.7)
        self.assertEqual(weather.climate(78,120,170).rain,0)
        self.assertEqual(weather.climate(78,120,44).rain,0)
        self.assertEqual(weather.climate(360,0,0,False),weather.Weather())
        self.assertEqual(weather.climate(0,0,0),weather.climate(540,0,0))
        np.testing.assert_allclose(weather.sun_direction(0),weather.sun_direction(540),atol=1.e-6)
        for t in range(540):
            direction=weather.sun_direction(t)
            self.assertAlmostEqual(np.linalg.norm(direction),1.,places=5)
            self.assertGreater(direction[1],0)

    def test_torso_mesh_follows_joint_through_spin_and_roll(self):
        for i in range(36):
            u=i*math.tau/36
            pose=Pose({},bob=.03,root_pitch=u,root_roll=.34*math.cos(u),twist=u+.17,lean=.16)
            offset,yaw,pitch,roll=torso_transform(pose)
            for point in ((.42,2.14,.14),(0,2.56,0),(-.42,2.,-.3)):
                x,y,z=point
                y,z=y*math.cos(pitch)-z*math.sin(pitch),y*math.sin(pitch)+z*math.cos(pitch)
                x,y=x*math.cos(roll)-y*math.sin(roll),x*math.sin(roll)+y*math.cos(roll)
                x,z=x*math.cos(yaw)+z*math.sin(yaw),z*math.cos(yaw)-x*math.sin(yaw)
                np.testing.assert_allclose(np.add((x,y,z),offset),pose.point(point),atol=1.e-6)

    def test_mesh_data_and_sound_envelopes(self):
        meshes = {**garden_scene.meshes(),**spirits.meshes(),'wind':element_fx.wind_ribbon()}
        for name,rows in meshes.items():
            self.assertEqual(rows.shape[1],10,name)
            self.assertEqual(len(rows)%3,0,name)
            self.assertTrue(np.isfinite(rows).all(),name)
        tones = dict(accents(22050))
        self.assertEqual(len({tones[k].tobytes() for k in ('freeze','lift','ignite','shatter')}),4)
        for samples in (*tones.values(),drizzle(22050)):
            self.assertTrue(np.isfinite(samples).all())
            self.assertGreater(np.std(samples),.001)
            self.assertLessEqual(np.abs(samples).max(),1.)

    def test_swept_grid_finds_every_tree_across_cell_boundaries(self):
        for prop in PROPS:
            if prop[0]=='rock':
                continue
            _,x,z,scale,_=prop
            reach=.36*scale+.24
            self.assertIn(prop, set(props_in_bounds(x+reach,z+1,x+reach,z-1)))

    def test_market_awning_is_solid_only_overhead(self):
        start = np.array((112.5,10.8,129.))
        end = np.array((110.0,13.2,122.4))
        self.assertLess(obstruction_fraction(start,end),1.)
        end[1] = 10.8
        self.assertEqual(obstruction_fraction(start,end),1.)

    def test_terrain_is_visible_at_every_quality(self):
        for quality in ('minimal','low','medium','high','ultra'):
            with self.subTest(quality=quality):
                layers = []
                renderer = SimpleNamespace(quality=quality, layers={
                    name:name for name in ('terrain','main','detail')
                }, draw_layer=lambda layer, *_: layers.append(layer))
                Renderer.draw_static(renderer, None)
                expected = ['terrain','main']
                if quality in ('medium','high','ultra'):
                    expected.append('detail')
                self.assertEqual(layers,expected)
                layers.clear()
                Renderer.draw_static(renderer, None, shadow=True)
                self.assertEqual(layers,['main','detail'] if quality in ('high','ultra') else ['main'])

    def test_ground_cache_and_watercourse_exclusions(self):
        cover=GroundCover()
        calls=[]
        r=SimpleNamespace(preset={'grass':53,'grass_step':1},quality='high',batches={})
        def upload():
            calls.append(1)
            return list(r.batches)
        r.upload_instances=upload
        self.assertTrue(cover.upload(r,(120.,0.,142.)))
        grass = {tuple(plant[:3]) for plant in r.batches['grass']}
        meadow = {tuple(plant[:3]) for plant in r.batches['meadow']}
        self.assertTrue(grass and meadow)
        self.assertTrue(grass.isdisjoint(meadow))
        for x,_,z in grass | meadow:
            if math.hypot(x-120,z-142)<48:
                self.assertTrue(garden_planted(x,z))
        cover.upload(r,(120.1,0.,142.1))
        self.assertEqual(len(calls),1)
        r.quality='low'
        cover.upload(r,(120.,0.,142.))
        self.assertEqual(len(calls),2)
        r.preset['grass']=0
        self.assertEqual(cover.upload(r,(120.,0.,142.)),[])
