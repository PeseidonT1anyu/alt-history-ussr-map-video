"""Natural Earth layers, projected to Web-Mercator degrees and simplified per level of detail."""
import json
import math
import pickle
from pathlib import Path

import numpy as np
from shapely.geometry import LineString, MultiPolygon, Polygon
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
CACHE = ROOT / "build" / "geo_v6.pkl"

# Natural Earth's China point-of-view edition: Taiwan, South Tibet (藏南), Aksai Chin and the
# South China Sea islands are drawn as part of China. It only exists at 1:10m, so the wide
# level of detail simplifies the same file harder.
COUNTRIES = "ne_10m_admin_0_countries_chn"
LODS = {"wide": 0.06, "near": 0.008}
ALIASES = {"KAB": "KAZ", "SAH": "MAR", "SDS": "SSD", "KOS": "SRB",
           "HKG": "CHN", "MAC": "CHN", "SCR": "CHN", "TWN": "CHN"}
# Dongsha (Pratas) is missing from the source data.
EXTRA = {"CHN": [[(116.68, 20.73), (116.73, 20.73), (116.74, 20.70), (116.70, 20.68), (116.67, 20.70), (116.68, 20.73)]]}
# South China Sea dashed line (十段线), each dash as (lon, lat) endpoints.
DASH_LINE = [((109.95, 16.9), (110.2, 15.6)), ((110.0, 13.2), (109.85, 11.9)), ((109.5, 9.2), (109.3, 7.9)),
             ((110.0, 5.6), (111.1, 4.6)), ((112.1, 3.95), (113.3, 4.0)), ((114.8, 5.8), (115.7, 6.9)),
             ((117.0, 8.7), (117.8, 9.8)), ((118.6, 12.0), (118.95, 13.4)), ((119.3, 16.3), (119.45, 17.7)),
             ((122.55, 23.0), (122.75, 24.3))]
SKIP = {"ATA", "ATF"}


def merc(lat):
    lat = max(-82.0, min(84.0, lat))
    return math.degrees(math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))


def _merc_coords(coords, shift=False):
    a = np.array(coords, dtype=np.float64)[:, :2]
    if shift and a[:, 0].max() < -168:
        a[:, 0] += 360
    true = a.copy()
    a[:, 1] = np.degrees(np.log(np.tan(np.pi / 4 + np.radians(np.clip(a[:, 1], -82, 84)) / 2)))
    return a, true


def _polys(geom):
    if geom["type"] == "Polygon":
        return [geom["coordinates"]]
    if geom["type"] == "MultiPolygon":
        return geom["coordinates"]
    return []


def _load(name):
    return json.loads((RAW / f"{name}.geojson").read_text())["features"]


def load_countries(lod):
    tol = LODS[lod]
    out = {}
    feats = _load(COUNTRIES) + [
        dict(properties=dict(ADM0_A3=iso), geometry=dict(type="Polygon", coordinates=[ring]))
        for iso, rings in EXTRA.items() for ring in rings]
    for feat in feats:
        p = feat["properties"]
        iso = ALIASES.get(p["ADM0_A3"], p["ADM0_A3"])
        if iso in SKIP:
            continue
        for poly in _polys(feat["geometry"]):
            ring, true = _merc_coords(poly[0], shift=True)
            if len(ring) < 4:
                continue
            g = Polygon(ring).buffer(0)
            if g.is_empty:
                continue
            area = Polygon(true).buffer(0).area * math.cos(math.radians(true[:, 1].mean()))
            simp = g.simplify(tol, preserve_topology=True)
            if iso == "CHN" and (simp.is_empty or simp.area < tol * tol * 4):
                simp = g
            geoms = simp.geoms if isinstance(simp, MultiPolygon) else [simp]
            c = out.setdefault(iso, dict(iso=iso, rings=[], bbox=[], shapes=[], area=0.0))
            c["area"] += area
            c["shapes"].append(g)
            for sg in geoms:
                if sg.is_empty or (sg.area < tol * tol * 4 and iso != "CHN"):
                    continue
                r = np.array(sg.exterior.coords)
                c["rings"].append(r)
                c["bbox"].append([r[:, 0].min(), r[:, 1].min(), r[:, 0].max(), r[:, 1].max()])
    countries = []
    for c in out.values():
        if not c["rings"]:
            continue
        c["bbox"] = np.array(c["bbox"])
        c["shape"] = unary_union(c.pop("shapes")).simplify(tol * 2)
        countries.append(c)
    countries.sort(key=lambda c: -c["area"])
    return countries


