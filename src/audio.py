"""Original synthesized score and sound effects (no samples, no third-party audio)."""
import subprocess
import wave
from pathlib import Path

import numpy as np

SR = 44100
RNG = np.random.default_rng(3)


def load_wav(path: Path) -> np.ndarray:
    with wave.open(str(path)) as w:
        data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
        if w.getnchannels() == 2:
            data = data.reshape(-1, 2).mean(axis=1)
    return data.astype(np.float32) / 32768


def load_any(path: Path, cache: Path) -> np.ndarray:
    out = cache / "external_bgm.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(path), "-vn",
                    "-ac", "1", "-ar", str(SR), str(out)], check=True)
    return load_wav(out)


def save_wav(path: Path, data: np.ndarray):
    data = np.clip(data, -1, 1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((data * 32767).astype(np.int16).tobytes())


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def secs(d):
    return np.arange(int(d * SR)) / SR


def env(n, a, r):
    e = np.ones(n)
    a, r = min(int(a * SR), n), min(int(r * SR), n)
    if a:
        e[:a] = np.linspace(0, 1, a) ** 1.5
    if r:
        e[-r:] *= np.linspace(1, 0, r)
    return e


def add(buf, t, sig, gain=1.0):
    s = int(t * SR)
    if s < 0 or s >= len(buf):
        return
    sig = sig[: len(buf) - s]
    buf[s:s + len(sig)] += sig * gain


def smooth(x, n):
    return np.convolve(x, np.ones(n) / n, mode="same")


# ------------------------------------------------------------------ instruments

def strings(midi, d, a=0.4, r=0.8, harmonics=9, vib=5.2):
    t = secs(d)
    f = hz(midi) * (1 + 0.0035 * np.sin(2 * np.pi * vib * t))
    ph = 2 * np.pi * np.cumsum(f) / SR
    out = np.zeros_like(t)
    for det in (-0.004, 0.0, 0.004):
        for k in range(1, harmonics + 1):
            out += np.sin(k * ph * (1 + det) + k * 1.7) / (k ** 1.15)
    return out * env(len(t), a, r) / 3


def brass(midi, d, a=0.06, r=0.35):
    t = secs(d)
    f = hz(midi)
    bright = 1 - np.exp(-t * 9)
    out = np.zeros_like(t)
    for k in range(1, 12):
        amp = (1 / k) * (bright if k > 2 else 1)
        out += np.sin(2 * np.pi * f * k * t + k) * amp
    return np.tanh(out * 1.3) * env(len(t), a, r)


def staccato(midi, d):
    t = secs(d)
    out = sum(np.sin(2 * np.pi * hz(midi) * k * t + k) / k for k in range(1, 8))
    return out * np.exp(-t * 16) * env(len(t), 0.004, 0.02)


def taiko(big=True):
    t = secs(1.1 if big else 0.5)
    f0, f1 = (92, 46) if big else (150, 85)
    f = f1 + (f0 - f1) * np.exp(-t * 20)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * (5 if big else 9))
    hit = smooth(RNG.standard_normal(len(t)), 10) * np.exp(-t * 45)
    return body + hit * 0.5


def snare():
    t = secs(0.25)
    n = RNG.standard_normal(len(t))
    n = n - smooth(n, 6)
    return (n * 0.8 + np.sin(2 * np.pi * 190 * t) * 0.5) * np.exp(-t * 22)


def cymbal_swell(d):
    t = secs(d)
    n = RNG.standard_normal(len(t))
    n = n - smooth(n, 3)
    return n * (t / d) ** 3 * 0.6


# ------------------------------------------------------------------ sections

INTRO = [(38, [50, 57, 62, 65]), (34, [46, 53, 58, 62]), (31, [43, 50, 55, 58]), (33, [45, 52, 57, 61])]
MARCH = [(38, [62, 65, 69]), (38, [62, 65, 69]), (34, [58, 62, 65]), (36, [60, 64, 67]),
         (38, [62, 65, 69]), (41, [60, 65, 69]), (31, [58, 62, 67]), (33, [57, 61, 64])]
