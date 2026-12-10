import math
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from engine.camera import Camera, obstruction_fraction, segment_box
from config import DEFAULT_CONTROLS
from player.progression import settings
from world.terrain import height

class CameraTests(unittest.TestCase):
    def player(self,x=0,z=2):return {'x':x,'z':z,'y':height(x,z)}
    def test_strafe_matches_screen_right_at_every_heading(self):
        for heading in (0,.4,math.pi/2,math.pi,4.7):
            c=Camera();p=self.player();c.reset(p);c.yaw=heading
            with patch('engine.camera.obstruction_fraction',return_value=1.):c.update(p,1/60,1.6,0)
            dx,dz=c.movement_axes(0,1)
            origin=c.project(*c.target,1280,800)
            right=c.project(c.target[0]+dx,c.target[1],c.target[2]+dz,1280,800)
            self.assertGreater(right[0],origin[0])
    def test_mouse_right_turns_toward_screen_right(self):
        c=Camera();c.yaw=0
        initial_right=np.array([-1.,0.])
        c.orbit(100,0,.005)
        forward=np.array([math.sin(c.yaw),math.cos(c.yaw)])
        self.assertGreater(float(forward@initial_right),0.)
    def test_pitch_clamped_and_diagonals_normalized(self):
        c=Camera();c.orbit(0,100000,.005);self.assertEqual(c.pitch,1.1)
        c.orbit(0,-100000,.005);self.assertEqual(c.pitch,Camera.MIN_PITCH)
        for yaw in (0,.3,2.7):
            c.yaw=yaw
            self.assertAlmostEqual(math.hypot(*c.movement_axes(1,1)),1.)
    def test_arrow_turn_is_frame_rate_independent_and_w_changes_heading(self):
        for fps in (20,60,120):
            c=Camera();c.reset(self.player())
            for _ in range(3*fps//4):c.orbit_keys(1,0,1/fps)
            np.testing.assert_allclose(c.movement_axes(1,0),(-1,0),atol=1.e-6)
            np.testing.assert_allclose(c.movement_axes(0,1),(0,-1),atol=1.e-6)
            for _ in range(3*fps//4):c.orbit_keys(-1,0,1/fps)
            np.testing.assert_allclose(c.movement_axes(1,0),(0,1),atol=1.e-6)
    def test_old_arrow_bindings_and_new_camera_bindings_can_coexist(self):
        with tempfile.TemporaryDirectory() as folder,patch('player.progression.SAVE_DIR',Path(folder)):
            path=Path(folder)/'settings.json'
            path.write_text(json.dumps({'controls':{'forward':'up','left':'left','block':'w'}}))
            controls=settings()['controls']
            self.assertEqual((controls['forward'],controls['left'],controls['block']),('up','left','w'))
            self.assertEqual(controls['look_right'],'right')
            self.assertEqual(set(controls),set(DEFAULT_CONTROLS))
            self.assertEqual(len(set(controls.values())),len(controls))
            path.write_text(json.dumps({'controls':controls}))
            self.assertEqual(settings()['controls'],controls)
    def test_smoothing_independent_of_frame_rate(self):
        results=[]
        for fps in (30,60,120):
            c=Camera();p=self.player();c.reset(p);p=self.player(3,3);c.distance=15
            with patch('engine.camera.obstruction_fraction',return_value=1.):
                for i in range(fps):c.update(p,1/fps,1.6,i/fps)
            results.append(c)
        for c in results[1:]:
            np.testing.assert_allclose(c.target,results[0].target,atol=1e-6)
            self.assertAlmostEqual(c.boom_distance,results[0].boom_distance,places=6)
    def test_house_pulls_camera_in_and_recovery_is_smooth(self):
        c=Camera();p=self.player(-6,15);c.reset(p);c.yaw=math.pi/2;c.pitch=.1
        c.update(p,1/60,1.6,0);short=c.clear_distance
        self.assertLess(short,4.)
        c.yaw=-math.pi/2;c.update(p,1/60,1.6,0)
        self.assertGreater(c.clear_distance,short)
        self.assertLess(c.clear_distance,c.distance)
    def test_ray_does_not_block_under_roof_overhang(self):
        base=height(-12,15);start=np.array([-8.4,base+1.8,15.]);end=start+np.array([2.,0.,0.])
        self.assertEqual(obstruction_fraction(start,end),1.)
    def test_teleport_resets_target_without_flying_across_world(self):
        c=Camera();p=self.player(150,-100)
        c.update(p,1/60,1.6,0)
        np.testing.assert_allclose(c.target,[p['x'],p['y']+1.8,p['z']])
        self.assertTrue(np.isfinite(c.vp).all())

if __name__=='__main__':unittest.main()