def load_lines(name, tol, min_rank=None, rank_key="scalerank"):
    lines = []
    for feat in _load(name):
        p = feat["properties"]
        rank = p.get(rank_key, p.get(rank_key.upper(), 0)) or 0
        if min_rank is not None and rank > min_rank:
            continue
        g = feat["geometry"]
        if not g:
            continue
        parts = [g["coordinates"]] if g["type"] == "LineString" else g["coordinates"] if g["type"] == "MultiLineString" else []
        for part in parts:
            a, _ = _merc_coords(part)
            if len(a) < 2:
                continue
            s = LineString(a).simplify(tol)
            a = np.array(s.coords)
            lines.append((a, [a[:, 0].min(), a[:, 1].min(), a[:, 0].max(), a[:, 1].max()], rank))
    return lines


def load_lakes(name, tol):
    out = []
    for feat in _load(name):
        for poly in _polys(feat["geometry"] or {"type": None}):
            ring, _ = _merc_coords(poly[0])
            g = Polygon(ring).buffer(0).simplify(tol)
            if g.is_empty or not isinstance(g, Polygon):
                continue
            r = np.array(g.exterior.coords)
            out.append((r, [r[:, 0].min(), r[:, 1].min(), r[:, 0].max(), r[:, 1].max()]))
    return out


def load_cities():
    cities = []
    for feat in _load("ne_10m_populated_places"):
        p = feat["properties"]
        name = p.get("NAME_ZH")
        if not name:
            continue
        lon, lat = feat["geometry"]["coordinates"][:2]
        cities.append(dict(name=name.replace("圣彼得堡", "列宁格勒"), lon=lon, my=merc(lat),
                           rank=p["SCALERANK"], pop=p.get("POP_MAX") or 0, iso=p.get("ADM0_A3")))
    cities.sort(key=lambda c: (c["rank"], -c["pop"]))
    return cities


def build():
    if CACHE.exists():
        return pickle.loads(CACHE.read_bytes())
    data = dict(
        countries={lod: load_countries(lod) for lod in LODS},
        admin1={"wide": load_lines("ne_10m_admin_1_states_provinces_lines", 0.05),
                "near": load_lines("ne_10m_admin_1_states_provinces_lines", 0.006)},
        rivers={"wide": load_lines("ne_50m_rivers_lake_centerlines", 0.05),
                "near": load_lines("ne_10m_rivers_lake_centerlines", 0.005)},
        lakes={"wide": load_lakes("ne_50m_lakes", 0.04), "near": load_lakes("ne_10m_lakes", 0.005)},
        cities=load_cities(),
        dash_line=[np.array([(lon, merc(lat)) for lon, lat in dash]) for dash in DASH_LINE],
        roads=load_lines("ne_10m_roads", 0.002),
        rail=load_lines("ne_10m_railroads", 0.002),
        urban=load_lakes("ne_10m_urban_areas", 0.002),
    )
    CACHE.parent.mkdir(exist_ok=True)
    CACHE.write_bytes(pickle.dumps(data))
    return data


def outline_rings(countries, isos, tol):
    shapes = [c["shape"].buffer(tol * 3) for c in countries if c["iso"] in isos]
    if not shapes:
        return []
    u = unary_union(shapes).buffer(-tol * 3).simplify(tol)
    geoms = u.geoms if isinstance(u, MultiPolygon) else [u]
    return [np.array(g.exterior.coords) for g in geoms if not g.is_empty and g.area > tol * 40]


if __name__ == "__main__":
    import time
    t = time.time()
    d = build()
    print({k: len(v) for k, v in d["countries"].items()}, len(d["cities"]), f"{time.time() - t:.1f}s")
