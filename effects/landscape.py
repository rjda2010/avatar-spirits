"""Positioned brook and canopy sounds for the overworld."""
import math
import random

import numpy as np
import pygame

from world.terrain import PROPS, height, river_center


def nearest_tree(x, z):
    tree = min((p for p in PROPS if p[0] in ('tree', 'maple')),
               key=lambda p: (p[1] - x)**2 + (p[2] - z)**2)
    return tree[1], height(tree[1], tree[2]) + 4.5, tree[2]


PERCHES = (nearest_tree(-12, 10), nearest_tree(-61, 50), nearest_tree(20, 30))


def stereo_gain(source, player, yaw, reach):
    dx = source[0] - player['x']
    dy = source[1] - (player['y'] + 1.6)
    dz = source[2] - player['z']
    distance = math.sqrt(dx*dx + dy*dy + dz*dz)
    gain = max(0., 1. - max(0., distance - 4.) / (reach - 4.))
    # Facing +Z, the camera's right vector points along -X.
    pan = (-dx * math.cos(yaw) + dz * math.sin(yaw)) / max(5., distance)
    return (gain * math.sqrt(.5 - .42*pan), gain * math.sqrt(.5 + .42*pan))


def brook_samples(rate, rng):
    duration = 6.
    size = int(duration * rate)
    t = np.arange(size) / rate
    noise = rng.normal(size=size + 80)
    rush = np.convolve(noise, np.ones(29) / 29, 'valid')[:size]
    hiss = np.convolve(noise, np.ones(3) / 3, 'valid')[:size] - rush
    samples = (.34 * rush + .036 * hiss) * (.8 + .17*np.cos(math.tau*t/duration))
    for _ in range(72):
        pitch = rng.uniform(340., 790.)
        start = rng.integers(size)
        wave_t = np.arange(int(rate * .14)) / rate
        bubble = (.045 * np.sin(math.tau*pitch*(wave_t + 1.9*wave_t**2))
                  * np.exp(-wave_t * 42.) * np.minimum(1., wave_t * 230.))
        samples[(start + np.arange(len(bubble))) % size] += bubble
    # Overlap the two ends of the noise bed to avoid a click as the loop wraps.
    overlap = int(.18 * rate)
    fade = np.linspace(0., 1., overlap)
    samples[:overlap] = samples[-overlap:] * (1.-fade) + samples[:overlap] * fade
    return samples[:-overlap]


def bird_call(rate, pitch, notes):
    call = np.zeros(round(rate * .72))
    for start, duration, semitones, slide in notes:
        t = np.arange(round(rate*duration)) / rate
        frequency = pitch * 2**(semitones/12.)
        phase = math.tau * (frequency*t + .5*slide*t*t/duration)
        envelope = np.sin(math.pi*t/duration)**2
        note = (.23*np.sin(phase) + .025*np.sin(2*phase)) * envelope
        offset = round(rate * start)
        call[offset:offset+len(t)] += note
    return call


def loop_at(channel, sound, left, right):
    if max(left,right) <= .005:
        if channel.get_busy():
            channel.stop()
        return
    if not channel.get_busy():
        channel.play(sound, loops=-1, fade_ms=320)
    channel.set_volume(left,right)


class Landscape:
    def __init__(self, rate, make_sound):
        self.brook = make_sound(brook_samples(rate, np.random.default_rng(128)))
        self.calls = [
            make_sound(bird_call(rate, 1900., [(0., .14, 0, 670), (.21, .19, 3, -470)])),
            make_sound(bird_call(rate, 1620., [(0., .17, 0, -370), (.29, .10, 4, 420), (.43, .14, 5, -290)])),
            make_sound(bird_call(rate, 2220., [(0., .11, 0, 370), (.15, .12, -2, 290), (.37, .22, 1, -790)])),
        ]
        from effects.resonance import drizzle
        self.rain_bed = make_sound(drizzle(rate))
        self.rain = pygame.mixer.Channel(5)
        self.falls = pygame.mixer.Channel(6)
        self.water = pygame.mixer.Channel(3)
        self.canopy = pygame.mixer.Channel(4)
        self.rng = random.Random(396)
        self.wait = 1.4
        self.perch = PERCHES[0]

    def update(self, player, yaw, dt, subdued, volume):
        z = max(-202., min(200., player['z']))
        x = river_center(z)
        left, right = stereo_gain((x, height(x, z), z), player, yaw, 30.)
        gain = volume * (.22 if subdued else .85)
        loop_at(self.water,self.brook,left*gain,right*gain)
        self.wait -= dt
        if not subdued and volume and self.wait <= 0.:
            nearby = [p for p in PERCHES if math.dist((player['x'], player['y'], player['z']), p) < 38.]
            self.wait = self.rng.uniform(3.9, 8.5) if nearby else .8
            if nearby:
                self.perch = self.rng.choice(nearby)
                self.canopy.play(self.rng.choice(self.calls))
        if self.canopy.get_busy():
            left, right = stereo_gain(self.perch, player, yaw, 38.)
            self.canopy.set_volume(left * gain * .65, right * gain * .65)

    def weather(self, player, yaw, sky, volume):
        from world.gardens import FALLS
        left,right = stereo_gain((FALLS[0],12.,FALLS[1]),player,yaw,48.)
        loop_at(self.falls,self.brook,left*volume*1.35,right*volume*1.35)
        wet = (.72*sky.rain+.10*sky.snow+.05*max(0.,sky.wind-.4))*volume if sky else 0.
        loop_at(self.rain,self.rain_bed,wet,wet)

    def leave(self):
        self.rain.stop()
        self.falls.stop()
        self.water.stop()
        self.canopy.stop()
        self.wait = 1.4
