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
CACHE = ROOT / "build" / "geo_v7.pkl"

# Natural Earth's China point-of-view edition: Taiwan, South Tibet (藏南), Aksai Chin and the
# South China Sea islands are drawn as part of China. It only exists at 1:10m, so the wide
# level of detail simplifies the same file harder.
COUNTRIES = "ne_10m_admin_0_countries_chn"
LODS = {"wide": 0.06, "near": 0.008}
ALIASES = {"KAB": "KAZ", "SAH": "MAR", "SDS": "SSD", "KOS": "SRB",
           "HKG": "CHN", "MAC": "CHN", "SCR": "CHN", "TWN": "CHN"}
# Dongsha (Pratas) and the Diaoyu Islands (钓鱼岛及其附属岛屿) are missing from the source data.
EXTRA = {"CHN": [[(116.68, 20.73), (116.73, 20.73), (116.74, 20.70), (116.70, 20.68), (116.67, 20.70), (116.68, 20.73)],
                 [(123.45, 25.755), (123.495, 25.76), (123.53, 25.75), (123.52, 25.735), (123.47, 25.737), (123.45, 25.755)],
                 [(123.67, 25.93), (123.69, 25.935), (123.70, 25.92), (123.68, 25.915), (123.67, 25.93)],
                 [(124.55, 25.925), (124.565, 25.93), (124.57, 25.92), (124.555, 25.915), (124.55, 25.925)]]}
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


def _rings(shape, tol):
    simp = shape.simplify(tol, preserve_topology=True)
    geoms = simp.geoms if hasattr(simp, "geoms") else [simp]
    rings, bbox = [], []
    for g in geoms:
        if g.is_empty or not isinstance(g, Polygon) or g.area < tol * tol * 2:
            continue
        r = np.array(g.exterior.coords)
        rings.append(r)
        bbox.append([r[:, 0].min(), r[:, 1].min(), r[:, 0].max(), r[:, 1].max()])
    return rings, np.array(bbox).reshape(-1, 4)


def _merc_poly(lonlat):
    return Polygon([(lon, merc(lat)) for lon, lat in lonlat])


def build_film(name, base, spec):
    """Film-specific map pieces.

    regions  -- extra filled areas (e.g. prefectures, a carved-out Karafuto) that take part in
                faction colouring like countries; `drop` removes whole countries they replace.
    overlays -- hatched areas showing military control without changing the sovereign colour.
    """
    cache = ROOT / "build" / f"film_{name}_v1.pkl"
    if cache.exists():
        return pickle.loads(cache.read_bytes())
    admin1, adm0_of = {}, {}
    wanted = {c for r in spec.get("regions", []) for c in r.get("admin1", [])}
    wanted |= {c for o in spec.get("overlays", {}).values() for c in o.get("src", []) if "-" in c}
    wanted_countries = {r["admin1_country"] for r in spec.get("regions", []) if "admin1_country" in r}
    for feat in _load("ne_10m_admin_1_states_provinces"):
        p = feat["properties"]
        code = p.get("iso_3166_2")
        if code in wanted or p.get("adm0_a3") in wanted_countries:
            parts = []
            for poly in _polys(feat["geometry"] or {"type": None}):
                ring, _ = _merc_coords(poly[0])
                parts.append(Polygon(ring).buffer(0))
            admin1[code] = unary_union(parts)
            adm0_of[code] = p.get("adm0_a3")
    near = {c["iso"]: c for c in base["countries"]["near"]}

    def source(key):
        if key in admin1:
            return admin1[key]
        if key in near:
            return near[key]["shape"]
        return regions_shape[key]

    regions_shape, carve = {}, {}
    for r in spec.get("regions", []):
        if "admin1_country" in r:
            for code, g in admin1.items():
                if adm0_of[code] == r["admin1_country"] and code not in regions_shape:
                    regions_shape[code] = g
            continue
        g = unary_union([source(k) for k in r.get("admin1", [])] or [near[r["parent"]]["shape"]])
        if "clip" in r:
            g = g.intersection(_merc_poly(r["clip"]))
        if "minus" in r:
            g = g.difference(_merc_poly(r["minus"]))
        regions_shape[r["id"]] = g
        if "parent" in r:
            carve.setdefault(r["parent"], []).append(g)
    for code in spec.get("skip_regions", []):
        regions_shape.pop(code, None)

    overlays = {}
    for oid, o in spec.get("overlays", {}).items():
        g = unary_union([source(k) for k in o["src"]])
        if "clip" in o:
            g = g.intersection(_merc_poly(o["clip"]))
        for m in o.get("minus", []):
            g = g.difference(source(m) if isinstance(m, str) else _merc_poly(m))
        overlays[oid] = g.buffer(0)

    out = dict(lods={}, overlays={})
    for lod, tol in LODS.items():
        items = []
        for c in base["countries"][lod]:
            if c["iso"] in spec.get("drop", []):
                continue
            if c["iso"] in carve:
                c = dict(c, shape=c["shape"].difference(unary_union(carve[c["iso"]])))
            items.append(c)
        for rid, g in regions_shape.items():
            rings, bbox = _rings(g, tol)
            if rings:
                items.append(dict(iso=rid, rings=rings, bbox=bbox, shape=g.simplify(tol * 2), area=0.0))
        out["lods"][lod] = items
        out["overlays"][lod] = {oid: _rings(g, tol) for oid, g in overlays.items()}
    cache.write_bytes(pickle.dumps(out))
    return out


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
