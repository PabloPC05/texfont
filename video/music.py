# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "scipy"]
# ///
"""The film's soundtrack, synthesized from dist/film.json (what is typed, and when): writes dist/music.wav.

120 bpm. The typing is the percussion, a closing formula lands a chord, and while the text is in
Arial the band stops and only a thin, dry figure is left."""
import json
import wave

import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

SR, BEAT = 48000, 0.5
film = json.load(open("dist/film.json"))
N = int(film["end"] * SR)
rng = np.random.default_rng(7)
band, clicks, wet, dry = (np.zeros((N, 2)) for _ in range(4))


def hz(midi): return 440 * 2 ** ((midi - 69) / 12)
def filt(x, kind, f, order=2): return sosfilt(butter(order, f, kind, fs=SR, output="sos"), x, axis=0)


def add(bus, t, x, gain=1.0, pan=0.0):
    i = int(round(t * SR))
    x = x[: max(0, N - i)]
    bus[i:i + len(x)] += gain * x[:, None] * np.array([np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)]) * np.sqrt(2)


def env(n, attack, decay):
    t = np.arange(n) / SR
    return np.minimum(1, t / attack) * np.exp(-t / decay)


def kick():
    t = np.arange(int(.32 * SR)) / SR
    return np.sin(2 * np.pi * (48 * t + 5.2 * (1 - np.exp(-t * 32)))) * np.exp(-t / .11)


def hat(decay=.03):
    return filt(rng.standard_normal(int(.12 * SR)), "highpass", 7500) * env(int(.12 * SR), .0005, decay)


def clap():
    x = filt(rng.standard_normal(int(.22 * SR)), "bandpass", [900, 4200])
    return x * sum(env(len(x), .0005, d) * (np.arange(len(x)) >= int(o * SR)) for o, d in ((0, .008), (.011, .008), (.022, .07)))


def pluck(m, length=.5, bright=6):
    """An electric piano: two sines, the upper one short."""
    n, f = int(length * 3 * SR), hz(m)
    t = np.arange(n) / SR
    mod = np.exp(-t / .12) * bright * .22
    return np.sin(2 * np.pi * f * t + mod * np.sin(2 * np.pi * 2 * f * t)) * env(n, .003, length)


def bass(m, length):
    n = int(length * SR)
    t, f = np.arange(n) / SR, hz(m)
    x = np.sin(2 * np.pi * f * t) + .35 * np.sin(4 * np.pi * f * t) + .12 * np.sin(6 * np.pi * f * t)
    return filt(np.tanh(1.4 * x), "lowpass", 300) * np.exp(-t / .35) * np.minimum(1, np.minimum(t / .006, (length - t) / .03))


def key():
    """One key: the click of the switch, and a short thock of the board."""
    n = int(.03 * SR)
    t = np.arange(n) / SR
    f = rng.uniform(260, 340)
    return .75 * filt(rng.standard_normal(n), "bandpass", [2600, 7500]) * env(n, .0003, .003) + .4 * np.sin(2 * np.pi * f * t) * env(n, .0008, .006)


# A bar for each two of Fmaj9, G6, Em9, Am9: the film is six rounds long, so it loops
CHORDS = [(41, [57, 60, 64, 67]), (43, [59, 62, 64, 69]), (40, [55, 59, 62, 66]), (45, [60, 64, 67, 71])]
def chord(t): return CHORDS[int(t / (2 * BEAT)) % 4]


start, out, arial, back = film["snaps"][1], film["out"], film["back"][0], film["snaps"][-1]
for b in np.arange(0, film["end"], BEAT):
    i = int(round(b / BEAT))
    band_in = start <= b < out or back <= b < film["end"] - 1  # the band rests for the reveal
    if band_in:
        add(band, b, kick(), .8)
        if i % 2:
            add(band, b, clap(), .32)
        add(band, b + BEAT / 2, hat(), .15, .25)
        if b >= 8:
            for q in (.25, .75):
                add(band, b + q * BEAT, hat(.015), .06, -.3)
        if i % 2 == 0:
            for o, l, up in ((0, .45, 0), (.375, .22, 0), (.75, .24, 12)):
                add(band, b + o, bass(chord(b)[0] + up, l), .42)
    if b < film["end"] - 1 and not (i % 8 >= 6 and band_in):  # a running figure, with a breath in it
        notes = chord(b)[1]
        for k, q in enumerate((0, .25, .5, .75)):
            if b >= 5 or q in (0, .5):
                add(dry if arial <= b < back else band, b + q * BEAT, pluck(notes[(i * 4 + k * 3) % 4], .16, 3), .12, .25 * (-1) ** k)

for s in film["snaps"]:  # a formula closes
    root, notes = chord(s)
    for j, m in enumerate([*notes, notes[0] + 12, notes[2] + 12]):
        x = pluck(m, .75, 8)
        add(band, s + .006 * j, x, .15, (j - 2.5) / 4)
        add(wet, s + .006 * j, x, .15, (2.5 - j) / 4)
    add(band, s, hat(.25), .13)

last = film["end"] - 1  # the final chord rings out into the loop
for j, m in enumerate([45, 57, 60, 64, 67, 71]):
    add(band, last, pluck(m, .5, 7), .14, (j - 2.5) / 4)

for k, t in enumerate(film["keys"]):
    if k and t - film["keys"][k - 1] < .045 and k % 2:
        continue  # fast bursts would buzz
    add(clicks, t, key(), rng.uniform(.15, .21), rng.uniform(-.25, .25))
for t in film["clicks"]:  # the mouse
    add(clicks, t, key(), .32, .3)
    add(clicks, t + .07, key(), .16, .3)

t = np.arange(N) / SR
small = filt(dry.mean(1, keepdims=True).repeat(2, 1), "bandpass", [500, 2800]) * 4  # Arial: thin, dry, mono
ring = np.where((t >= arial) & (t < back), np.exp(-(t - arial) / .03), 1)[:, None]  # and what still rang stops dead
band = band * ring

room = np.exp(-np.arange(int(1.1 * SR)) / SR / .28)[:, None] * rng.standard_normal((int(1.1 * SR), 2))
room = filt(filt(room, "highpass", 350), "lowpass", 6000)
tail = np.stack([fftconvolve(wet[:, c] + .18 * band[:, c], room[:, c])[:N] for c in (0, 1)], 1)
mix = band + clicks + small + tail * .05 * ring
mix = np.tanh(.7 * filt(mix, "highpass", 28))
mix *= np.minimum(1, (film["end"] - t) / .3)[:, None]
mix *= .62 / np.abs(mix).max()
with wave.open("dist/music.wav", "wb") as w:
    w.setnchannels(2), w.setsampwidth(2), w.setframerate(SR)
    w.writeframes((mix * 32767).astype("<i2").tobytes())
print("rms dB per 2 s:", *(f"{20 * np.log10(np.sqrt((mix[a * SR:(a + 2) * SR] ** 2).mean()) + 1e-9):.0f}" for a in range(0, int(film["end"]), 2)))