ADAGIO = [(38, [62, 65, 69]), (34, [62, 65, 70]), (41, [60, 65, 69]), (36, [60, 64, 67]),
          (31, [62, 67, 70]), (38, [62, 65, 69]), (33, [61, 64, 69]), (38, [62, 65, 69])]
HORN_MOTIF = [(0, 62, 1.5), (1.5, 62, 0.5), (2, 65, 1), (3, 69, 1), (4, 67, 1.5), (5.5, 65, 0.5),
              (6, 64, 1), (7, 62, 1)]
ADAGIO_MELODY = [74, 72, 70, 69, 72, 70, 69, 67, 70, 69, 67, 65, 64, 65, 67, 69]


def intro(d):
    """Slow, brooding: low drone, tremolo high strings, sparse taiko (~66 BPM)."""
    n = int(d * SR)
    out = np.zeros(n)
    bar = 4 * 60 / 66
    big = taiko()
    for b in range(int(d / bar) + 1):
        root, chord = INTRO[b % len(INTRO)]
        t0 = b * bar
        add(out, t0, strings(root, bar + 0.8, 0.8, 1.0, 7), 0.7)
        for m in chord:
            add(out, t0, strings(m, bar + 0.8, 1.2, 1.0, 6), 0.32)
        trem = strings(chord[-1] + 12, bar + 0.6, 1.0, 0.8, 5)
        trem *= 0.6 + 0.4 * np.sin(2 * np.pi * 11 * secs(len(trem) / SR))
        add(out, t0, trem, 0.12 * min(1, b / 2))
        add(out, t0, big, 0.6)
        if b % 2 == 1:
            add(out, t0 + bar * 0.75, big, 0.45)
    return out


def march(d):
    """Driving war march (~104 BPM): staccato strings, horns, taiko + snare."""
    n = int(d * SR)
    out = np.zeros(n)
    bpm = 104
    beat = 60 / bpm
    bar = 4 * beat
    big, small, sn = taiko(), taiko(False), snare()
    nbars = int(d / bar) + 1
    for b in range(nbars):
        root, chord = MARCH[b % len(MARCH)]
        t0 = b * bar
        intensity = min(1.0, 0.55 + b / 40)
        add(out, t0, strings(root, bar + 0.4, 0.15, 0.5, 8), 0.55)
        add(out, t0, strings(root - 12, bar + 0.4, 0.15, 0.5, 6), 0.35)
        for m in chord:
            add(out, t0, strings(m, bar + 0.4, 0.3, 0.5, 6), 0.16)
        pattern = [0, 0, 12, 0, 7, 0, 12, 7, 0, 0, 12, 0, 10, 7, 5, 7]
        for i, p in enumerate(pattern):
            add(out, t0 + i * beat / 4, staccato(root + 12 + p, beat / 4), 0.22 * (1.0 if i % 4 == 0 else 0.7))
        for pos, s, g in [(0, big, 0.9), (1.5, small, 0.4), (2, big, 0.8), (3, small, 0.5), (3.5, small, 0.4)]:
            add(out, t0 + pos * beat, s, g)
        for k in range(8):
            add(out, t0 + k * beat / 2, sn, (0.35 if k % 2 else 0.18) * intensity)
        if b % 4 == 3:
            for k in range(8):
                add(out, t0 + 3 * beat + k * beat / 8, sn, 0.15 + 0.04 * k)
        if b % 8 in (0, 4):
            add(out, t0 + 2 * bar - 2.0, cymbal_swell(2.0), 0.25 * intensity)
        if (b // 8) % 2 == 1 or b >= 24:
            if b % 2 == 0:
                for at, m, ln in HORN_MOTIF:
                    if at < 8:
                        add(out, t0 + at * beat, brass(m - 12, ln * beat * 0.95), 0.2 * intensity)
        else:
            for m in chord:
                add(out, t0, brass(m - 12, beat * 0.9), 0.12)
                add(out, t0 + 2.5 * beat, brass(m - 12, beat * 0.45), 0.09)
    return out


def adagio(d):
    """Somber string adagio, no percussion (~60 BPM)."""
    n = int(d * SR)
    out = np.zeros(n)
    bar = 4.0
    for b in range(int(d / bar) + 1):
        root, chord = ADAGIO[b % len(ADAGIO)]
        t0 = b * bar
        add(out, t0, strings(root, bar + 1.5, 1.2, 1.6, 7), 0.5)
        for m in chord:
            add(out, t0, strings(m, bar + 1.5, 1.4, 1.6, 7), 0.2)
        for k in range(2):
            m = ADAGIO_MELODY[(b * 2 + k) % len(ADAGIO_MELODY)]
            add(out, t0 + k * 2, strings(m, 2.4, 0.5, 0.9, 6, vib=5.8), 0.24)
    return out


def norm(x):
    return x / (np.abs(x).max() + 1e-9)


def score(total, march_at, adagio_at):
    n = int(total * SR)
    out = np.zeros(n)
    xf = 1.5
    parts = [(0, march_at + xf, intro), (march_at, adagio_at + xf, march), (adagio_at, total, adagio)]
    for start, end, fn in parts:
        seg = norm(fn(end - start)) * (0.8 if fn is intro else 1.0)
        e = env(len(seg), 0.05 if start else 0.0, xf)
        if fn is adagio:
            e = env(len(seg), xf, 4.0)
        add(out, start, seg * e)
    return out


# ------------------------------------------------------------------ sfx

def sub_boom():
    t = secs(2.4)
    f = 28 + 60 * np.exp(-t * 5)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 1.8)
    crack = smooth(RNG.standard_normal(len(t)), 4) * np.exp(-t * 30)
    return s * 1.0 + crack * 0.5


