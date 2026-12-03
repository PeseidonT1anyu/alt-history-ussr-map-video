import argparse
import importlib
import json
import math
import multiprocessing as mp
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from . import audio
from . import geo
from . import scenes as S

FILM = "ussr"
FILMS = {"ussr": "src.scenes", "japan": "src.scenes_japan"}
OUTPUTS = {"ussr": "jiaru_sulian_meiyou_jieti", "japan": "jiaru_riben_meiyou_wutiaojian_touxiang"}

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
FONTS = ROOT / "fonts"
W, H, FPS = 1920, 1080, 30
# Layout is written in 1920x1080 units; everything is drawn K times larger (K=2 -> 3840x2160).
K = 1
# On-screen elements are laid out in a (W/Z)x(H/Z) space and drawn Z times larger.
Z = 1.0
UK = 1.0
UW, UH = W, H

OCEAN = (13, 17, 24)
GRID = (21, 26, 35)
NEUTRAL_EDGE = (56, 61, 71)
RIVER = (44, 70, 102)
CREAM = (236, 228, 212)
GRAY = (128, 133, 143)
RED_TAG = (196, 64, 60)
GOLD = (200, 164, 96)
COLOR_FADE = 0.9
CAM_MOVE = 1.4
DRIFT = 0.08


def merc(lat):
    lat = max(-82.0, min(84.0, lat))
    return math.degrees(math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def ease_io3(x):
    x = clamp(x)
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def lerp(a, b, t):
    return a + (b - a) * t


def mixc(a, b, t):
    return tuple(int(lerp(x, y, t)) for x, y in zip(a, b))


def rgba(c, a):
    return (*c[:3], int(clamp(a, 0, 255)))


def window(local, start, dur, fade_in=0.3, fade_out=0.4):
    """0..1 visibility of an element shown from start for dur seconds."""
    t = local - start
    if t < 0 or t > dur:
        return 0.0
    return ease(t / fade_in) * ease((dur - t) / fade_out)


class LFont:
    """A font measured in layout units and rasterized at whatever scale it is drawn at."""

    def __init__(self, path, size):
        self.path, self.size = path, size
        self._at = {}

    def at(self, k):
        if k not in self._at:
            self._at[k] = ImageFont.truetype(self.path, max(1, int(round(self.size * k))))
        return self._at[k]

    def getlength(self, s):
        return self.at(UK).getlength(s) / UK


@lru_cache(maxsize=None)
def font(kind, size):
    files = {"serif": "NotoSerifSC-Bold.otf", "serif_r": "NotoSerifSC-Regular.otf",
             "sans": "NotoSansSC-Regular.otf", "sans_m": "NotoSansSC-Medium.otf"}
    return LFont(str(FONTS / files[kind]), size)


@lru_cache(maxsize=None)
def sym_font(size):
    return LFont("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", size)


def sc(xy, k):
    if isinstance(xy, (int, float)):
        return xy * k
    return tuple(sc(p, k) for p in xy)


class D:
    """ImageDraw that takes layout coordinates and draws them k times larger (default: UI scale)."""

    def __init__(self, img, k=None):
        self.d = ImageDraw.Draw(img)
        self.k = UK if k is None else k

    def _w(self, width):
        return max(1, int(round(width * self.k)))

    def line(self, xy, fill=None, width=1, joint=None):
        self.d.line(sc(xy, self.k), fill=fill, width=self._w(width), joint=joint)

    def polygon(self, xy, fill=None, outline=None, width=1):
        self.d.polygon(sc(xy, self.k), fill=fill, outline=outline, width=self._w(width))

    def rectangle(self, xy, fill=None, outline=None, width=1):
        self.d.rectangle(sc(xy, self.k), fill=fill, outline=outline, width=self._w(width))

    def rounded_rectangle(self, xy, radius, fill=None, outline=None, width=1):
        self.d.rounded_rectangle(sc(xy, self.k), radius * self.k, fill=fill, outline=outline, width=self._w(width))

    def ellipse(self, xy, fill=None, outline=None, width=1):
        self.d.ellipse(sc(xy, self.k), fill=fill, outline=outline, width=self._w(width))

    def arc(self, xy, start, end, fill=None, width=1):
        self.d.arc(sc(xy, self.k), start, end, fill=fill, width=self._w(width))

    def text(self, xy, s, font=None, fill=None, anchor=None, stroke=0, stroke_fill=None):
        self.d.text(sc(xy, self.k), s, font=font.at(self.k), fill=fill, anchor=anchor,
                    stroke_width=int(round(stroke * self.k)), stroke_fill=stroke_fill)

    def textbbox(self, xy, s, font=None, anchor=None):
        return tuple(c / self.k for c in self.d.textbbox(sc(xy, self.k), s, font=font.at(self.k), anchor=anchor))


def new(mode, size, color=0, k=None):
    k = UK if k is None else k
    return Image.new(mode, (int(round(size[0] * k)), int(round(size[1] * k))), color)


def paste(dst, img, xy):
    dst.alpha_composite(img, (int(xy[0] * UK), int(xy[1] * UK)))


def ui(xy):
    """Map-space pixel position -> UI layout position."""
    return xy[0] / Z, xy[1] / Z


def spaced(s):
    return " ".join(s) if s.isascii() else s


def wrap(text, f, width):
    lines, cur = [], ""
    for ch in text:
        if f.getlength(cur + ch) > width and cur:
            if ch in "，。、；：！？”）》":
                cur += ch
                ch = ""
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines


# ================================================================ timeline

class Timeline:
    def __init__(self):
        self.shots = [dict(sh, start=sh["t"][0], kind=sh.get("kind", "map")) for sh in S.normalize(S.SHOTS)]
        self.total = self.shots[-1]["t"][1]
        self.march_at = self.shots[2]["start"]
        self.adagio_at = next(s["start"] for s in self.shots if s.get("music") == "adagio")

        self.keys = {iso: [(-1e9, f)] for iso, f in S.INITIAL.items()}
        state = dict(S.INITIAL)
        self.faction_events = [(-1e9, self._groups(state))]
        for sh in self.shots:
            for frac, changes in sh.get("changes", []):
                at = sh["start"] + frac * sh["dur"]
                for iso, f in changes.items():
                    self.keys.setdefault(iso, [(-1e9, "NEUTRAL")]).append((at, f))
                    state[iso] = f
                self.faction_events.append((at + COLOR_FADE * 0.5, self._groups(state)))
        self.hkeys = {o: [(-1e9, f)] for o, f in getattr(S, "INITIAL_HATCH", {}).items()}
        for sh in self.shots:
            for frac, changes in sh.get("hatch", []):
                at = sh["start"] + frac * sh["dur"]
                for o, f in changes.items():
                    self.hkeys.setdefault(o, [(-1e9, None)]).append((at, f))
        self.cues = self._cues()

    def hatch_mix(self, oid, T):
        ks = self.hkeys.get(oid)
        if not ks:
            return None, None, 1.0
        idx = max(k for k, (kt, _) in enumerate(ks) if kt <= T)
        if idx == 0:
            return ks[0][1], ks[0][1], 1.0
        return ks[idx - 1][1], ks[idx][1], ease((T - ks[idx][0]) / COLOR_FADE)

    @staticmethod
    def _groups(state):
        groups = {}
        for iso, f in state.items():
            if f != "NEUTRAL":
                groups.setdefault(f, set()).add(iso)
        return {f: frozenset(v) for f, v in groups.items()}

    def shot_at(self, T):
        for i, sh in enumerate(self.shots):
            if T < sh["start"] + sh["dur"]:
                return i, sh
        return len(self.shots) - 1, self.shots[-1]

    def faction_mix(self, iso, T):
        """(prev_faction, cur_faction, blend)"""
        ks = self.keys.get(iso)
        if not ks:
            return "NEUTRAL", "NEUTRAL", 1.0
        idx = max(k for k, (kt, _) in enumerate(ks) if kt <= T)
        if idx == 0:
            return ks[0][1], ks[0][1], 1.0
        return ks[idx - 1][1], ks[idx][1], ease((T - ks[idx][0]) / COLOR_FADE)

    def camera(self, T):
        i, sh = self.shot_at(T)
        local = T - sh["start"]

        def target(s, f):
            lon, lat, span = s["cam"]
            return lon + span * 0.025 * f, merc(lat) - span * 0.006 * f, math.log(span * (1 - DRIFT * f))

        cur = target(sh, local / sh["dur"])
        if i == 0:
            return cur
        prev = target(self.shots[i - 1], 1.0)
        k = ease_io3(local / CAM_MOVE)
        return tuple(lerp(a, b, k) for a, b in zip(prev, cur))

    def shake(self, T):
        for sh in self.shots:
            for _, frac in sh.get("nukes", []):
                dt = T - (sh["start"] + frac * sh["dur"])
                if 0 <= dt < 1.6:
                    amp = 16 * (1 - dt / 1.6) ** 1.5
                    return amp * math.sin(dt * 83), amp * math.cos(dt * 61)
            st = sh.get("stamp")
            if st:
                dt = T - (sh["start"] + st["at"] * sh["dur"]) - 0.12
                if 0 <= dt < 0.35:
                    amp = 9 * (1 - dt / 0.35)
                    return amp * math.sin(dt * 90), amp * math.cos(dt * 70)
        return 0.0, 0.0

    def _cues(self):
        cues = [(self.march_at, "boom")]
        for i, sh in enumerate(self.shots):
            s0, d = sh["start"], sh["dur"]
            at = lambda frac: s0 + frac * d  # noqa: E731
            if sh["kind"] == "title":
                cues.append((s0 + 1.4, "boom"))
                continue
            if i > 0 and self.shots[i - 1]["cam"] != sh["cam"]:
                cues.append((s0, "whoosh"))
            for *_, frac in sh.get("arrows", []):
                cues.append((at(frac), "whoosh"))
            for a, b, kind, frac in sh.get("arcs", []):
                if kind in ("missile", "plane"):
                    cues.append((at(frac), "whoosh_hi"))
                if kind == "missile":
                    cues.append((at(frac) + 1.6, "rumble"))
            for _, frac in sh.get("pulses", []):
                cues.append((at(frac), "rumble"))
            for u in sh.get("units", []):
                cues.append((at(u[5]), "click"))
            if "panel" in sh:
                cues.append((at(sh["panel"]["at"]), "blip"))
                cues.append((at(sh["panel"]["pick_at"]), "click"))
            if "event" in sh:
                cues.append((at(sh["event"]["at"]), "blip"))
                cues.append((at(sh["event"]["at"]) + sh["event"]["press"], "click"))
            if "monologue" in sh:
                m = sh["monologue"]
                cues.append((at(m["at"]), "blip"))
                n = len(m["text"].replace("\n", ""))
                for k in range(0, n, 2):
                    cues.append((at(m["at"]) + 0.35 + k / 14, "tick"))
            if "stamp" in sh:
                cues.append((at(sh["stamp"]["at"]) + 0.1, "boom"))
            if "center" in sh:
                cues.append((at(sh["center"]["at"]), "boom"))
            for k, _ in enumerate(sh.get("fates", [])):
                cues.append((s0 + 1.2 + k * 1.1, "blip"))
        return cues


# ================================================================ static assets

def periodic_noise(size, scale, seed):
    rng = np.random.default_rng(seed)
    f = np.fft.fft2(rng.standard_normal((size, size)))
    fy = np.fft.fftfreq(size)[:, None]
    fx = np.fft.fftfreq(size)[None, :]
    r = np.sqrt(fx ** 2 + fy ** 2) + 1e-6
    n = np.real(np.fft.ifft2(f * (r ** -scale) * (r < 0.35)))
    return (n - n.min()) / (n.max() - n.min())


def make_terrain():
    n = periodic_noise(512, 1.6, 11) * 0.7 + periodic_noise(512, 0.6, 12) * 0.3
    tile = np.stack([150 + 90 * n, 155 + 85 * n, 140 + 80 * n], -1)
    tile = Image.fromarray(np.clip(tile, 0, 255).astype(np.uint8)).resize((512 * K, 512 * K), Image.BICUBIC)
    return Image.fromarray(np.tile(np.asarray(tile), (4, 5, 1)))


def make_shade():
    y, x = np.mgrid[0:H * K, 0:W * K].astype(np.float32) / K
    r = np.sqrt(((x - W / 2) / (W * 0.62)) ** 2 + ((y - H / 2) / (H * 0.62)) ** 2)
    m = 1 - 0.6 * np.clip(r - 0.45, 0, 1) ** 1.2
    return Image.fromarray((np.clip(m, 0, 1) * 255).astype(np.uint8)).convert("RGB")


def make_stripes():
    y, x = np.mgrid[0:H * K, 0:W * K]
    band = ((x + y) // max(1, int(7 * K))) % 2 == 0
    return Image.fromarray((band * 255).astype(np.uint8))


def make_grain(k):
    rng = np.random.default_rng(100 + k)
    g = rng.integers(0, 12, (H * K, W * K), dtype=np.uint8)
    return Image.fromarray(g).convert("RGB")


def make_art(kind, w=410, h=150):
    ph, pw = int(round(h * UK)), int(round(w * UK))
    y = np.linspace(0, 1, ph)[:, None, None]
    base = np.array([62, 48, 36]) * (1 - y) + np.array([22, 18, 15]) * y
    img = Image.fromarray(np.broadcast_to(base, (ph, pw, 3)).astype(np.uint8))
    d = D(img)
    sil = (14, 11, 9)
    if kind == "hall":
        d.polygon([(40, h), (w / 2 - 20, 70), (w / 2 + 20, 70), (w - 40, h)], fill=(30, 24, 19))
        d.rectangle((90, 92, w - 90, 104), fill=sil)
        for k in range(7):
            x = 110 + k * 32
            d.ellipse((x - 7, 70, x + 7, 84), fill=sil)
            d.rectangle((x - 10, 84, x + 10, 104), fill=sil)
        for x in (w / 2 - 80, w / 2, w / 2 + 80):
            d.line((x, 0, x, 22), fill=(90, 74, 50), width=2)
            d.ellipse((x - 14, 18, x + 14, 34), fill=(150, 120, 70))
    elif kind == "bank":
        d.polygon([(70, 50), (w / 2, 18), (w - 70, 50)], fill=sil)
        d.rectangle((70, 50, w - 70, 60), fill=sil)
        for k in range(8):
            x = 88 + k * 33
            d.rectangle((x, 62, x + 12, 124), fill=sil)
        d.rectangle((60, 124, w - 60, 138), fill=sil)
        d.rectangle((0, 138, w, h), fill=(10, 8, 7))
    else:
        d.rectangle((0, 112, w, h), fill=(48, 46, 46))
        d.rectangle((0, 84, w, 100), fill=sil)
        for x in range(30, w, 90):
            d.rectangle((x, 100, x + 8, 114), fill=sil)
            d.rectangle((x - 6, 80, x + 14, 104), fill=(24, 20, 17))
        d.ellipse((w - 110, 16, w - 70, 56), fill=(120, 96, 60))
    return img.filter(ImageFilter.GaussianBlur(0.6 * UK))


# ================================================================ frame helpers

class View:
    def __init__(self, cam, shake=(0, 0)):
        self.cx, self.cy, logspan = cam
        self.s = W / math.exp(logspan)
        self.ox, self.oy = W / 2 + shake[0], H / 2 + shake[1]

    def pt(self, lon, my):
        return self.ox + (lon - self.cx) * self.s, self.oy - (my - self.cy) * self.s

    def ll(self, lon, lat):
        return self.pt(lon, merc(lat))

    def ring(self, r):
        xs = self.ox + (r[:, 0] - self.cx) * self.s
        ys = self.oy - (r[:, 1] - self.cy) * self.s
        return list(zip(xs.tolist(), ys.tolist()))

    def visible(self, b, pad=60):
        x0, y1 = self.pt(b[0], b[1])
        x1, y0 = self.pt(b[2], b[3])
        return x1 > -pad and x0 < W + pad and y1 > -pad and y0 < H + pad

    def scaled(self, k):
        pv = View.__new__(View)
        pv.cx, pv.cy, pv.s = self.cx, self.cy, self.s * k
        pv.ox, pv.oy = self.ox * k, self.oy * k
        return pv

    def lat_center(self):
        return math.degrees(2 * math.atan(math.exp(math.radians(self.cy))) - math.pi / 2)


def path_pos(xy, T):
    """A static (lon, lat) or keyframes [(t, (lon, lat)), ...] eased between keys."""
    if isinstance(xy[0], (int, float)):
        return xy
    if T <= xy[0][0]:
        return xy[0][1]
    for (t0, a), (t1, b) in zip(xy, xy[1:]):
        if T < t1:
            k = ease_io3((T - t0) / max(1e-6, t1 - t0))
            return lerp(a[0], b[0], k), lerp(a[1], b[1], k)
    return xy[-1][1]


def keyval(keys, T, default=1.0):
    if not keys:
        return default
    if T <= keys[0][0]:
        return keys[0][1]
    for (t0, a), (t1, b) in zip(keys, keys[1:]):
        if T < t1:
            return lerp(a, b, (T - t0) / max(1e-6, t1 - t0))
    return keys[-1][1]


def rnd(*k):
    v = sum(x * (12.9898 + 78.233 * i) for i, x in enumerate(k))
    return (math.sin(v) * 43758.5453) % 1.0


def bezier(a, b, bend, n=48, p=1.0):
    (x0, y0), (x1, y1) = a, b
    dx, dy = x1 - x0, y1 - y0
    cx, cy = (x0 + x1) / 2 - dy * bend, (y0 + y1) / 2 + dx * bend
    pts = []
    for k in range(n + 1):
        t = p * k / n
        pts.append(((1 - t) ** 2 * x0 + 2 * (1 - t) * t * cx + t * t * x1,
                    (1 - t) ** 2 * y0 + 2 * (1 - t) * t * cy + t * t * y1))
    return pts


def text(d, xy, s, f, fill, anchor="la", shadow=True):
    if shadow:
        d.text((xy[0] + 2, xy[1] + 2), s, font=f, fill=(0, 0, 0, int(fill[3] * 0.7) if len(fill) == 4 else 180),
               anchor=anchor)
    d.text(xy, s, font=f, fill=fill, anchor=anchor)


# ================================================================ renderer

class Renderer:
    def __init__(self, tl):
        self.tl = tl
        self.geo = geo.build()
        self.lods = self.geo["countries"]
        self.overlays = {}
        if hasattr(S, "MAP"):
            film = geo.build_film(FILM, self.geo, S.MAP)
            self.lods, self.overlays = film["lods"], film["overlays"]
        self.countries = self.lods["wide"]
        self.world_area = sum(c["area"] for c in self.countries) or 1.0
        self.stripes = make_stripes() if self.overlays else None
        self.terrain = make_terrain()
        self.shade = make_shade()
        self.grain = [make_grain(k) for k in range(6)]
        self.art = {k: make_art(k) for k in ("hall", "bank", "pipe")}
        self.fleet_labels = []
        if any(sh.get("nukes") for sh in tl.shots):
            self._build_nuke()
        if hasattr(S, "PLAN"):
            self._build_plan(S.PLAN)
        self.outlines = {}
        for lod, countries in self.lods.items():
            tol = geo.LODS[lod]
            cache, events = {}, []
            for at, groups in tl.faction_events:
                entry = {}
                for f, isos in groups.items():
                    if isos not in cache:
                        cache[isos] = geo.outline_rings(countries, isos, tol)
                    entry[f] = cache[isos]
                events.append((at, entry))
            self.outlines[lod] = events

    def _build_nuke(self):
        n = periodic_noise(512, 1.5, 31) * 0.55 + periodic_noise(512, 0.7, 32) * 0.45
        y, x = (np.mgrid[0:512, 0:512] - 255.5) / 255.5
        r = np.sqrt(x * x + y * y)
        alpha = np.clip((1 - r ** 1.6) * 1.6 + (n - 0.5) * 1.4 - 0.15, 0, 1)
        shade = 0.75 + 0.6 * n - 0.25 * r
        rgb = np.stack([205 * shade, 196 * shade, 184 * shade], -1)
        self.cloud = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), alpha * 255]).astype(np.uint8), "RGBA")
        gy, gx = np.mgrid[0:H * K, 0:W * K].astype(np.float32)
        self.gx, self.gy = gx, gy

    def apply_nuke(self, img, v, xy, dt):
        """Fat Man-class (~21 kt) airburst seen from above, to scale."""
        if dt < 0 or dt > 7.0:
            return img
        pv = v.scaled(K)
        cx, cy = pv.ll(*xy)
        km = 111.32 * math.cos(math.radians(xy[1])) / pv.s

        def R(k):
            return k / km
        dist = np.hypot(self.gx - cx, self.gy - cy)
        arr = np.asarray(img).astype(np.float32)
        rs = R(9.0) * clamp(dt / 4.0) ** 0.6
        burnt = clamp(dt / 0.7)
        m = np.clip((R(1.8) * ease(burnt) - dist) / R(0.6), 0, 1)[..., None] * 0.82
        arr = arr * (1 - m) + np.array([34, 26, 22], np.float32) * m
        m2 = ((dist < rs) * np.clip((R(3.6) - dist) / R(1.6), 0, 1))[..., None] * 0.38
        arr = arr * (1 - m2) + np.array([62, 56, 50], np.float32) * m2
        arr = arr * (1 - 0.4 * ease((dt - 0.2) / 1.6))
        heat = math.exp(-dt / 1.3) * clamp(dt / 0.05)
        glow = np.exp(-(dist / R(3.5 + 2.0 * min(dt, 2.0))) ** 2)[..., None] * heat
        arr = arr + glow * np.array([255, 150, 70], np.float32) * 1.1
        ember = np.exp(-(dist / R(3.0)) ** 2)[..., None] * 0.35 * ease((dt - 1.0) / 1.5)
        arr = arr + ember * np.array([200, 70, 20], np.float32)
        if dt > 0.5:
            cr = R(0.6 + 5.0 * ease((dt - 0.4) / 4.0))
            size = max(8, int(cr * 2))
            cl = self.cloud.resize((size, size), Image.BILINEAR).rotate(dt * 5, resample=Image.BILINEAR)
            ca = np.asarray(cl).astype(np.float32)
            a = ca[..., 3:4] / 255 * 0.95 * ease((dt - 0.4) / 0.7) * (1 - ease((dt - 6.0) / 1.0))
            col = ca[..., :3]
            lit = heat * 0.8
            col = col * (1 - lit) + np.array([240, 140, 70], np.float32) * lit
            ox, oy = int(cx + R(0.35) * dt - size / 2), int(cy - R(0.12) * dt - size / 2)
            x0, y0 = max(0, ox), max(0, oy)
            x1, y1 = min(arr.shape[1], ox + size), min(arr.shape[0], oy + size)
            if x1 > x0 and y1 > y0:
                sub = (slice(y0 - oy, y1 - oy), slice(x0 - ox, x1 - ox))
                aa = a[sub]
                arr[y0:y1, x0:x1] = arr[y0:y1, x0:x1] * (1 - aa) + col[sub] * aa
        rf = R(0.3 + 0.45 * ease(dt / 0.45))
        fb = clamp(1 - (dt - 0.5) / 2.2)
        if fb > 0:
            q = np.clip(dist / rf, 0, 1)[..., None]
            f = np.clip(1 - dist / rf, 0, 1)[..., None] ** 0.5 * fb
            col = np.array([255, 252, 238], np.float32) * (1 - q) + np.array([255, 140, 44], np.float32) * q
            arr = arr * (1 - f) + col * f
        if dt < 4.5:
            k = 1 - dt / 4.5
            ring = np.exp(-((dist - rs) / R(0.10 + 0.08 * dt)) ** 2)[..., None]
            band = np.exp(-((dist - rs + R(0.7)) / R(0.55)) ** 2)[..., None]
            arr = arr + ring * np.array([235, 238, 242], np.float32) * 0.85 * k + band * np.array([90, 80, 66], np.float32) * k
        if dt < 1.6:
            fl = 1.0 if dt < 0.06 else math.exp(-(dt - 0.06) / 0.3) * 0.92
            arr = arr * (1 - fl) + np.array([255, 248, 236], np.float32) * fl
        return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))

    def draw_nuke_ui(self, d, v, xy, dt):
        x, y = ui(v.ll(*xy))
        km = 111.32 * math.cos(math.radians(xy[1])) / v.s * Z
        if -1.8 < dt < 0:
            k = ease((dt + 1.8) / 0.4)
            r = 40 + 80 * clamp(-dt / 1.8)
            spin = dt * 1.4
            for j in range(12):
                a0 = spin + j * math.pi / 6
                d.arc((x - r, y - r, x + r, y + r), math.degrees(a0), math.degrees(a0 + 0.3),
                      fill=rgba((255, 90, 70), 230 * k), width=2)
            for ang in (0, math.pi / 2, math.pi, 3 * math.pi / 2):
                d.line((x + math.cos(ang) * (r + 6), y + math.sin(ang) * (r + 6),
                        x + math.cos(ang) * (r - 14), y + math.sin(ang) * (r - 14)), fill=rgba((255, 90, 70), 230 * k), width=2)
            text(d, (x + r + 14, y - 12), "瞄准点 · 小仓陆军造兵厂", font("sans_m", 18), rgba((255, 214, 200), 255 * k), "lm")
            if dt > -0.6:
                q = (dt + 0.6) / 0.6
                rr = 7 * (1 - q) + 2
                d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=rgba((20, 20, 20), 255), outline=rgba((255, 240, 220), 255))
        if dt > 1.0:
            k = ease((dt - 1.0) / 1.0)
            for j in range(46):
                ang, rr = rnd(j, 41) * 6.283, math.sqrt(rnd(j, 42)) * 3.2 / km
                fx, fy = x + math.cos(ang) * rr, y + math.sin(ang) * rr * 0.9
                fl = 0.55 + 0.45 * math.sin(dt * (6 + 5 * rnd(j, 43)) + j)
                q = (2.5 + 2.5 * rnd(j, 44)) * fl
                d.ellipse((fx - q * 2.2, fy - q * 2.2, fx + q * 2.2, fy + q * 2.2), fill=rgba((255, 120, 40), 60 * k * fl))
                d.ellipse((fx - q, fy - q, fx + q, fy + q), fill=rgba((255, 200, 120), 200 * k * fl))
        if dt > 2.4:
            k = ease((dt - 2.4) / 0.6)
            for rad, label in ((1.6, "1.6 km  全毁"), (3.2, "3.2 km  严重破坏")):
                r = rad / km
                for j in range(36):
                    if j % 2 == 0:
                        d.arc((x - r, y - r, x + r, y + r), j * 10, j * 10 + 10, fill=rgba((255, 214, 170), 180 * k), width=2)
                text(d, (x + r * 0.71 + 8, y + r * 0.71 + 8), label, font("sans_m", 17), rgba((255, 226, 196), 255 * k), "lm")

    def _build_plan(self, plan):
        from shapely.geometry import Polygon, box
        from shapely.ops import unary_union
        land = unary_union([Polygon(r) for r in plan["grounds"]])
        moat = land.buffer(plan.get("moat", 0.0007), join_style=2).difference(land)
        for r in plan.get("extra_water", []):
            moat = moat.union(Polygon(r))
        polys = list(moat.geoms) if hasattr(moat, "geoms") else [moat]
        self.plan_water = [list(g.exterior.coords) for g in polys if not g.is_empty]
        keep_out = unary_union([land.buffer(plan.get("moat", 0.0007) + 0.0003)] +
                               [Polygon(r) for r in plan["parks"]] + [Polygon(r) for r in plan.get("extra_water", [])])
        x0, y0, x1, y1 = plan["extent"]
        blocks = []
        lat = y0
        j = 0
        while lat < y1:
            dy = 0.0011 + 0.0007 * rnd(j, 1)
            lon = x0 + 0.0006 * rnd(j, 2)
            i = 0
            while lon < x1:
                dx = 0.0012 + 0.0010 * rnd(i, j, 3)
                b = box(lon + 0.00012, lat + 0.0001, lon + dx - 0.00012, lat + dy - 0.0001)
                g = b.difference(keep_out)
                for part in (g.geoms if hasattr(g, "geoms") else [g]):
                    if not part.is_empty and part.area > 2e-8 and part.geom_type == "Polygon":
                        blocks.append(list(part.exterior.coords))
                lon += dx
                i += 1
            lat += dy
            j += 1
        self.plan_blocks = blocks
        trees = []
        gx0, gy0, gx1, gy1 = land.bounds
        from shapely.geometry import Point
        k = 0
        while len(trees) < 4200 and k < 60000:
            lon = gx0 + (gx1 - gx0) * rnd(k, 21)
            la = gy0 + (gy1 - gy0) * rnd(k, 22)
            k += 1
            if land.contains(Point(lon, la)) and not any(
                    Polygon(r).buffer(0.00008).contains(Point(lon, la)) for _, r, _ in plan["buildings"]):
                trees.append((lon, la, rnd(k, 23)))
        self.plan_trees = trees

    def faction_color(self, iso, T):
        p, q, k = self.tl.faction_mix(iso, T)
        return mixc(S.FACTIONS[p][0], S.FACTIONS[q][0], k)

    # ------------------------------------------------------------ map
    def draw_map(self, T, v, sh, local):
        # Geometry is drawn straight onto the full-resolution canvas through a scaled view.
        pv = v.scaled(K)
        PW, PH = W * K, H * K
        img = Image.new("RGB", (PW, PH), OCEAN)
        d = ImageDraw.Draw(img)
        span = W / v.s
        step = 15 if span > 200 else 10 if span > 70 else 5 if span > 25 else 1
        for lon in range(-180, 541, step):
            x, _ = pv.pt(lon, 0)
            if 0 <= x <= PW:
                d.line((x, 0, x, PH), fill=GRID, width=K)
        for lat in range(-75, 85, step):
            _, y = pv.ll(0, lat)
            if 0 <= y <= PH:
                d.line((0, y, PW, y), fill=GRID, width=K)

        lod = "near" if span <= 45 else "wide"
        flash = set()
        pulse = 0.0
        if "flash" in sh:
            frac, isos = sh["flash"]
            dt = local - frac * sh["dur"]
            if 0 < dt < 2.4:
                flash = set(isos)
                pulse = math.sin(dt / 2.4 * math.pi * 3) ** 2 * (1 - dt / 2.4)

        for c in self.lods[lod]:
            if not any(v.visible(b) for b in c["bbox"]):
                continue
            p, q, k = self.tl.faction_mix(c["iso"], T)
            col = mixc(S.FACTIONS[p][0], S.FACTIONS[q][0], k)
            edge = mixc(col, (110, 116, 128), 0.35)
            if c["iso"] in flash:
                col = mixc(col, (255, 210, 200), 0.35 * pulse)
            for r, b in zip(c["rings"], c["bbox"]):
                if v.visible(b):
                    xy = pv.ring(r)
                    if c["iso"] == "CHN" and (b[2] - b[0]) * v.s < 4 and (b[3] - b[1]) * v.s < 4:
                        x, y = pv.pt((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
                        r_ = 2.2 * K
                        d.ellipse((x - r_, y - r_, x + r_, y + r_), fill=mixc(col, (255, 230, 200), 0.3))
                    elif len(xy) >= 3:
                        d.polygon(xy, fill=col, outline=edge, width=K)

        for r, b in self.geo["lakes"][lod]:
            if v.visible(b, 0):
                xy = pv.ring(r)
                if len(xy) >= 3:
                    d.polygon(xy, fill=OCEAN, outline=mixc(OCEAN, (110, 116, 128), 0.3))

        if span < 220:
            lines = Image.new("L", (PW, PH))
            ld = ImageDraw.Draw(lines)
            level = int(26 * clamp((220 - span) / 120))
            for a, b, _ in self.geo["admin1"][lod]:
                if v.visible(b, 0):
                    ld.line(pv.ring(a), fill=level, width=K)
            img = ImageChops.add(img, lines.convert("RGB"))
            d = ImageDraw.Draw(img)

        if span < 16:
            k = clamp((16 - span) / 8)
            mask = Image.new("L", (PW, PH))
            md = ImageDraw.Draw(mask)
            for r, b in self.geo["urban"]:
                if v.visible(b, 0):
                    xy = pv.ring(r)
                    if len(xy) >= 3:
                        md.polygon(xy, fill=int(255 * k), outline=int(140 * k), width=K)
            city = Image.blend(img, Image.new("RGB", (PW, PH), (118, 116, 110)), 0.38)
            img = Image.composite(city, img, mask)
            d = ImageDraw.Draw(img)
            for a, b, rank in self.geo["rail"]:
                if v.visible(b, 0):
                    d.line(pv.ring(a), fill=mixc((0, 0, 0), (60, 60, 60), k), width=K)
            for a, b, rank in self.geo["roads"]:
                if rank <= (7 if span > 6 else 10) and v.visible(b, 0):
                    d.line(pv.ring(a), fill=mixc((70, 70, 70), (168, 160, 140), k * (0.8 if rank > 5 else 1.0)),
                           width=K * (3 if (rank <= 4 and span < 4) else 2 if span < 6 else 1))

        river_rank = 4 if span > 120 else 6 if span > 40 else 9 if span > 8 else 12
        for a, b, rank in self.geo["rivers"][lod]:
            if rank <= river_rank and v.visible(b, 0):
                w = 2 if (rank <= 3 and span < 60) or span < 6 else 1
                d.line(pv.ring(a), fill=RIVER, width=w * K)

        china = mixc(self.faction_color("CHN", T), (230, 220, 200), 0.35)
        for dash in self.geo["dash_line"]:
            xy = pv.ring(dash)
            if any(0 <= x <= PW and 0 <= y <= PH for x, y in xy):
                d.line(xy, fill=china, width=K * (4 if span < 120 else 3 if span < 220 else 2))

        if self.overlays:
            img = self.draw_hatch(img, pv, lod, T)
            d = ImageDraw.Draw(img)

        tile = 512 * K
        ox = int(-v.cx * pv.s * 0.5) % tile
        oy = int(v.cy * pv.s * 0.5) % tile
        tex = self.terrain.crop((ox, oy, ox + PW, oy + PH))
        strength = 0.6 if sh.get("tactical") else 0.28
        img = Image.blend(img, ImageChops.multiply(img, tex), strength)
        if sh.get("tactical"):
            img = ImageChops.add(img, ImageChops.multiply(tex, Image.new("RGB", (PW, PH), (24, 26, 20))))
        d = ImageDraw.Draw(img)

        # glowing faction borders
        outlines = self.outlines[lod][0][1]
        for at, o in self.outlines[lod]:
            if at <= T:
                outlines = o
        glow = Image.new("RGB", (PW // 2, PH // 2))
        gd = ImageDraw.Draw(glow)
        crisp = []
        for f, rings in outlines.items():
            gcol = S.FACTIONS[f][1]
            if gcol is None:
                continue
            for r in rings:
                xy = pv.ring(r)
                xs = [p[0] for p in xy]
                ys = [p[1] for p in xy]
                if max(xs) < 0 or min(xs) > PW or max(ys) < 0 or min(ys) > PH:
                    continue
                gd.line([(x / 2, y / 2) for x, y in xy] + [(xy[0][0] / 2, xy[0][1] / 2)],
                        fill=mixc(mixc(gcol, (128, 128, 128), 0.3), (0, 0, 0), 0.5), width=6 * K, joint="curve")
                crisp.append((xy, gcol))
        glow = glow.filter(ImageFilter.GaussianBlur(9 * K)).resize((PW, PH), Image.BILINEAR)
        img = ImageChops.add(img, glow)
        d = ImageDraw.Draw(img)
        for xy, gcol in crisp:
            d.line(xy + xy[:1], fill=mixc(gcol, (255, 255, 255), 0.15), width=2 * K, joint="curve")
        return img

    def draw_hatch(self, img, pv, lod, T):
        PW, PH = W * K, H * K
        masks = {}
        for oid, (rings, bbox) in self.overlays[lod].items():
            p, q, k = self.tl.hatch_mix(oid, T)
            for f, a in ((p, 1 - k), (q, k)):
                if f is None or a <= 0.01:
                    continue
                polys = []
                for r in rings:
                    xy = pv.ring(r)
                    if len(xy) < 3:
                        continue
                    xs = [x for x, _ in xy]
                    ys = [y for _, y in xy]
                    if max(xs) < 0 or min(xs) > PW or max(ys) < 0 or min(ys) > PH:
                        continue
                    polys.append(xy)
                if not polys:
                    continue
                layer = Image.new("L", (PW, PH))
                md = ImageDraw.Draw(layer)
                for xy in polys:
                    md.polygon(xy, fill=int(255 * a))
                masks[f] = ImageChops.lighter(masks[f], layer) if f in masks else layer
        for f, mask in masks.items():
            fill, gcol = S.FACTIONS[f]
            tint = mask.point(lambda v_: int(v_ * 0.28))
            img = Image.composite(Image.new("RGB", (PW, PH), fill), img, tint)
            lines = ImageChops.multiply(mask, self.stripes).point(lambda v_: int(v_ * 0.55))
            img = Image.composite(Image.new("RGB", (PW, PH), gcol), img, lines)
            edge = mask.filter(ImageFilter.FIND_EDGES).point(lambda v_: int(min(255, v_ * 2) * 0.8))
            img = Image.composite(Image.new("RGB", (PW, PH), gcol), img, edge)
        return img

    # ------------------------------------------------------------ map overlays
    def draw_arrow(self, d, v, a, b, faction, p):
        fill, gcol = S.FACTIONS[faction]
        gcol = gcol or (220, 220, 220)
        pts = bezier(v.ll(*a), v.ll(*b), 0.18, 48, p)
        n = len(pts) - 1
        tip, prev = pts[-1], pts[-3]
        ang = math.atan2(tip[1] - prev[1], tip[0] - prev[0])
        head = 54
        body_end = int(n * (1 - min(0.6, head / max(1, self._length(pts)))))
        for glow_pass in (True, False):
            for k in range(max(1, body_end)):
                t = (k + 1) / n
                w = 8 + 30 * t
                if glow_pass:
                    d.line((pts[k], pts[k + 1]), fill=rgba(gcol, 50 * t), width=int(w + 18))
                else:
                    d.line((pts[k], pts[k + 1]), fill=rgba(mixc(fill, gcol, 0.55), 70 + 170 * t), width=int(w))
        for k in range(max(1, body_end)):
            t = (k + 1) / n
            d.line((pts[k], pts[k + 1]), fill=rgba((255, 255, 255), 30 + 110 * t), width=2)
        hw = 34
        base = (tip[0] - math.cos(ang) * head, tip[1] - math.sin(ang) * head)
        tri = [(tip[0] + math.cos(ang) * 4, tip[1] + math.sin(ang) * 4),
               (base[0] + math.cos(ang + math.pi / 2) * hw, base[1] + math.sin(ang + math.pi / 2) * hw),
               (base[0] + math.cos(ang - math.pi / 2) * hw, base[1] + math.sin(ang - math.pi / 2) * hw)]
        d.polygon(tri, fill=rgba(mixc(gcol, (255, 255, 255), 0.25), 245), outline=rgba((255, 255, 255), 200))

    @staticmethod
    def _length(pts):
        return sum(math.dist(pts[k], pts[k + 1]) for k in range(len(pts) - 1))

    def draw_arc(self, d, v, a, b, kind, dt):
        A, B = v.ll(*a), v.ll(*b)
        bend = 0.0 if kind == "b29" else -0.28 if kind != "pipe" else -0.12
        if kind == "pipe":
            p = ease(dt / 2.5)
            pts = bezier(A, B, bend, 64, p)
            gold = (255, 176, 70)
            d.line(pts, fill=rgba(gold, 60), width=16, joint="curve")
            d.line(pts, fill=rgba(gold, 230), width=5, joint="curve")
            for k in range(0, len(pts) - 1):
                if (k + int(dt * 12)) % 6 == 0:
                    x, y = pts[k]
                    d.ellipse((x - 4, y - 4, x + 4, y + 4), fill=rgba((255, 240, 200), 255))
            return
        if kind == "b29":
            self.draw_b29_flight(d, A, B, dt)
            return
        travel = 1.6
        p = ease(dt / travel)
        pts = bezier(A, B, bend, 64, 1.0)
        upto = int(64 * p)
        alpha = 220 * (1 - ease((dt - travel - 2.0) / 1.0))
        trail = (255, 190, 110) if kind == "kamikaze" else (235, 235, 235)
        for k in range(0, upto, 2):
            d.line((pts[k], pts[k + 1]), fill=rgba(trail, alpha * 0.8), width=2 if Z == 1 else 3)
        if dt < travel:
            x, y = pts[upto]
            nx, ny = pts[min(upto + 1, 64)]
            ang = math.atan2(ny - y, nx - x)
            if kind == "missile":
                d.ellipse((x - 6, y - 6, x + 6, y + 6), fill=rgba((255, 220, 150), 255))
                d.ellipse((x - 14, y - 14, x + 14, y + 14), outline=rgba((255, 150, 60), 120), width=3)
            else:
                s = 13 * Z
                shape = [(s * 1.4, 0), (-s, s * 0.9), (-s * 0.5, 0), (-s, -s * 0.9)]
                d.polygon([(x + px * math.cos(ang) - py * math.sin(ang), y + px * math.sin(ang) + py * math.cos(ang))
                           for px, py in shape], fill=rgba(trail if kind == "kamikaze" else (240, 240, 240), 255))
        elif kind in ("missile", "kamikaze"):
            self.draw_pulse(d, B, dt - travel)

    B29_TRAVEL = 8.0

    @staticmethod
    def _b29_parts():
        """Top view of a B-29 in metres (x forward, y to starboard): 30.2 m long, 43.1 m span."""
        def mirror(half):
            return half + [(x, -y) for x, y in reversed(half)]
        wing = mirror([(3.1, 1.4), (0.75, 20.6), (0.55, 21.3), (0.1, 21.6), (-1.35, 21.6), (-1.75, 21.2),
                       (-2.6, 1.4)])
        tail = mirror([(-10.6, 0.6), (-12.3, 4.6), (-12.7, 5.1), (-13.6, 5.1), (-14.3, 4.7), (-14.4, 0.4)])
        arc = [-math.pi / 2 + k * math.pi / 16 for k in range(17)]
        body = ([(-15.1, -0.45), (-11.0, -1.45)] + [(12.4 + 2.7 * math.cos(t), 1.45 * math.sin(t)) for t in arc]
                + [(-11.0, 1.45), (-15.1, 0.45)])
        glaze = [(12.6 + 2.45 * math.cos(t), 1.2 * math.sin(t)) for t in arc]
        nacelles = []
        for yc in (6.9, -6.9, 12.7, -12.7):
            aft = -4.6 if abs(yc) < 10 else -3.0
            nacelles.append([(6.4, yc - 0.55), (6.9, yc - 0.3), (7.0, yc), (6.9, yc + 0.3), (6.4, yc + 0.55),
                             (5.6, yc + 0.8), (aft + 0.7, yc + 0.7), (aft, yc), (aft + 0.7, yc - 0.7), (5.6, yc - 0.8)])
        fin = [(-8.2, 0.12), (-15.3, 0.25), (-15.3, -0.25), (-8.2, -0.12), (-5.2, 0)]
        return dict(body=body, wing=wing, tail=tail, glaze=glaze, nacelles=nacelles, fin=fin,
                    props=[(7.15, y) for y in (6.9, -6.9, 12.7, -12.7)])

    def draw_b29_flight(self, d, A, B, dt):
        p = clamp(dt / self.B29_TRAVEL)
        ang = math.atan2(B[1] - A[1], B[0] - A[0])
        ca, sa = math.cos(ang), math.sin(ang)
        x, y = lerp(A[0], B[0], p), lerp(A[1], B[1], p)
        m = 2.1 * Z
        fade = 1 - ease((dt - self.B29_TRAVEL + 0.8) / 0.8)
        if fade <= 0:
            return
        L = min(math.dist(A, (x, y)), 320 * Z)
        for side in (6.9, -6.9, 12.7, -12.7):
            n = 32
            for k in range(n):
                q0, q1 = k / n, (k + 1) / n
                al = 120 * fade * (1 - q0) ** 1.6 * (0.55 if abs(side) < 10 else 1.0)
                if al < 4:
                    continue
                w0, w1 = side * m * (1 + 0.5 * q0), side * m * (1 + 0.5 * q1)
                d.line((x - ca * (L * q0 + 10 * m) - sa * w0, y - sa * (L * q0 + 10 * m) + ca * w0,
                        x - ca * (L * q1 + 10 * m) - sa * w1, y - sa * (L * q1 + 10 * m) + ca * w1),
                       fill=rgba((236, 238, 242), al), width=max(1, int((1.4 + 2 * q0) * Z)))
        parts = self._b29_parts()

        def tr(poly, dx=0.0, dy=0.0):
            return [(x + dx + (px * ca - py * sa) * m, y + dy + (px * sa + py * ca) * m) for px, py in poly]
        sh = (16 * Z, 22 * Z)
        for key in ("wing", "tail", "body"):
            d.polygon(tr(parts[key], *sh), fill=rgba((0, 0, 0), 70 * fade))
        for poly in parts["nacelles"]:
            d.polygon(tr(poly, *sh), fill=rgba((0, 0, 0), 70 * fade))
        metal, edge, dark = (206, 210, 214), (120, 126, 134), (150, 156, 162)
        d.polygon(tr(parts["tail"]), fill=rgba(metal, 255 * fade), outline=rgba(edge, 255 * fade))
        d.polygon(tr(parts["wing"]), fill=rgba(metal, 255 * fade), outline=rgba(edge, 255 * fade))
        for poly in parts["nacelles"]:
            d.polygon(tr(poly), fill=rgba(dark, 255 * fade), outline=rgba(edge, 255 * fade))
        d.polygon(tr(parts["body"]), fill=rgba((222, 225, 228), 255 * fade), outline=rgba(edge, 255 * fade))
        d.polygon(tr(parts["fin"]), fill=rgba(edge, 255 * fade))
        d.polygon(tr(parts["glaze"]), fill=rgba((96, 120, 140), 230 * fade))
        for k in range(3):
            gx = 13.0 + k * 0.6
            d.line(tr([(gx, -1.0), (gx, 1.0)]), fill=rgba((200, 214, 224), 160 * fade), width=1)
        for px, py in parts["props"]:
            d.line(tr([(px, py - 2.5), (px, py + 2.5)]), fill=rgba((40, 40, 44), 90 * fade), width=max(1, int(2 * Z)))

    def draw_pulse(self, d, xy, dt, color=(255, 160, 60)):
        if dt < 0 or dt > 3.0:
            return
        x, y = xy
        fade = 1 - dt / 3.0
        for k in range(3):
            ph = ((dt * 0.9 + k / 3) % 1.0)
            r = 10 + ph * 90
            d.ellipse((x - r, y - r, x + r, y + r), outline=rgba(color, 200 * (1 - ph) * fade), width=3)
        for r, a in ((26, 50), (14, 120), (6, 255)):
            d.ellipse((x - r, y - r, x + r, y + r), fill=rgba(mixc(color, (255, 255, 230), 0.4), a * fade))

    def draw_unit(self, d, xy, faction, code, name, kind, alpha, hp=None, rank="XX", parent=""):
        """Counter: FM 21-30 branch symbol with the size mark above it, designation box to its
        right, strength bar under both, name plate (and parent formation) below."""
        fill, gcol = S.FACTIONS[faction]
        gcol = gcol or (200, 200, 200)
        x, y = xy[0], xy[1] - 10 * (1 - alpha)
        a = 255 * alpha
        bw, bh = 54, 34
        x0, y0 = x - bw / 2, y - bh / 2
        x1, y1 = x0 + bw, y0 + bh
        fc = font("sans_m", 17 if len(code) < 4 else 14)
        cw = max(40, fc.getlength(code) + 14)
        cx0 = x1 + 4
        d.text((x0 + 2, y0 - 16), rank, font=font("sans_m", 12), fill=rgba(CREAM, a))
        d.rectangle((x0 + 3, y0 + 4, cx0 + cw + 3, y1 + 10), fill=rgba((0, 0, 0), a * 0.45))
        if hp is not None:
            d.rectangle((x0, y1 + 1, cx0 + cw, y1 + 7), fill=rgba((10, 10, 10), a * 0.9))
            col = mixc((220, 60, 50), (120, 210, 90), clamp((hp - 0.2) / 0.6))
            d.rectangle((x0 + 1, y1 + 2, x0 + 1 + (cx0 + cw - x0 - 2) * clamp(hp), y1 + 6), fill=rgba(col, a))
        d.rectangle((x0, y0, x1, y1), fill=rgba(mixc(fill, (255, 255, 255), 0.15), a * 0.95),
                    outline=rgba((235, 235, 235), a), width=2)
        ic = rgba((240, 240, 240), a)
        cx = x0 + bw / 2
        if kind in ("inf", "abn", "marine", "hq"):
            d.line((x0 + 3, y0 + 3, x1 - 3, y1 - 3), fill=ic, width=2)
            d.line((x0 + 3, y1 - 3, x1 - 3, y0 + 3), fill=ic, width=2)
            if kind == "abn":
                d.arc((cx - 11, y1 - 13, cx + 11, y1 + 9), 180, 360, fill=ic, width=2)
            if kind == "marine":
                d.line((cx, y0 + 6, cx, y1 - 6), fill=ic, width=2)
                d.arc((cx - 8, y1 - 16, cx + 8, y1 - 4), 0, 180, fill=ic, width=2)
            if kind == "hq":
                d.line((x0, y1, x0, y1 + 10), fill=ic, width=2)
        elif kind == "cav":
            d.line((x0 + 3, y1 - 3, x1 - 3, y0 + 3), fill=ic, width=2)
        elif kind in ("armor", "mech"):
            d.rounded_rectangle((x0 + 10, y0 + 8, x1 - 10, y1 - 8), 9, outline=ic, width=2)
            if kind == "mech":
                d.line((x0 + 3, y1 - 3, x1 - 3, y0 + 3), fill=ic, width=2)
        elif kind == "art":
            d.ellipse((cx - 5, y - 5, cx + 5, y + 5), fill=ic)
        d.rectangle((cx0, y0, cx0 + cw, y1), fill=rgba(mixc(fill, (0, 0, 0), 0.2), a * 0.95),
                    outline=rgba((235, 235, 235), a * 0.8), width=1)
        d.text((cx0 + cw / 2, y + 1), code, font=fc, fill=rgba((255, 255, 255), a), anchor="mm")
        if not name and not parent:
            return
        f = font("sans_m", 16)
        fp = font("sans_m", 13)
        tw = f.getlength(name) if name else 0
        pw = fp.getlength(parent) + (8 if name else 0) if parent else 0
        ly = y1 + 10
        d.rectangle((x0, ly, x0 + tw + pw + 16, ly + 24), fill=rgba((8, 10, 14), a * 0.8))
        d.rectangle((x0, ly, x0 + 3, ly + 24), fill=rgba(gcol, a))
        if name:
            d.text((x0 + 9, ly + 12), name, font=f, fill=rgba((240, 240, 240), a), anchor="lm")
        if parent:
            d.text((x0 + 9 + tw + (8 if name else 0), ly + 13), parent, font=fp, fill=rgba((176, 180, 176), a), anchor="lm")

    def draw_route(self, d, pts, faction, alpha):
        gcol = S.FACTIONS[faction][1] or (220, 220, 220)
        if len(pts) < 2 or math.dist(pts[0], pts[-1]) < 12:
            return
        for k in range(len(pts) - 1):
            (ax, ay), (bx, by) = pts[k], pts[k + 1]
            L = math.dist((ax, ay), (bx, by))
            n = max(1, int(L / 14))
            for j in range(0, n, 2):
                p0, p1 = j / n, min(1.0, (j + 1) / n)
                d.line((lerp(ax, bx, p0), lerp(ay, by, p0), lerp(ax, bx, p1), lerp(ay, by, p1)),
                       fill=rgba(gcol, 170 * alpha), width=3)
        (ax, ay), (bx, by) = pts[-2], pts[-1]
        ang = math.atan2(by - ay, bx - ax)
        h = 13
        d.polygon([(bx, by), (bx - h * math.cos(ang - 0.45), by - h * math.sin(ang - 0.45)),
                   (bx - h * math.cos(ang + 0.45), by - h * math.sin(ang + 0.45))], fill=rgba(gcol, 200 * alpha))

    def draw_units(self, d, v, sh, local, T):
        for faction, code, name, xy, ukind, frac, opts in sh.get("units", []):
            t0 = sh["start"] + frac * sh["dur"]
            al = ease((T - t0) / 0.35) * (1 - ease((local - sh["dur"] + 0.4) / 0.35))
            if "until" in opts:
                al *= 1 - ease((T - opts["until"]) / 0.5)
            if al <= 0:
                continue
            pos = path_pos(xy, T)
            if not isinstance(xy[0], (int, float)) and xy[0][0] - 1.2 < T < xy[-1][0]:
                ahead = [ui(v.ll(*pos))] + [ui(v.ll(*p)) for t, p in xy if t > T]
                self.draw_route(d, ahead, faction, al * 0.9)
            self.draw_unit(d, ui(v.ll(*pos)), faction, code, name, ukind, al,
                           hp=keyval(opts.get("hp"), T) if opts.get("hp") else None,
                           rank=opts.get("rank", "XX"), parent=opts.get("parent", ""))

    def puff(self, d, x, y, age, size=1.0, life=0.9):
        if age < 0 or age > life:
            return
        q = age / life
        s = size * Z
        if age < 0.22:
            r = 10 * s * (1 - age / 0.22) + 3 * s
            d.ellipse((x - r * 1.8, y - r * 1.8, x + r * 1.8, y + r * 1.8), fill=rgba((255, 170, 70), 90))
            d.ellipse((x - r, y - r, x + r, y + r), fill=rgba((255, 238, 190), 240))
        r = (6 + q * 34) * s
        d.ellipse((x - r, y - r, x + r, y + r), outline=rgba((255, 150, 60), 170 * (1 - q)), width=max(1, int(2 * s)))
        r = (5 + q * 15) * s
        d.ellipse((x - r, y - r - q * 10 * s, x + r, y + r - q * 10 * s), fill=rgba((70, 64, 58), 110 * (1 - q)))

    def draw_bombard(self, d, v, b, T):
        (lon, lat), rad, t0, t1 = b[:4]
        rate = b[4] if len(b) > 4 else 6
        size = b[5] if len(b) > 5 else 1.0
        if T < t0 or T > t1 + 1:
            return
        cx, cy = v.ll(lon, lat)
        R = rad * v.s
        cur = int((T - t0) * rate)
        for j in range(max(0, cur - int(rate) - 1), cur + 1):
            ts = t0 + j / rate
            if ts > t1:
                break
            ang, rr = rnd(lon, j, 1) * 6.283, math.sqrt(rnd(lat, j, 2))
            x = cx + math.cos(ang) * R * rr
            y = cy + math.sin(ang) * R * rr * 0.7
            self.puff(d, x, y, T - ts, size)

    def draw_battle(self, d, dm, v, b, T):
        (lon, lat), t0, t1 = b[:3]
        adv = b[3] if len(b) > 3 else 0.75
        att, dfn = (b[4], b[5]) if len(b) > 5 else ("US", "JAPAN")
        al = ease((T - t0) / 0.4) * (1 - ease((T - t1) / 0.5))
        if al <= 0:
            return
        mx, my = v.ll(lon, lat)
        for j in range(int((T - t0) * 5) - 5, int((T - t0) * 5) + 1):
            ts = t0 + j / 5
            if j < 0 or ts > t1:
                continue
            ang, rr = rnd(lon, lat, j) * 6.283, 0.35 + 0.65 * rnd(lat, j)
            self.puff(dm, mx + math.cos(ang) * 70 * rr * Z, my + math.sin(ang) * 50 * rr * Z, T - ts, 0.8)
        x, y = ui((mx, my))
        a = 255 * al
        pulse = 0.5 + 0.5 * math.sin(T * 9)
        r = 19
        d.ellipse((x - r - 6, y - r - 6, x + r + 6, y + r + 6), outline=rgba((255, 140, 50), a * (0.3 + 0.5 * pulse)), width=3)
        d.ellipse((x - r, y - r, x + r, y + r), fill=rgba((24, 18, 14), a * 0.92), outline=rgba((235, 200, 140), a), width=2)
        for sgn in (1, -1):
            d.line((x - 10 * sgn, y + 10, x + 10 * sgn, y - 10), fill=rgba((240, 232, 214), a), width=3)
            d.line((x - 10 * sgn - 4 * sgn, y + 6, x - 10 * sgn + 4 * sgn, y + 14), fill=rgba((240, 232, 214), a), width=3)
        share = lerp(0.5, adv, ease_io3((T - t0) / max(0.5, t1 - t0)))
        bw = 74
        bx0, by0 = x - bw / 2, y + r + 8
        d.rectangle((bx0 - 1, by0 - 1, bx0 + bw + 1, by0 + 8), fill=rgba((0, 0, 0), a * 0.8))
        d.rectangle((bx0, by0, bx0 + bw * share, by0 + 7), fill=rgba(S.FACTIONS[att][1], a))
        d.rectangle((bx0 + bw * share, by0, bx0 + bw, by0 + 7), fill=rgba(S.FACTIONS[dfn][1], a))

    SHIP = {"C": (46, 11), "B": (40, 9), "D": (24, 5), "T": (28, 8), "L": (12, 5)}

    def draw_ship(self, d, x, y, ang, kind, faction, al, moving, size=1.0):
        L, Bm = (q * size * Z for q in self.SHIP[kind])
        ca, sa = math.cos(ang), math.sin(ang)

        def P(u, w):
            return x + u * ca - w * sa, y + u * sa + w * ca
        a = 255 * al
        if moving:
            for side in (1, -1):
                d.line((P(-L * 0.45, side * Bm * 0.4), P(-L * 1.6, side * L * 0.55)), fill=rgba((215, 225, 230), 90 * al), width=2)
            d.line((P(-L * 0.5, 0), P(-L * 2.2, 0)), fill=rgba((200, 215, 225), 60 * al), width=max(2, int(Bm * 0.5)))
        hull = [P(L / 2, 0), P(L * 0.28, Bm / 2), P(-L / 2, Bm / 2), P(-L / 2, -Bm / 2), P(L * 0.28, -Bm / 2)]
        d.polygon([(px + 3, py + 3) for px, py in hull], fill=rgba((0, 0, 0), a * 0.45))
        base = mixc(S.FACTIONS[faction][0], (170, 172, 176), 0.55)
        if kind == "C":
            deck = [P(L / 2, -Bm * 0.55), P(L / 2, Bm * 0.55), P(-L / 2, Bm * 0.55), P(-L / 2, -Bm * 0.55)]
            d.polygon(hull, fill=rgba(base, a))
            d.polygon(deck, fill=rgba(mixc(base, (60, 60, 60), 0.35), a), outline=rgba((230, 230, 230), a * 0.8))
            d.polygon([P(L * 0.1, Bm * 0.55), P(L * 0.1, Bm * 0.85), P(-L * 0.1, Bm * 0.85), P(-L * 0.1, Bm * 0.55)],
                      fill=rgba((220, 220, 220), a))
        else:
            d.polygon(hull, fill=rgba(base, a), outline=rgba((235, 235, 235), a * 0.8))
            if kind in ("B", "D"):
                for u in ((0.25, -0.25) if kind == "B" else (0.2,)):
                    r = Bm * 0.32
                    cx, cy = P(L * u, 0)
                    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=rgba((235, 235, 235), a))
            elif kind == "T":
                d.polygon([P(-L * 0.15, -Bm * 0.3), P(-L * 0.15, Bm * 0.3), P(-L * 0.35, Bm * 0.3), P(-L * 0.35, -Bm * 0.3)],
                          fill=rgba((235, 235, 235), a))
        return P

    def draw_fleet(self, d, v, fl, T):
        path = fl["path"]
        t_in = fl.get("at", path[0][0])
        al = ease((T - t_in) / 0.6) * (1 - ease((T - fl.get("until", 1e9)) / 0.6))
        if al <= 0:
            return
        pos = path_pos(path, T)
        x, y = v.ll(*pos)
        nxt = path_pos(path, T + 0.08)
        prv = path_pos(path, T - 0.08)
        X1, Y1 = v.ll(*nxt)
        X0, Y0 = v.ll(*prv)
        moving = math.dist((X0, Y0), (X1, Y1)) > 0.05
        if moving:
            ang = math.atan2(Y1 - Y0, X1 - X0)
        else:
            (ax, ay), (bx, by) = v.ll(*path[-2][1]) if len(path) > 1 else (x - 1, y), v.ll(*path[-1][1])
            ang = math.atan2(by - ay, bx - ax)
        ships = fl.get("ships", "BCDDTTTT")
        sp = fl.get("spacing", 34) * Z * fl.get("size", 1.4)
        ca, sa = math.cos(ang), math.sin(ang)
        fire = fl.get("fire")
        for k, kind in enumerate(ships):
            r = (k + 1) // 2
            side = 1 if k % 2 else -1
            u = -r * sp * 0.85 + (rnd(k, 3) - 0.5) * sp * 0.3
            w = side * r * sp * 0.55 + (rnd(k, 4) - 0.5) * sp * 0.3
            bob = math.sin(T * 1.3 + k) * 1.2
            sx, sy = x + u * ca - w * sa, y + u * sa + w * ca + bob
            P = self.draw_ship(d, sx, sy, ang, kind, fl["f"], al, moving, fl.get("size", 1.4))
            if fire and fire[0] <= T <= fire[1] and kind in "BD":
                ph = (T * 1.6 + rnd(k, 9)) % 1.0
                if ph < 0.12:
                    fx, fy = P(0, -self.SHIP[kind][1] * Z * 1.7)
                    rr = 9 * Z * (1 - ph / 0.12) + 3
                    d.ellipse((fx - rr, fy - rr, fx + rr, fy + rr), fill=rgba((255, 226, 160), 230 * al))
                    d.ellipse((fx - rr * 2, fy - rr * 2, fx + rr * 2, fy + rr * 2), fill=rgba((255, 160, 70), 70 * al))
        if fl.get("label"):
            self.fleet_labels.append((ui((x, y)), fl["label"], fl["f"], al, fl.get("flag")))

    @staticmethod
    def draw_us_flag(d, x, y, w, h, al):
        """48-star flag, as flown in 1945."""
        a = 255 * al
        d.rectangle((x - 1, y - 1, x + w + 1, y + h + 1), fill=rgba((10, 10, 12), a * 0.7))
        for k in range(13):
            d.rectangle((x, y + h * k / 13, x + w, y + h * (k + 1) / 13),
                        fill=rgba((178, 34, 52) if k % 2 == 0 else (245, 245, 240), a))
        cw, ch = w * 0.4, h * 7 / 13
        d.rectangle((x, y, x + cw, y + ch), fill=rgba((40, 52, 110), a))
        for r in range(6):
            for c in range(8):
                sx, sy = x + cw * (c + 0.5) / 8, y + ch * (r + 0.5) / 6
                d.rectangle((sx - 0.35, sy - 0.35, sx + 0.35, sy + 0.35), fill=rgba((250, 250, 250), a))

    def draw_landing(self, d, v, L, T):
        A, B = v.ll(*L["frm"]), v.ll(*L["to"])
        t0, t1 = L["t"]
        if T < t0 or T > t1 + 2.0:
            return
        n = L.get("n", 14)
        width = L.get("width", 160) * Z
        ang = math.atan2(B[1] - A[1], B[0] - A[0])
        px, py = -math.sin(ang), math.cos(ang)
        for k in range(n):
            off = (k / max(1, n - 1) - 0.5) * width
            j = (rnd(k, 11) - 0.5) * 18 * Z
            sx, sy = A[0] + px * (off * 1.25 + j), A[1] + py * (off * 1.25 + j)
            ex, ey = B[0] + px * off, B[1] + py * off
            tk = t0 + (t1 - t0) * 0.35 * rnd(k, 12)
            du = (t1 - t0) * 0.6 * (0.85 + 0.3 * rnd(k, 13))
            p = (T - tk) / du
            if p < 0:
                continue
            al = ease(p * 4) * (1 - ease((T - tk - du - 0.6) / 1.0))
            if al <= 0:
                continue
            e = ease_io3(min(1.0, p))
            x, y = lerp(sx, ex, e), lerp(sy, ey, e)
            if p < 1:
                self.draw_ship(d, x, y, ang, "L", L["f"], al, True, 1.4)
            else:
                age = T - tk - du
                if age < 0.6:
                    r = 4 + age * 30
                    d.ellipse((x - r, y - r, x + r, y + r), outline=rgba((230, 240, 245), 200 * (1 - age / 0.6)), width=2)
                d.ellipse((x - 3, y - 3, x + 3, y + 3), fill=rgba(S.FACTIONS[L["f"]][1], 220 * al))

    def draw_plan(self, img, v, T):
        plan = S.PLAN
        span = W / v.s
        pa = clamp((math.log(0.45) - math.log(span)) / (math.log(0.45) - math.log(0.09)))
        if pa <= 0:
            return img
        pv = v.scaled(K)
        layer = Image.new("RGB", img.size, plan["street"])
        md = ImageDraw.Draw(layer)

        def poly(r):
            return [pv.ll(lon, lat) for lon, lat in r]
        for r in self.plan_blocks:
            md.polygon(poly(r), fill=plan["block"])
        for r in plan.get("roads", []):
            md.line(poly(r), fill=plan["road"], width=int(max(2, 0.00028 * pv.s)))
        for r in self.plan_water:
            md.polygon(poly(r), fill=plan["water"], outline=plan["water_edge"])
        for r in plan["parks"]:
            md.polygon(poly(r), fill=plan["park"])
        for r in plan["grounds"]:
            md.polygon(poly(r), fill=plan["ground"])
        rr = max(2.0, 0.00013 * pv.s)
        for lon, lat, k in self.plan_trees:
            x, y = pv.ll(lon, lat)
            q = rr * (0.7 + 0.6 * k)
            md.ellipse((x - q, y - q, x + q, y + q), fill=plan["tree"] if k > 0.4 else plan["tree2"])
        for r in plan["grounds"]:
            md.line(poly(r) + poly(r)[:1], fill=plan["wall"], width=int(max(2, 3 * K * Z)))
        for name, r, style in plan["buildings"]:
            if style == "ruin":
                md.polygon(poly(r), fill=plan["ruin"], outline=plan["ruin_edge"])
            else:
                md.polygon(poly(r), fill=plan["bldg"], outline=plan["bldg_edge"])
        if pa >= 1:
            return layer
        return Image.blend(img, layer, pa)

    def draw_lights(self, d, v, T):
        span = W / v.s
        if span > 0.2:
            return
        L = 0.012 * v.s
        for k, (lon, lat) in enumerate(S.PLAN.get("lights", [])):
            x, y = v.ll(lon, lat)
            ang = -math.pi / 2 + math.sin(T * 0.5 + k * 1.9) * 1.1 + k
            for w, a in ((0.14, 12), (0.07, 18)):
                d.polygon([(x, y), (x + L * math.cos(ang - w), y + L * math.sin(ang - w)),
                           (x + L * math.cos(ang + w), y + L * math.sin(ang + w))], fill=rgba((230, 236, 255), a))

    def draw_cities(self, d, v, sh, local, alpha):
        span = UW / v.s
        if span < 0.3:
            return
        max_rank = 0 if span > 250 else 1 if span > 150 else 2 if span > 90 else 3 if span > 45 else \
            5 if span > 15 else 7 if span > 4 else 10
        taken = [ui(v.ll(lab[1], lab[2])) for lab in sh.get("labels", [])]
        taken += [ui(v.ll(*path_pos(u[3], -1e9))) for u in sh.get("units", [])]
        f = font("sans", 15 if span > 45 else 16)
        a = 255 * alpha * (0.85 if not sh.get("tactical") else 1.0)
        placed = 0
        for c in self.geo["cities"]:
            if c["rank"] > max_rank:
                break
            x, y = ui(v.pt(c["lon"], c["my"]))
            if not (60 < x < UW - 160 and 150 < y < UH - 120):
                continue
            if any(abs(x - tx) < 120 and abs(y - ty) < 40 for tx, ty in taken):
                continue
            taken.append((x, y))
            d.rectangle((x - 2.5, y - 2.5, x + 2.5, y + 2.5), fill=rgba((175, 172, 165), a))
            d.text((x + 8, y), c["name"], font=f, fill=rgba((150, 150, 148), a), anchor="lm")
            placed += 1
            if placed >= getattr(S, "CITY_LIMIT", 45):
                break

    def draw_label(self, d, v, label, alpha):
        name, lon, lat, *rest = label
        kind = rest[0] if rest else "name"
        x, y = ui(v.ll(lon, lat))
        a = 255 * alpha
        if kind == "city":
            d.ellipse((x - 9, y - 9, x + 9, y + 9), outline=rgba(CREAM, a * 0.7), width=2)
            d.ellipse((x - 4, y - 4, x + 4, y + 4), fill=rgba(CREAM, a))
            text(d, (x + 14, y), name, font("sans_m", 21), rgba(CREAM, a), "lm")
        elif kind == "gate":
            d.rectangle((x - 6, y - 6, x + 6, y + 6), fill=rgba((30, 26, 20), a), outline=rgba(CREAM, a), width=2)
            text(d, (x + 12, y), name, font("sans_m", 17), rgba((222, 214, 196), a), "lm")
        elif kind == "bldg":
            text(d, (x, y), name, font("sans_m", 18), rgba(CREAM, a), "mm")
        elif kind == "beach":
            dx, dy = rest[1] if len(rest) > 1 else (0, -40)
            sand = (240, 210, 140)
            tx, ty = x + dx, y + dy
            d.line((x, y, tx, ty), fill=rgba(sand, a * 0.85), width=2)
            d.ellipse((x - 10, y - 10, x + 10, y + 10), outline=rgba(sand, a), width=2)
            d.polygon([(x, y - 5), (x + 5, y), (x, y + 5), (x - 5, y)], fill=rgba(sand, a))
            f = font("sans_m", 20)
            anchor = "rm" if dx < 0 else "lm" if dx > 0 else ("mb" if dy < 0 else "mt")
            pad = 8 if dx else 0
            ox = -pad if dx < 0 else pad
            oy = 0 if dx else (-6 if dy < 0 else 6)
            bx = d.textbbox((tx + ox, ty + oy), name, font=f, anchor=anchor)
            d.rectangle((bx[0] - 8, bx[1] - 5, bx[2] + 8, bx[3] + 5), fill=rgba((14, 14, 12), a * 0.82),
                        outline=rgba(sand, a * 0.9), width=1)
            d.text((tx + ox, ty + oy), name, font=f, fill=rgba((250, 236, 200), a), anchor=anchor)
        elif kind == "warn":
            f = font("sans_m", 22)
            bx = d.textbbox((x, y), name, font=f, anchor="mm")
            d.rectangle((bx[0] - 12, bx[1] - 7, bx[2] + 12, bx[3] + 7), fill=rgba((120, 20, 22), a * 0.9),
                        outline=rgba((230, 120, 110), a), width=1)
            d.text((x, y), name, font=f, fill=rgba((255, 236, 230), a), anchor="mm")
        else:
            text(d, (x, y), name, font("serif", 26), rgba(CREAM, a * 0.92), "mm")

    # ------------------------------------------------------------ HUD
    def draw_hud(self, d, v, i, sh, local, alpha):
        a = 255 * alpha
        L = 28
        for (x, y, sx, sy) in ((22, 22, 1, 1), (UW - 22, 22, -1, 1), (22, UH - 22, 1, -1), (UW - 22, UH - 22, -1, -1)):
            d.line((x, y, x + L * sx, y), fill=rgba(GRAY, a * 0.7), width=2)
            d.line((x, y, x, y + L * sy), fill=rgba(GRAY, a * 0.7), width=2)

        chap, sub = sh["chapter"]
        prev = self.tl.shots[i - 1] if i else None
        k = 1.0 if prev and prev.get("chapter", (None,))[0] == chap else ease(local / 0.6)
        dx = -24 * (1 - k)
        ca = a * k
        d.text((52 + dx, 40), "架空推演  ·  ALT HISTORY", font=font("sans_m", 15), fill=rgba(RED_TAG, ca))
        text(d, (50 + dx, 60), chap, font("serif", 40), rgba(CREAM, ca))
        d.text((52 + dx, 114), sub, font=font("sans", 15), fill=rgba(GRAY, ca))

        dates = sh.get("date", [(0, "")])
        cur, since = dates[0][1], 0.0
        for frac, s in dates:
            if local >= frac * sh["dur"]:
                cur, since = s, local - frac * sh["dur"]
        changed = not (prev and prev.get("date") and prev["date"][-1][1] == cur and since == local)
        kd = ease(since / 0.45) if changed else 1.0
        d.text((UW - 52, 40), S.HUD_TAG, font=font("sans_m", 13), fill=rgba(GRAY, a), anchor="ra")
        text(d, (UW - 50, 58 - 10 * (1 - kd)), cur, font("serif", 44), rgba(CREAM, a * kd), "ra")
        d.text((UW - 52, 116), S.date_note(cur), font=font("sans", 15), fill=rgba(GRAY, a), anchor="ra")

        if sh.get("tactical"):
            name, detail = sh["tactical"]
            ta = a * ease((local - 0.8) / 0.5)
            d.text((UW - 52, 160), "战术图  ·  TACTICAL", font=font("sans_m", 14), fill=rgba(RED_TAG, ta), anchor="ra")
            text(d, (UW - 50, 180), name, font("serif", 36), rgba(CREAM, ta), "ra")
            d.text((UW - 52, 230), detail, font=font("sans", 15), fill=rgba(GRAY, ta), anchor="ra")

        # scale bar + coordinates
        km_per_px = 111.32 * math.cos(math.radians(v.lat_center())) / v.s
        nice = min((0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000), key=lambda n: abs(n / km_per_px - 140))
        px = nice / km_per_px / Z
        x1, y = UW - 56, UH - 64
        d.line((x1 - px, y, x1, y), fill=rgba(GRAY, a), width=2)
        for xx in (x1 - px, x1):
            d.line((xx, y - 6, xx, y + 6), fill=rgba(GRAY, a), width=2)
        d.text((x1, y - 10), f"{nice:g} km" if nice >= 1 else f"{int(nice * 1000)} m", font=font("sans", 14), fill=rgba(GRAY, a), anchor="rb")
        lat = v.lat_center()
        lon = (v.cx + 180) % 360 - 180
        d.text((x1, y + 12), f"{abs(lat):.2f}°{'N' if lat >= 0 else 'S'}   {abs(lon):.2f}°{'E' if lon >= 0 else 'W'}",
               font=font("sans", 13), fill=rgba(GRAY, a * 0.8), anchor="ra")

    def draw_territory(self, d, T, alpha):
        shares = {f: 0.0 for f, _ in S.TERRITORY}
        for c in self.countries:
            p, q, k = self.tl.faction_mix(c["iso"], T)
            if p in shares:
                shares[p] += c["area"] * (1 - k)
            if q in shares:
                shares[q] += c["area"] * k
        a = 255 * alpha
        x0, y0, w = 40, 846, 400
        d.rectangle((x0, y0, x0 + w, y0 + 34 + 30 * len(S.TERRITORY)), fill=rgba((10, 12, 16), a * 0.72),
                    outline=rgba((70, 74, 84), a * 0.8))
        d.text((x0 + 14, y0 + 10), "领土占比  ·  TERRITORY", font=font("sans_m", 13), fill=rgba(GRAY, a))
        for k, (f, name) in enumerate(S.TERRITORY):
            y = y0 + 40 + k * 30
            fill, gcol = S.FACTIONS[f]
            d.rectangle((x0 + 14, y, x0 + 36, y + 14), fill=rgba(fill, a), outline=rgba(gcol, a))
            d.text((x0 + 46, y + 7), name, font=font("sans", 15), fill=rgba((215, 215, 215), a), anchor="lm")
            share = shares[f] / self.world_area
            bx = x0 + 236
            d.rectangle((bx, y + 3, bx + 100, y + 11), fill=rgba((40, 44, 52), a))
            d.rectangle((bx, y + 3, bx + 100 * min(1, share / 0.25), y + 11), fill=rgba(gcol, a))
            d.text((x0 + w - 14, y + 7), f"{share * 100:.0f}%", font=font("sans_m", 15),
                   fill=rgba((230, 230, 230), a), anchor="rm")

    def draw_subtitle(self, d, sh, local):
        subs = sh.get("subs", [])
        for k, (frac, s) in enumerate(subs):
            start = frac * sh["dur"]
            end = subs[k + 1][0] * sh["dur"] if k + 1 < len(subs) else sh["dur"]
            al = window(local, start, end - start - 0.05, 0.25, 0.25)
            if al > 0:
                f = font("sans_m", getattr(S, "SUB_SIZE", 28))
                tw = f.getlength(s)
                y = UH - 72 if Z == 1 else UH - 62
                for g in range(6):
                    pad = 70 - g * 10
                    d.rectangle((UW / 2 - tw / 2 - pad, y - 24, UW / 2 + tw / 2 + pad, y + 24),
                                fill=(0, 0, 0, int(28 * al)))
                if Z == 1:
                    text(d, (UW / 2, y), s, f, rgba((238, 238, 238), 255 * al), "mm")
                else:
                    d.text((UW / 2, y), s, font=f, fill=rgba((248, 246, 240), 255 * al), anchor="mm",
                           stroke=2.2, stroke_fill=(0, 0, 0, int(230 * al)))

    # ------------------------------------------------------------ panels
    def draw_panel(self, d, sh, local):
        p = sh["panel"]
        start = p["at"] * sh["dur"]
        al = window(local, start, sh["dur"] - start - 0.2, 0.4, 0.5)
        if al <= 0:
            return
        a = 255 * al
        x0, y0, w = 50 - 20 * (1 - ease((local - start) / 0.4)), 160, 470
        rows = len(p["items"])
        d.rectangle((x0, y0, x0 + w, y0 + 50 + rows * 66), fill=rgba((12, 13, 17), a * 0.82),
                    outline=rgba((120, 40, 40), a))
        d.rectangle((x0, y0, x0 + w, y0 + 38), fill=rgba((90, 22, 24), a * 0.9))
        d.text((x0 + 16, y0 + 19), p["header"], font=font("sans_m", 17), fill=rgba(CREAM, a), anchor="lm")
        picked = local >= p["pick_at"] * sh["dur"]
        pk = ease((local - p["pick_at"] * sh["dur"]) / 0.4)
        for k, (title, desc) in enumerate(p["items"]):
            y = y0 + 48 + k * 66
            ia = a * ease((local - start - 0.15 - k * 0.15) / 0.3)
            dim = 0.45 if picked and k != p["pick"] else 1.0
            if picked and k == p["pick"]:
                d.rectangle((x0 + 8, y - 2, x0 + 8 + (w - 16) * pk, y + 58), fill=rgba((150, 28, 36), ia * 0.45))
                d.rectangle((x0 + 8, y - 2, x0 + 11, y + 58), fill=rgba(GOLD, ia))
            d.rectangle((x0 + 22, y + 9, x0 + 62, y + 49), outline=rgba(GOLD, ia * dim), width=2)
            d.text((x0 + 42, y + 29), str(k + 1), font=font("serif", 20), fill=rgba(GOLD, ia * dim), anchor="mm")
            d.text((x0 + 78, y + 6), title, font=font("serif", 22), fill=rgba(CREAM, ia * dim))
            d.text((x0 + 78, y + 36), desc, font=font("sans", 14), fill=rgba(GRAY, ia * dim))

    def draw_event(self, d, ov, sh, local):
        e = sh["event"]
        start = e["at"] * sh["dur"]
        dur = min(e["press"] + 0.7, sh["dur"] - start - 0.05)
        al = window(local, start, dur, 0.35, 0.4)
        if al <= 0:
            return
        a = 255 * al
        w = 450
        x0 = UW - 50 - w + 40 * (1 - ease((local - start) / 0.35))
        y0 = 260
        f_body = font("sans", 17)
        lines = wrap(e["body"], f_body, w - 40)
        h = 120 + 150 + 16 + len(lines) * 27 + 70
        d.rectangle((x0, y0, x0 + w, y0 + h), fill=rgba((14, 13, 12), a * 0.9), outline=rgba((110, 96, 70), a))
        d.text((x0 + 20, y0 + 16), "事件  ·  EVENT", font=font("sans_m", 13), fill=rgba(GRAY, a))
        d.text((x0 + 20, y0 + 36), e["title"], font=font("serif", 30), fill=rgba(CREAM, a))
        d.text((x0 + 20, y0 + 82), e["en"], font=font("sans", 12), fill=rgba(GRAY, a))
        art = self.art[e["art"]].convert("RGBA")
        art.putalpha(int(a))
        paste(ov, art, (x0 + 20, y0 + 106))
        y = y0 + 106 + 150 + 16
        for ln in lines:
            d.text((x0 + 20, y), ln, font=f_body, fill=rgba((210, 205, 195), a))
            y += 27
        pressed = local - start > e["press"]
        by = y0 + h - 58
        d.rectangle((x0 + 20, by, x0 + w - 20, by + 40),
                    fill=rgba((120, 92, 44) if pressed else (64, 50, 28), a), outline=rgba(GOLD, a))
        d.text((x0 + w / 2, by + 20), e["button"], font=font("serif", 19), fill=rgba(CREAM, a), anchor="mm")

    def draw_portrait(self, ov, x0, y0, w, h, faction, a):
        fill, gcol = S.FACTIONS[faction]
        ph_, pw_ = int(round(h * UK)), int(round(w * UK))
        y = np.linspace(0, 1, ph_)[:, None, None]
        base = np.array(mixc(fill, (0, 0, 0), 0.55)) * (1 - y) + np.array([8, 8, 10]) * y
        img = Image.fromarray(np.broadcast_to(base, (ph_, pw_, 3)).astype(np.uint8)).convert("RGBA")
        d = D(img)
        cx = w / 2
        rim = rgba(mixc(gcol, (255, 255, 255), 0.2), 140)
        d.ellipse((cx - 72 - 2, h * 0.6 - 2, cx + 72 + 2, h * 1.25), fill=rim)
        d.ellipse((cx - 72, h * 0.6, cx + 72, h * 1.25), fill=(10, 10, 12, 255))
        d.ellipse((cx - 38 - 2, h * 0.24 - 2, cx + 38 + 2, h * 0.58 + 2), fill=rim)
        d.ellipse((cx - 38, h * 0.24, cx + 38, h * 0.58), fill=(10, 10, 12, 255))
        d.rectangle((0, 0, w - 1, h - 1), outline=(150, 132, 96, 255), width=2)
        img.putalpha(ImageChops.multiply(img.getchannel("A"), Image.new("L", img.size, int(a))))
        paste(ov, img, (x0, y0))

    def draw_monologue(self, d, ov, sh, local):
        m = sh["monologue"]
        start = m["at"] * sh["dur"]
        dur = min(6.5, sh["dur"] - start - 0.1)
        al = window(local, start, dur, 0.3, 0.4)
        if al <= 0:
            return
        a = 255 * al
        name, role, faction = S.CHARACTERS[m["who"]]
        left = m.get("side") == "left"
        px, py, pw, ph = (50 if left else UW - 50 - 220), UH - 480, 220, 270
        self.draw_portrait(ov, px, py, pw, ph, faction, a)
        text(d, (px, py + ph + 12), name, font("serif", 22), rgba(CREAM, a))
        d.text((px, py + ph + 44), role, font=font("sans", 14), fill=rgba(S.FACTIONS[faction][1], a))
        lines = m["text"].split("\n")
        f = font("serif_r", 30)
        n_show = int(max(0, local - start - 0.35) * 14)
        bw = max(f.getlength(ln) for ln in lines)
        qx = px + pw + 40 if left else px - 40 - bw
        qy = py + 70
        bx0, bx1 = (px + pw + 16, qx + bw + 24) if left else (qx - 24, px - 16)
        d.rectangle((bx0, qy - 44, bx1, qy + len(lines) * 46 + 18), fill=rgba((8, 9, 12), a * 0.55))
        d.text((qx, qy - 30), "内心独白  ·  INNER MONOLOGUE", font=font("sans_m", 13), fill=rgba(RED_TAG, a))
        shown = 0
        for k, ln in enumerate(lines):
            part = ln[: max(0, n_show - shown)]
            shown += len(ln)
            if part:
                text(d, (qx, qy + k * 46), part, f, rgba(CREAM, a))
            if 0 < n_show - (shown - len(ln)) <= len(ln) or (k == len(lines) - 1 and n_show >= shown):
                if int(local * 3) % 2 == 0:
                    cx = qx + f.getlength(part) + 4
                    d.line((cx, qy + k * 46 + 4, cx, qy + k * 46 + 36), fill=rgba(CREAM, a), width=2)
                break

    def draw_stamp(self, ov, sh, local):
        st = sh["stamp"]
        dt = local - st["at"] * sh["dur"]
        if dt < 0 or dt > 3.2:
            return
        k = ease(dt / 0.16)
        al = k * (1 - ease((dt - 2.8) / 0.4))
        scale = lerp(1.8, 1.0, k)
        f = font("serif", 66)
        fe = font("sans_m", 16)
        tw = int(max(f.getlength(st["text"]), fe.getlength(spaced(st["en"]))) + 90)
        th = 150
        img = new("RGBA", (tw + 20, th + 20))
        d = D(img)
        d.rectangle((10, 10, tw + 10, th + 10), fill=(20, 16, 14, 225), outline=CREAM + (255,), width=4)
        d.rectangle((18, 18, tw + 2, th + 2), outline=CREAM + (160,), width=1)
        d.text((tw / 2 + 10, 72), st["text"], font=f, fill=CREAM + (255,), anchor="mm")
        d.text((tw / 2 + 10, 128), spaced(st["en"]), font=fe, fill=(200, 192, 176, 255), anchor="mm")
        img = img.rotate(5, resample=Image.BICUBIC, expand=True)
        img = img.resize((int(img.width * scale), int(img.height * scale)), Image.BICUBIC)
        img.putalpha(ImageChops.multiply(img.getchannel("A"), Image.new("L", img.size, int(255 * al))))
        paste(ov, img, (UW / 2 - img.width / UK / 2, UH / 2 - 60 - img.height / UK / 2))

    def draw_glow_title(self, ov, s, f, center, al, glow_color=(255, 235, 210), spread=14):
        tw, th = int(f.getlength(s)) + 120, int(f.size * 1.6)
        mask = new("L", (tw, th))
        D(mask).text((tw / 2, th / 2), s, font=f, anchor="mm", fill=255)
        glow = mask.filter(ImageFilter.GaussianBlur(spread * UK))
        layer = new("RGBA", (tw, th), glow_color + (0,))
        layer.putalpha(glow.point(lambda v: int(v * 0.55 * al)))
        x, y = center[0] - tw / 2, center[1] - th / 2
        paste(ov, layer, (x, y))
        solid = new("RGBA", (tw, th), CREAM + (0,))
        solid.putalpha(mask.point(lambda v: int(v * al)))
        paste(ov, solid, (x, y))

    def draw_title(self, d, ov, local, dur):
        out = 1 - ease((local - (dur - 0.9)) / 0.8)

        def at(t, d_=0.6):
            return ease((local - t) / d_) * out

        cy = UH / 2 - 40
        d.text((UW / 2, cy - 150), spaced("HEARTS OF IRON IV") + "  ·  国策路线推演", font=font("sans_m", 17),
               fill=rgba((190, 190, 190), 255 * at(0.5)), anchor="mm")
        text(d, (UW / 2, cy - 82), S.TITLE_SMALL, font("serif", 46), rgba(CREAM, 255 * at(1.0)), "mm")
        k = at(1.4, 0.8)
        if k > 0:
            self.draw_glow_title(ov, S.TITLE_BIG, font("serif", int(150 * lerp(1.06, 1.0, k))), (UW / 2, cy + 30), k)
        lk = ease((local - 2.0) / 0.9) * out
        if lk > 0:
            half = 440 * lk
            d.line((UW / 2 - half, cy + 130, UW / 2 - 120 * lk, cy + 130), fill=rgba((170, 40, 44), 255 * out), width=3)
            d.line((UW / 2 - 120 * lk, cy + 130, UW / 2 + 120 * lk, cy + 130), fill=rgba((60, 110, 220), 255 * out),
                   width=3)
            d.line((UW / 2 + 120 * lk, cy + 130, UW / 2 + half, cy + 130), fill=rgba((170, 40, 44), 255 * out), width=3)
        d.text((UW / 2, cy + 178), S.TITLE_SUB, font=font("sans_m", 26), fill=rgba((225, 225, 225), 255 * at(2.6)),
               anchor="mm")
        d.text((UW / 2, cy + 236), S.TITLE_FOOT, font=font("sans", 16), fill=rgba(GRAY, 255 * at(3.2)), anchor="mm")

    def draw_center(self, d, ov, sh, local):
        c = sh["center"]
        start = c["at"] * sh["dur"]
        k = ease((local - start) / 1.0) * (1 - ease((local - sh["dur"] + 0.8) / 0.7))
        if k <= 0:
            return
        size = int(120 * (1 + 0.04 * clamp((local - start) / sh["dur"])))
        self.draw_glow_title(ov, c["text"], font("serif", size), (UW / 2, UH / 2 - 30), k)
        d.text((UW / 2, UH / 2 + 60), spaced(c["en"]), font=font("sans_m", 18), fill=rgba((210, 205, 195), 255 * k),
               anchor="mm")

    def draw_flag(self, d, x, y, faction, a):
        w, h = 48, 30
        style = S.FLAGS.get(faction, "su")
        if style.startswith("badge:"):
            label = style.split(":", 1)[1]
            f = font("sans_m", 15)
            bw = f.getlength(label) + 20
            d.rectangle((x, y, x + bw, y + h), fill=rgba(S.FACTIONS[faction][0], a), outline=rgba((220, 220, 220), a * 0.6))
            d.text((x + bw / 2, y + h / 2), label, font=f, fill=rgba((245, 240, 230), a), anchor="mm")
            return
        if style == "jp":
            d.rectangle((x, y, x + w, y + h), fill=rgba((240, 238, 232), a))
            d.ellipse((x + w / 2 - 9, y + h / 2 - 9, x + w / 2 + 9, y + h / 2 + 9), fill=rgba((188, 30, 40), a))
            d.rectangle((x, y, x + w, y + h), outline=rgba((200, 200, 200), a * 0.6))
            return
        if style == "us":
            for k in range(7):
                d.rectangle((x, y + k * h / 7, x + w, y + (k + 0.5) * h / 7), fill=rgba((178, 34, 52), a))
                d.rectangle((x, y + (k + 0.5) * h / 7, x + w, y + (k + 1) * h / 7), fill=rgba((240, 240, 240), a))
            d.rectangle((x, y, x + w * 0.42, y + h * 0.54), fill=rgba((40, 58, 120), a))
        elif style == "ua":
            d.rectangle((x, y, x + w, y + h * 0.7), fill=rgba((190, 30, 36), a))
            d.rectangle((x, y + h * 0.7, x + w, y + h), fill=rgba((40, 110, 200), a))
        else:
            d.rectangle((x, y, x + w, y + h), fill=rgba((190, 30, 36), a))
        if style in ("su", "ua"):
            d.text((x + 11, y + 9), "☭", font=sym_font(14), fill=rgba((240, 200, 70), a), anchor="mm")
        d.rectangle((x, y, x + w, y + h), outline=rgba((200, 200, 200), a * 0.6))

    def draw_fates(self, d, sh, local):
        out = 1 - ease((local - (sh["dur"] - 0.9)) / 0.8)
        a0 = 255 * ease(local / 0.8) * out
        d.text((122 if Z == 1 else 62, 190), "尾声  ·  EPILOGUE", font=font("sans_m", 15), fill=rgba(RED_TAG, a0))
        text(d, (120 if Z == 1 else 60, 214), sh["question"], font("serif", 36), rgba(CREAM, a0))
        f_body = font("sans", 18)
        for k, (who, body) in enumerate(sh["fates"]):
            name, role, faction = S.CHARACTERS[who]
            ka = ease((local - 1.2 - k * 1.1) / 0.6) * out
            if ka <= 0:
                continue
            a = 255 * ka
            colw = 430 if Z == 1 else (UW - 120) / 4
            x0 = 120 if Z == 1 else 60
            x, y = x0 + k * colw + 20 * (1 - ka), 330 if Z == 1 else 300
            gcol = S.FACTIONS[faction][1]
            d.rectangle((x, y, x + 3, y + 330), fill=rgba(gcol, a))
            self.draw_flag(d, x + 22, y + 4, faction, a)
            text(d, (x + 22, y + 50), name, font("serif", 30), rgba(CREAM, a))
            d.text((x + 22, y + 98), role, font=font("sans_m", 15), fill=rgba(gcol, a))
            yy = y + 136
            for ln in wrap(body, f_body, colw - 80 if Z == 1 else colw - 50):
                d.text((x + 22, yy), ln, font=f_body, fill=rgba((200, 200, 200), a))
                yy += 31

    def draw_end(self, d, sh, local):
        l1, l2 = sh["lines"]
        text(d, (UW / 2, UH / 2 - 70), l1, font("serif", 40), rgba(CREAM, 255 * ease((local - 0.8) / 1.0)), "mm")
        d.text((UW / 2, UH / 2), l2, font=font("serif_r", 26), fill=rgba((200, 196, 188), 255 * ease((local - 3.0) / 1.0)),
               anchor="mm")
        d.text((UW / 2, UH / 2 + 110), sh["foot"], font=font("sans", 15),
               fill=rgba(GRAY, 255 * ease((local - 5.0) / 1.0)), anchor="mm")

    # ------------------------------------------------------------ frame
    def frame(self, n):
        tl = self.tl
        T = n / FPS
        i, sh = tl.shot_at(T)
        local = T - sh["start"]
        v = View(tl.camera(T), tl.shake(T))
        img = self.draw_map(T, v, sh, local)
        if hasattr(S, "PLAN"):
            img = self.draw_plan(img, v, T)
        for psh in tl.shots:
            for xy, frac in psh.get("nukes", []):
                img = self.apply_nuke(img, v, xy, T - (psh["start"] + frac * psh["dur"]))

        kind = sh["kind"]
        dim = {"title": 0.42, "fates": 0.3, "end": 0.14}.get(kind)
        prev_kind = tl.shots[i - 1]["kind"] if i else None
        if kind == "map" and prev_kind == "title":
            dim = lerp(0.42, 1.0, ease(local / 1.2))
        if kind == "fates" and prev_kind == "map":
            dim = lerp(1.0, 0.3, ease(local / 1.0))
        if kind == "end":
            dim = lerp(0.3, 0.14, ease(local / 1.0))
        if dim is not None and dim < 1.0:
            img = Image.blend(new("RGB", (W, H), (6, 7, 10), k=K), img, dim)

        img = ImageChops.multiply(img, self.shade)
        img = ImageChops.add(img, self.grain[n % 6], 1.0, -6)

        ov = new("RGBA", (W, H), k=K)
        d = D(ov)
        dm = D(ov, K)
        if kind in ("map", "fates", "title"):
            self.draw_cities(d, v, sh, local, 1.0 if kind == "map" else 0.35)
        if kind == "map":
            self.fleet_labels = []
            if hasattr(S, "PLAN"):
                self.draw_lights(dm, v, T)
            for b in sh.get("bombard", []):
                self.draw_bombard(dm, v, b, T)
            for fl in sh.get("fleets", []):
                self.draw_fleet(dm, v, fl, T)
            for L in sh.get("landings", []):
                self.draw_landing(dm, v, L, T)
            for (x, y), name, f, al, flag in self.fleet_labels:
                fnt = font("sans_m", 15)
                tw = fnt.getlength(name)
                if y > UH - 190:
                    x, y = x + tw / 2 + 110, y - 72
                if flag == "US":
                    self.draw_us_flag(d, x - tw / 2 - 46, y + 33, 34, 18, al)
                d.rectangle((x - tw / 2 - 8, y + 30, x + tw / 2 + 8, y + 54), fill=rgba((8, 10, 14), 200 * al))
                d.rectangle((x - tw / 2 - 8, y + 30, x - tw / 2 - 5, y + 54), fill=rgba(S.FACTIONS[f][1], 255 * al))
                d.text((x, y + 42), name, font=fnt, fill=rgba((240, 240, 240), 255 * al), anchor="mm")
            for a, b, faction, frac in sh.get("arrows", []):
                dt = local - frac * sh["dur"]
                if dt > 0:
                    self.draw_arrow(dm, v, a, b, faction, ease(dt / 1.3))
            for a, b, akind, frac in sh.get("arcs", []):
                dt = local - frac * sh["dur"]
                if dt > 0:
                    self.draw_arc(dm, v, a, b, akind, dt)
            for xy, frac in sh.get("pulses", []):
                self.draw_pulse(dm, v.ll(*xy), local - frac * sh["dur"])
            for xy, frac in sh.get("nukes", []):
                self.draw_nuke_ui(d, v, xy, local - frac * sh["dur"])
            for k, label in enumerate(sh.get("labels", [])):
                al = ease((local - 0.9 - 0.25 * k) / 0.4) * (1 - ease((local - sh["dur"] + 0.4) / 0.35))
                if len(label) > 5:
                    al *= 1 - ease((T - label[5]) / 0.5)
                if al > 0:
                    self.draw_label(d, v, label, al)
            for xy, t0 in sh.get("marks", []):
                al = ease((T - t0) / 0.8)
                if al > 0:
                    x, y = ui(v.ll(*xy))
                    fl = 0.85 + 0.15 * math.sin(T * 2.2 + xy[0])
                    for r, aa in ((16, 30), (9, 70), (4, 235)):
                        d.ellipse((x - r * fl, y - r * fl, x + r * fl, y + r * fl), fill=rgba((255, 236, 200), aa * al))
            for b in sh.get("battles", []):
                self.draw_battle(d, dm, v, b, T)
            self.draw_units(d, v, sh, local, T)

        if kind in ("map", "fates"):
            hud_a = ease(local / 0.8) if prev_kind == "title" else 1.0
            self.draw_hud(d, v, i, sh, local, hud_a)
        if kind == "map":
            terr_a = ease(local / 0.8) if prev_kind == "title" else 1.0
            if sh.get("no_territory"):
                terr_a *= 1 - ease(local / 0.6) if not tl.shots[i - 1].get("no_territory") else 0.0
            if terr_a > 0 and S.TERRITORY:
                self.draw_territory(d, T, terr_a)
            if "panel" in sh:
                self.draw_panel(d, sh, local)
            if "event" in sh:
                self.draw_event(d, ov, sh, local)
            if "monologue" in sh:
                self.draw_monologue(d, ov, sh, local)
            if "center" in sh:
                self.draw_center(d, ov, sh, local)
            self.draw_subtitle(d, sh, local)
            if "stamp" in sh:
                self.draw_stamp(ov, sh, local)
        elif kind == "title":
            self.draw_title(d, ov, local, sh["dur"])
        elif kind == "fates":
            self.draw_fates(d, sh, local)
        elif kind == "end":
            self.draw_end(d, sh, local)

        img = img.convert("RGBA")
        img.alpha_composite(ov)
        img = img.convert("RGB")
        fade = min(1.0, T / 1.0, (tl.total - T) / 2.0)
        if fade < 1.0:
            img = Image.blend(new("RGB", (W, H), k=K), img, max(0.0, fade))
        return img


def export_chapters(tl, path):
    chapters = []
    for sh in tl.shots:
        if sh["kind"] == "title":
            chapters.append(dict(title="片头", en="TITLE", start=sh["start"]))
        elif sh["kind"] == "end":
            chapters.append(dict(title="片尾", en="END CARD", start=sh["start"]))
        elif not chapters or chapters[-1]["title"] != sh["chapter"][0]:
            chapters.append(dict(title=sh["chapter"][0], en=sh["chapter"][1], start=sh["start"],
                                 date=sh.get("date", [(0, "")])[0][1]))
    characters = [dict(name=n, role=r, faction=f, fate=b)
                  for who, b in next(s for s in tl.shots if s["kind"] == "fates")["fates"]
                  for n, r, f in [S.CHARACTERS[who]]]
    path.write_text(json.dumps(dict(duration=tl.total, chapters=chapters, characters=characters),
                               ensure_ascii=False, indent=2))


_R = None


def _work(n):
    return _R.frame(n).tobytes()


def main():
    global _R, S, FILM, K, Z, UK, UW, UH
    ap = argparse.ArgumentParser(description="Render an alternate-history map video")
    ap.add_argument("--film", choices=sorted(FILMS), default="ussr")
    ap.add_argument("--out")
    ap.add_argument("--bgm", help="optional music file to use instead of the synthesized score")
    ap.add_argument("--preview", type=float, nargs="*", help="render still PNGs at these seconds and exit")
    ap.add_argument("--no-sfx", action="store_true", help="don't add synthesized sound effects (e.g. when --bgm already has them)")
    ap.add_argument("--jobs", type=int, default=mp.cpu_count())
    ap.add_argument("--crf", type=int, default=21)
    ap.add_argument("--scale", type=int, default=1, help="2 renders 3840x2160 (4K)")
    ap.add_argument("--range", type=float, nargs=2, metavar=("START", "END"), help="render only this span (test clips)")
    args = ap.parse_args()
    FILM = args.film
    S = importlib.import_module(FILMS[FILM])
    K = args.scale
    Z = getattr(S, "UI_ZOOM", 1.0)
    UK = K * Z
    UW, UH = W / Z, H / Z
    args.out = args.out or str(BUILD / (OUTPUTS[FILM] + ("_4k" if K == 2 else "") + ".mp4"))
    BUILD.mkdir(exist_ok=True)
    if not (FONTS / "NotoSerifSC-Bold.otf").exists():
        sys.exit("fonts missing: run scripts/fetch_fonts.sh first")

    tl = Timeline()
    if FILM == "ussr":
        export_chapters(tl, ROOT / "web" / "src" / "chapters.json")
    _R = Renderer(tl)
    print(f"total {tl.total:.1f}s, {len(tl.shots)} shots", file=sys.stderr)

    if args.preview is not None:
        times = args.preview or [s["start"] + s["dur"] * 0.55 for s in tl.shots]
        for t in times:
            p = BUILD / f"preview_{FILM}_{t:06.2f}.png"
            _R.frame(int(t * FPS)).save(p)
            print(p)
        return

    wav = BUILD / "audio.wav"
    ext = audio.load_any(Path(args.bgm), BUILD) if args.bgm else None
    cues = [] if args.no_sfx else tl.cues
    audio.save_wav(wav, audio.mix(tl.total, cues, tl.march_at, tl.adagio_at, ext))

    f0, f1 = (int(args.range[0] * FPS), int(args.range[1] * FPS)) if args.range else (0, int(tl.total * FPS))
    frames = f1 - f0
    dur = frames / FPS
    afilter = ["-af", f"afade=t=in:d=0.4,afade=t=out:st={dur - 0.8:.2f}:d=0.8",
               "-vf", f"fade=t=in:d=0.4,fade=t=out:st={dur - 0.6:.2f}:d=0.6"] if args.range else []
    ff = subprocess.Popen([
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W * K}x{H * K}", "-r", str(FPS), "-i", "-", "-ss", f"{f0 / FPS:.3f}", "-i", str(wav),
        "-c:v", "libx264", "-preset", "medium", "-crf", str(args.crf), "-pix_fmt", "yuv420p", *afilter,
        "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", args.out,
    ], stdin=subprocess.PIPE)
    with mp.get_context("fork").Pool(args.jobs) as pool:
        for k, buf in enumerate(pool.imap(_work, range(f0, f1), chunksize=4)):
            ff.stdin.write(buf)
            if k % (FPS * 10) == 0:
                print(f"frame {k}/{frames}", file=sys.stderr)
    ff.stdin.close()
    ff.wait()
    print(args.out)


if __name__ == "__main__":
    main()
