"""Small original synthesized score and sound palette, replaceable with WAV assets."""
import logging,math,time
import numpy as np
import pygame
from config import ROOT
from world.terrain import biome, river_center, archive_distance, height
from effects.landscape import Landscape, stereo_gain
from effects.resonance import accents

class Audio:
    def __init__(self,volume):
        self.enabled=False;self.volume=volume;self.sounds={};self.ambient=None;self.region=None;self.wind=None
        self.moon_music=None
        self.listener_yaw = 0.
        self.retry_at=0.
        self.open_output()

    def open_output(self):
        try:
            if not pygame.mixer.get_init():pygame.mixer.init(22050,-16,2,512,allowedchanges=0)
            pygame.mixer.set_num_channels(24)
            pygame.mixer.set_reserved(7)
            self.rate=pygame.mixer.get_init()[0];self.enabled=True
            rng=np.random.default_rng(33)
            for el,f in [('fire',150),('water',420),('earth',80),('air',720),('shadow',110)]:
                length=.35 if el!='earth' else .5;t=np.arange(int(self.rate*length))/self.rate
                signal=np.sin(2*np.pi*(f*t-f*.65*t*t))*np.exp(-t*13)
                noise=rng.normal(0,1,len(t))*np.exp(-t*17)
                signal=signal*.4+noise*(.12 if el in ('fire','earth') else .025)
                self.sounds[el]=self.make(signal*.5)
            t = np.arange(int(self.rate * .22)) / self.rate
            for surface, pitch, grain in (('soil', 96, .13), ('snow', 135, .23),
                                          ('rock', 174, .08), ('water', 230, .17)):
                for side in range(2):
                    grit = rng.normal(0., grain, len(t))
                    thump = np.sin(math.tau * (pitch + 8*side) * t * (1. - 1.75*t))
                    if surface == 'water':
                        thump = np.sin(math.tau * (pitch + 870*t) * t)
                    envelope = np.minimum(t*400, 1.) * np.exp(-t*27)
                    self.sounds[surface+str(side)] = self.make((.30*thump + grit) * envelope)
            t=np.arange(int(self.rate*2.4))/self.rate
            bell=sum(np.sin(math.tau*frequency*t)*np.exp(-t*decay)*amp for frequency,decay,amp in
                     ((138.6,1.4,.3),(278.0,2.2,.16),(447.8,3.5,.09),(799.5,5.2,.05)))
            self.sounds['bell']=self.make(bell*np.minimum(t*130,1))
            def ferry_bell(pitch):
                return sum(np.sin(math.tau*pitch*ratio*t)*np.exp(-t*decay)*amp
                           for ratio,decay,amp in ((1.,1.7,.35),(2.015,2.5,.14),(2.71,3.3,.06),(4.08,4.4,.07)))*np.minimum(t*110.,1.)
            self.sounds['ferry_low']=self.make(ferry_bell(196.))
            self.sounds['ferry_high']=self.make(ferry_bell(293.66))
            self.sounds['ferry_answer']=self.make(np.r_[np.zeros(int(self.rate*.43)),ferry_bell(146.83)*.74])
            pa=np.zeros(int(self.rate*.42))
            self.sounds['ferry_hint']=self.make(np.concatenate((ferry_bell(196.)[:len(pa)],pa,
                        ferry_bell(196.)[:len(pa)],pa,ferry_bell(293.66))))
            self.sounds['ferry_glass']=self.make(ferry_bell(1256.)*.47)
            # Each wick adds its own note. The last lantern answers with the whole phrase.
            from world import beacon
            notes = [ferry_bell(pitch)*.7 for pitch in beacon.PITCHES]
            for i,note in enumerate(notes):
                self.sounds['beacon_'+str(i)] = self.make(note)
            wick_notes = [ferry_bell(pitch) * .55 for pitch in (392., 493.88, 587.33)]
            self.sounds['lantern_2'] = self.make(wick_notes[0])
            self.sounds['lantern_3'] = self.make(wick_notes[1])
            gap = int(self.rate * .23)
            phrase = np.zeros(len(t) + gap * 2)
            for index, note in enumerate(wick_notes):
                start = index * gap
                phrase[start:start + len(t)] += note
            self.sounds['lantern_4'] = self.make(phrase)
            rasp=np.convolve(rng.normal(0.,1.,len(t)),np.ones(12)/12,mode='same')
            self.sounds['ferry_lift']=self.make((rasp*.34+np.sin(math.tau*(120.*t+43.*t*t))*.11)
                                                *np.exp(-t*4.)*np.minimum(t*32.,1.))
            self.sounds['ferry_count']=self.make(rasp*np.exp(-t*15.)*np.minimum(t*63.,1.)*.29)
            chime=(np.sin(math.tau*660*t)*np.exp(-t*7)+.55*np.sin(math.tau*990*t)*np.exp(-t*9))*.20
            self.sounds['flight_gate']=self.make(chime*np.minimum(t*180,1))
            noise=rng.normal(0.,1.,len(t))
            gust=np.convolve(noise,np.ones(31)/31,mode='same')*.41
            self.sounds['wind']=self.make(gust*(.75+.22*np.cos(t*math.tau/2.4)))
            self.sounds.update({key:self.make(samples) for key,samples in accents(self.rate)})
            self.ambiences={b:self.score(b) for b in ('earth','water','fire','air','boss','archive','archive_boss','crossing','starfall','gardens')}
            self.landscape=Landscape(self.rate,self.make)
            self.set_volume(self.volume)
        except (pygame.error,ValueError) as error:
            self.enabled=False
            self.retry_at=time.monotonic()+2.
            logging.getLogger(__name__).warning('Audio output unavailable: %s',error)

    def reconnect(self):
        if self.enabled or time.monotonic()<self.retry_at:return
        self.open_output()
        if not self.enabled:self.retry_at=time.monotonic()+10.
    def make(self,samples):
        samples=np.clip(samples,-1,1);a=(samples*32767).astype('int16');a=np.column_stack((a,a));return pygame.sndarray.make_sound(np.ascontiguousarray(a))
    def score(self,region):
        # Pentatonic phrases over a soft drone. No external recordings.
        sr=self.rate;seconds=16;t=np.arange(sr*seconds)/sr;out=np.zeros_like(t)
        base={'earth':146.83,'water':130.81,'fire':164.81,'air':196.,'boss':110.,'archive':103.83,'archive_boss':69.30,'crossing':98.,'starfall':130.81,'gardens':174.61}[region]
        for ratio,amp in [(1,.020),(1.5,.012),(2,.007)]:out+=np.sin(t*math.tau*base*ratio)*amp*(.7+.3*np.sin(t*.7))
        notes=[0,7,12,9,4,7,2,0] if region!='boss' else [0,1,7,0,1,7,12,7]
        if region=='archive':notes=[0,12,19,7,10,5,7,0]
        if region=='crossing':notes=[12,12,19,7,10,5,7,0]
        if region == 'starfall':
            notes = [0, 7, 9, 4, 5, 12, 9, 7]
            # Alternating plucks and a quiet octave echo for the flight.
            for beat, interval in enumerate((16,19,24,26,28,24,19,21,17,21,24,31,28,26,24,19)):
                start = int((beat+.23)*sr)
                local = t[:min(sr*2,len(t)-start)]
                pitch = base*2**(interval/12.)
                pluck = np.sin(math.tau*pitch*local)+.24*np.sin(math.tau*2.003*pitch*local)
                out[start:start+len(local)] += pluck*np.exp(-local*3.3)*np.minimum(local*85,1)*.039
        if region=='gardens':
            notes=[7,12,16,14,9,7,4,0]
            for i,semi in enumerate((16,21,24,28,26,21,19,14,16,19,21,24,26,28,19,16)):
                start = round((i+.375)*sr)
                local = t[:min(sr*2,len(t)-start)]
                pitch = base*2**(semi/12.)
                bell = np.sin(math.tau*pitch*local) + .18*np.sin(math.tau*pitch*3.003*local)
                out[start:start+len(local)] += .033*bell*np.exp(-local*3.5)*np.minimum(local*110.,1.)
        if region=='archive_boss':
            notes=[0,7,1,6,0,12,10,1]
            local=t[:sr]
            pulse=np.sin(math.tau*(57*local-21*local*local))*np.exp(-local*13)*np.minimum(local*130,1)*.10
            for beat in range(32):
                start=beat*sr//2
                out[start:start+sr] += pulse[:min(sr,len(t)-start)]
        # Work only on each note's own samples and taper both ends of the loop.
        local = t[:2*sr]
        envelope = np.minimum(local*30,1)*np.minimum((2.-local)*60,1)
        voice = np.exp(-local*2.3)*envelope*.055
        overtones = np.exp(-local*3.)*envelope*.012
        for i,note in enumerate(notes):
            phase = math.tau*base*2**(note/12)*local
            out[i*2*sr:(i+1)*2*sr] += np.sin(phase)*voice+np.sin(phase*2.001)*overtones
        fade = np.linspace(0.,1.,sr//20)
        out[:len(fade)] *= fade
        out[-len(fade):] *= fade[::-1]
        return self.make(out)
    def footstep(self, p):
        if not self.enabled:
            return
        x, z = p['x'], p['z']
        if abs(x - river_center(z)) < 3.8:
            surface = 'water'
        elif archive_distance(x, z) < 30 or biome(x,z) == 'fire':
            surface = 'rock'
        elif biome(x,z) == 'water':
            surface = 'snow'
        else:
            surface = 'soil'
        channel = self.sounds[surface + str(p['footfalls'] % 2)].play()
        if channel:
            channel.set_volume(1. if p['landing'] else .72 if p['sprinting'] else .45)

    def ferry(self,tone):
        if self.enabled and 'ferry_'+tone in self.sounds:self.sounds['ferry_'+tone].play()
    def set_volume(self,v):
        self.volume=v
        if not self.enabled:return
        for sound in self.sounds.values():sound.set_volume(v*.5)
        for sound in self.ambiences.values():sound.set_volume(v*.75)
    def update(self,region):
        if not self.enabled or region==self.region:return
        if self.moon_music:self.moon_music.stop()
        self.region=region
        if self.ambient:self.ambient.fadeout(1200)
        self.ambient=self.ambiences[region].play(-1,fade_ms=1800)
    def moonwake(self,stage=0,flying=False,paused=False):
        if not self.enabled:return
        if self.moon_music is None:
            from effects.moonwake_music import MoonwakeMusic
            self.moon_music=MoonwakeMusic(self.rate)
        if self.region!='moonwake':
            self.leave_world()
            if self.ambient:self.ambient.fadeout(650)
            self.ambient=None
            self.region='moonwake'
        self.moon_music.update(stage,flying,self.volume*(.45 if paused else 1.))

    def moon_event(self,name):
        if not self.enabled:return
        if self.moon_music is None:
            from effects.moonwake_music import MoonwakeMusic
            self.moon_music=MoonwakeMusic(self.rate)
        self.moon_music.event(name,self.volume)
    def positional(self, key, event, player):
        sound = self.sounds.get(key, self.sounds['ui'])
        if 'x' not in event:
            sound.play()
            return
        source = (event['x'],height(event['x'],event['z'])+1.4,event['z'])
        left,right = stereo_gain(source,player,self.listener_yaw,40.)
        if max(left,right) > .005:
            channel = sound.play()
            if channel:
                channel.set_volume(left,right)

    def event(self,e,p):
        if not self.enabled:
            return
        if e['kind']=='gardens_checkpoint':
            if e['player']==p['id']:
                self.sounds['gardens_checkpoint'].play()
            return
        if e['kind'] in ('wall_block','element_combo'):
            self.positional(e.get('art','wall_block'),e,p)
            return
        if e['kind']=='resonance':
            if self.enabled and e['player'] == p['id']:
                self.sounds['ferry_high'].play()
            return
        if e['kind'] in ('star_begin', 'star_checkpoint'):
            if self.enabled and e['player'] == p['id']:
                self.sounds['beacon_'+str(e.get('stage', 0) % 3)].play()
            return
        if e['kind']=='beacon_sound':
            if self.enabled and e['player']==p['id']:
                self.sounds['beacon_'+e['sound']].play()
            return
        if e['kind']=='lantern_checkpoint':
            sound = self.sounds.get('lantern_' + str(e['progress']))
            if self.enabled and e['player']==p['id'] and sound:
                sound.play()
            return
        if not self.enabled or e['kind'] not in ('cast','nova','hit','hurt','pickup','level','enemy_attack','archive_bell','archive_impact','flight_gate','perfect_dodge','counterstrike'):return
        if 'x' in e and math.hypot(e['x']-p['x'],e['z']-p['z'])>40:return
        if e['kind']=='flight_gate':
            if e['player']==p['id']:self.sounds['flight_gate'].play()
            return
        if e['kind']=='perfect_dodge':
            if e['player']==p['id']:self.sounds['flight_gate'].play()
            return
        if e['kind']=='counterstrike':self.sounds['bell'].play()
        key='bell' if e['kind'] in ('archive_bell','archive_impact') else e.get('element','ui')
        self.positional(key,e,p)
    def glide(self,active):
        if not self.enabled:return
        if active and (not self.wind or not self.wind.get_busy()):
            self.wind=self.sounds['wind'].play(-1,fade_ms=320)
        elif not active and self.wind:
            self.wind.fadeout(340)
            self.wind=None
    def leave_world(self):
        if self.enabled:
            self.landscape.leave()
            self.glide(False)
    def update_landscape(self,player,yaw,dt,subdued,sky=None):
        self.listener_yaw = yaw
        if self.enabled:
            self.landscape.update(player,yaw,dt,subdued,self.volume)
            self.landscape.weather(player,yaw,sky,self.volume*(.38 if subdued else 1.))
    def stop(self):
        if self.enabled:pygame.mixer.stop()