def ui_blip():
    t = secs(0.12)
    return (np.sin(2 * np.pi * 1320 * t) + 0.5 * np.sin(2 * np.pi * 1980 * t)) * np.exp(-t * 40)


def click():
    t = secs(0.05)
    return (RNG.standard_normal(len(t)) * 0.6 + np.sin(2 * np.pi * 2400 * t)) * np.exp(-t * 120)


def type_tick():
    t = secs(0.03)
    n = RNG.standard_normal(len(t))
    return (n - smooth(n, 3)) * np.exp(-t * 200)


def whoosh(d=1.2, high=False):
    t = secs(d)
    n = RNG.standard_normal(len(t))
    k = 3 if high else 14
    n = smooth(n, k) * (1 if not high else 0.6)
    shape = np.sin(np.pi * t / d) ** 2
    return n * shape


def rumble():
    t = secs(1.6)
    return smooth(RNG.standard_normal(len(t)), 80) * 6 * np.exp(-t * 2.5)


SFX = {"boom": sub_boom, "blip": ui_blip, "click": click, "tick": type_tick,
       "whoosh": whoosh, "whoosh_hi": lambda: whoosh(1.6, True), "rumble": rumble}
SFX_GAIN = {"boom": 0.75, "blip": 0.25, "click": 0.3, "tick": 0.12,
            "whoosh": 0.3, "whoosh_hi": 0.18, "rumble": 0.4}


def mix(total, cues, march_at, adagio_at, external=None):
    """cues: [(time, sfx_name)]"""
    n = int(total * SR)
    if external is not None:
        music = np.tile(external, int(np.ceil(n / len(external))))[:n]
        music = norm(music) * env(n, 0.5, 3.0)
    else:
        music = norm(score(total, march_at, adagio_at))
    fx = np.zeros(n)
    cache = {}
    for t, name in cues:
        if name not in cache:
            cache[name] = norm(SFX[name]())
        add(fx, t, cache[name], SFX_GAIN[name])
    out = music * 0.72 + fx
    return (out / max(1.0, np.abs(out).max() / 0.97)).astype(np.float32)
