"""Original short accents, layers of resonant overtones and filtered noise."""
import math
import numpy as np


def accents(rate):
    rng = np.random.default_rng(815)
    t = np.arange(rate*5//4)/rate
    def wave(f, chirp=0.):
        return np.sin(math.tau*(f*t+chirp*t*t))
    def envelope(decay, attack=160.):
        return np.exp(-t*decay)*np.minimum(1.,t*attack)*np.minimum(1.,(t[-1]-t)*15.)
    noise = rng.normal(0.,1.,len(t))
    rumble = np.convolve(noise,np.ones(47)/47,'same')
    air = np.convolve(noise,np.ones(7)/7,'same')-rumble
    yield 'ignite', (.32*wave(142,-122)+1.2*rumble+.25*air)*envelope(5.5,35.)
    yield 'freeze', (.19*wave(1174)+.09*wave(1760)+.084*wave(2637))*envelope(4.)+.15*air*envelope(19.)
    yield 'lift', (.11*wave(220,280)+.045*wave(440,560)+.26*air)*envelope(3.,7.)
    yield 'shatter', (.34*wave(85,-48)+1.56*rumble+.36*air)*envelope(6.)*(.76+.24*wave(22))
    yield 'wall_block', (.21*wave(128,-110)+.18*air)*envelope(10.)
    yield 'ui', (.115*wave(784)+.044*wave(1176))*envelope(24.)
    chime = np.zeros_like(t)
    for i, f in enumerate((392.,523.25,659.26,988.)):
        offset = int(i*.11*rate)
        chime[offset:] += (.11*wave(f)*envelope(4.5))[:len(t)-offset]
    yield 'gardens_checkpoint', chime*np.minimum(1.,(t[-1]-t)*12.)


def drizzle(rate):
    rng = np.random.default_rng(833)
    noise = rng.normal(size=rate*6)
    body = np.convolve(noise,np.ones(23)/23,'same')
    veil = .064*noise+.23*body
    for _ in range(330):
        t = np.arange(int(rate*.045))/rate
        pitch = rng.uniform(650.,2700.)
        tap = np.sin(math.tau*pitch*t*(1.+t*5.))*np.minimum(t*900.,1.)*np.exp(-t*141.)
        start = rng.integers(len(veil)-len(t))
        veil[start:start+len(t)] += tap*rng.uniform(.02,.13)
    # Equal power overlap keeps the wet bed continuous.
    count = rate//4
    phase = np.linspace(0.,math.pi*.5,count)
    veil[:count] = veil[-count:]*np.cos(phase)+veil[:count]*np.sin(phase)
    return veil[:-count]
