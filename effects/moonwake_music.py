"""Three synchronised, original music stems and the leviathan's answering calls."""
import math
import numpy as np
import pygame


def stereo(signal, rate, delay=.091):
    left=signal+np.roll(signal,round(rate*delay))*.14
    right=signal*.91+np.roll(signal,round(rate*(delay+.043)))*.23
    pcm=np.clip(np.column_stack((left,right))*32767,-32767,32767).astype('int16')
    return pygame.sndarray.make_sound(np.ascontiguousarray(pcm))


class MoonwakeMusic:
    def __init__(self,rate):
        beat=.80
        length=round(beat*32*rate)
        stems=np.zeros((3,length))
        rng=np.random.default_rng(81)
        for bar,root in enumerate((146.83,116.54,130.81,110.00)):
            offset=round(bar*8*beat*rate)
            t=np.arange(round(rate*beat*8))/rate
            shape=np.minimum(1.,t/.55)*np.minimum(1.,(beat*8-t)/.82)
            pad=np.zeros_like(t)
            for ratio,gain in ((.5,.031),(1.,.041),(1.5,.034),(2.25,.016)):
                phase=math.tau*root*ratio*t
                pad+=(np.sin(phase+.11*np.sin(t*1.3))+np.sin(phase*1.0021))*.5*gain
            stems[0,offset:offset+len(t)]+=pad*shape
            for eighth,note in ((0,12),(1.5,19),(3,14),(4,16),(6,7),(7,14)):
                q=np.arange(round(rate*2.3))/rate
                pitch=root*2**(note/12)
                attack=np.minimum(1.,q*65)
                pluck=(np.sin(math.tau*pitch*q)+.22*np.sin(math.tau*pitch*2.002*q))*.10
                idx=(offset+round(eighth*beat*rate)+np.arange(len(q)))%length
                stems[1,idx]+=pluck*attack*np.exp(-q*2.5)
            for tick in (0,2.5,4,5.5,7):
                q=np.arange(round(rate*.78))/rate
                drum=np.sin(math.tau*(48*q+2.7*(1.-np.exp(-q*18))))*.19*np.exp(-q*6)
                drum+=rng.normal(0.,.054,len(q))*np.exp(-q*32)
                idx=(offset+round(tick*beat*rate)+np.arange(len(q)))%length
                stems[2,idx]+=drum*np.minimum(q*180,1)
        self.stems=[stereo(s,rate) for s in stems]
        self.channels=[pygame.mixer.Channel(i) for i in range(3)]
        self.active=False
        self.cues={}
        t=np.arange(round(rate*2.9))/rate
        envelope=np.minimum(t*2.2,1)*np.exp(-t*1.45)*np.minimum((2.9-t)*4.,1)
        phase=math.tau*(91*t+29*(1-np.exp(-t*2.2))+7*np.sin(t*1.9))
        voice=(np.sin(phase)+.42*np.sin(phase*2+.9*np.sin(t*3))+.15*np.sin(phase*3))*.26
        self.cues['call']=stereo(voice*envelope,rate,.17)
        for index in range(1,4):
            chord=np.zeros_like(t)
            for n,interval in enumerate((0,7,12,16)):
                local=np.maximum(0.,t-n*.085)
                pitch=220*2**((interval+(index-1)*3)/12)
                chord+=(np.sin(math.tau*pitch*local)+.19*np.sin(math.tau*2.01*pitch*local))*.105*np.minimum(local*40,1)*np.exp(-local*(1.7+.2*n))
            self.cues['release'+str(index)]=stereo(chord+voice*envelope*.46,rate)
        self.cues['complete']=stereo(voice*envelope+np.sin(math.tau*440*t)*envelope*.14,rate)
        ping=np.sin(math.tau*(660*t+23*(1-np.exp(-t*5))))*np.exp(-t*8)*np.minimum(t*140,1)
        self.cues['pearl']=stereo(ping*.23,rate)
        self.cues['pulse']=stereo(np.sin(math.tau*(155*t+9*(1-np.exp(-t*8))))*np.exp(-t*7)*np.minimum(t*70,1)*.32,rate)
        wind=np.convolve(rng.normal(0.,1.,len(t)),np.ones(21)/21,mode='same')
        self.cues['squall']=stereo((wind*.55+np.sin(t*math.tau*48)*.12)*np.minimum(t*23,1)*np.exp(-t*2.7),rate)
        self.cues['slipstream']=stereo((wind*.38+ping*.19)*np.minimum(t*12,1)*np.exp(-t*2.6),rate)

    def update(self,stage,flying,volume):
        if not self.active:
            for channel,sound in zip(self.channels,self.stems):
                channel.play(sound,-1,fade_ms=700)
            self.active=True
        gains=(1.,.84 if flying else .40, (.25+.23*stage) if flying else 0.)
        for channel,gain in zip(self.channels,gains):
            channel.set_volume(volume*gain)

    def event(self,name,volume):
        sound=self.cues.get(name)
        if sound:
            sound.set_volume(volume*.87)
            sound.play()

    def stop(self):
        if self.active:
            for channel in self.channels:
                channel.fadeout(650)
            self.active=False
