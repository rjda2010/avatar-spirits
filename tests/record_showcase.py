"""Capture actual rendered gameplay animations as an MP4 (requires ffmpeg)."""
import os,sys,math,subprocess,tempfile,wave,time
sys.path.insert(0,os.path.dirname(os.path.dirname(__file__)))
import pygame
from engine.game import Game
from world.simulation import Simulation
from world.terrain import height
from player.progression import new_character,max_hp
from config import ROOT

def flip_frame(g):
    import numpy as np
    raw=g.renderer.ctx.screen.read(components=3)
    return np.frombuffer(raw,dtype='uint8').reshape(800,1280,3)[::-1].tobytes()

g=Game(smoke=True);out=ROOT/'screenshots'/'Bending-Showcase.mp4';frames_per_element=120
try:
    with tempfile.TemporaryDirectory() as folder:
        audio_path=os.path.join(folder,'score.wav')
        if g.audio.enabled:
            samples=pygame.sndarray.array(g.audio.ambiences['earth'])
            with wave.open(audio_path,'wb') as wav:wav.setnchannels(2);wav.setsampwidth(2);wav.setframerate(g.audio.rate);wav.writeframes(samples.tobytes())
        command=['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s','1280x800','-r','30','-i','pipe:0']
        if g.audio.enabled:command+=['-i',audio_path]
        command+=['-c:v','libx264','-preset','veryfast','-crf','20','-pix_fmt','yuv420p','-movflags','+faststart']
        if g.audio.enabled:command+=['-c:a','aac','-shortest']
        command += [str(out)]
        with open(os.path.join(folder,'encode.log'),'w+') as errors:
            encoder=subprocess.Popen(command,stdin=subprocess.PIPE,stderr=errors)
            for el in ('fire','water','earth','air'):
                profile=new_character(el.upper()+' BENDER',el);profile.update(level=8);profile['skills'].update(offense=2,defense=1,mobility=1)
                g.profile=profile;g.sim=Simulation();g.sim.quest['started']=True;p=g.sim.add_player('local',profile);p.update(x=-65.,z=60.,y=height(-65,60.));g.pid='local';g.state='play';g.panel=None;g.panel_return='play';g.snapshot=g.sim.snapshot();g.reset_view(p);g.camera.yaw=math.pi;g.camera.distance=9.;g.camera.pitch=.27;g.camera.boom_distance=9.;g.notice_time=0
                g.sim.enemies['grove']['hp']=1800;g.sim.enemies['grove']['max_hp']=1800
                for frame in range(frames_per_element):
                    pygame.event.pump();dt=1/30;g.elapsed+=dt;g.notice_time-=dt
                    target=g.sim.enemies['grove'];heading=math.atan2(target['x']-p['x'],target['z']-p['z']);g.sim.command('local',{'type':'input','mx':0,'mz':0,'yaw':heading,'block':False})
                    action={15:'light',28:'light',42:'light',58:'heavy',86:'ability',103:'ultimate'}.get(frame)
                    if action:g.sim.command('local',{'type':action})
                    g.sim.step(dt);g.snapshot=g.sim.snapshot();g.handle_events(p);g.effects.update(dt);g.camera.yaw=math.pi+.25*math.sin(frame/120*math.pi);g.camera.update(p,dt,1.6,g.elapsed)
                    ui=g.ui.draw(g,g.snapshot,p);g.renderer.render(g.snapshot,g.camera,g.effects,ui,g.elapsed,dt)
                    encoder.stdin.write(flip_frame(g))
                    pygame.display.flip()
                print('Captured',el,flush=True)
            encoder.stdin.close();code=encoder.wait();errors.seek(0);message=errors.read()
            if code:raise RuntimeError(message)
        print('Gameplay animation showcase:',out,flush=True)
finally:g.disconnect();g.audio.stop();pygame.quit()
