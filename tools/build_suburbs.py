#!/usr/bin/env python3
"""Build the Melbourne suburbs decks: one deck per metropolitan region, one locator map per suburb.

  * tools/data/mel-suburbs.csv - the 534 suburbs and localities in Melbourne's 31 metropolitan
                councils, with council, region (Plan Melbourne 2017-2050), area and postcodes.
                Areas are from the ABS Suburbs and Localities 2021 (ASGS Edition 3). Postcodes are
                the Australia Post delivery postcodes for each locality. Councils were matched to
                the ABS 2023 council boundaries and checked by hand where a suburb is split.
  * Suburb shapes - Vicmap locality boundaries as published in PSMA Administrative Boundaries
                (CC BY 4.0), from a public GitHub mirror. Downloaded once into tools/.cache.

Each card's picture is an SVG map: the whole metro area with the suburb in red, plus an
"Up close" inset with the neighbouring suburbs named. The suburb itself is never labelled on the
map, so the map works as a quiz question.

Unlike the other builders this one needs shapely (pip install shapely) for the geometry.

Usage:  python3 tools/build_suburbs.py [--out data/packs]
"""
import argparse
import csv
import json
import math
import os
import re
import urllib.request
from collections import defaultdict

from shapely.geometry import box, shape
from shapely.ops import unary_union
from shapely.validation import make_valid

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.environ.get("FG_CACHE", os.path.join(HERE, ".cache"))
PSMA_URL = "https://raw.githubusercontent.com/tonywr71/GeoJson-Data/master/suburb-10-vic.geojson"
MAP_DIR = "maps/mel-suburbs"  # under data/packs

GPO = (144.9631, -37.8136)  # Melbourne GPO, Bourke Street: "the CBD" for distances
LAT0 = -37.85
KX = math.cos(math.radians(LAT0))
W, H = 1200, 900  # SVG size in px (4:3)

REGIONS = [
    # id, title, icon, colour (deck), tint (map)
    ("inner-metro", "Inner Metro", "🏙️", "#e11d48", "#f3d9a4"),
    ("inner-south-east", "Inner South East", "🌳", "#ea580c", "#f5c9a9"),
    ("northern", "Northern", "🧭", "#2563eb", "#c8d8f1"),
    ("western", "Western", "🌉", "#059669", "#c3e5d5"),
    ("eastern", "Eastern", "⛰️", "#7c3aed", "#dccbef"),
    ("southern", "Southern", "🏖️", "#ca8a04", "#efe0a0"),
]
SHIRES = {"Cardinia", "Mornington Peninsula", "Nillumbik", "Yarra Ranges"}
DIR8 = ["north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west"]

WATER, LAND, EDGE = "#cfe4f3", "#ebe8e0", "#8f897b"
TARGET, TARGET_EDGE = "#e0262f", "#7a0d12"
WATER_LABEL = "#3f6f95"
FONT = "system-ui, -apple-system, Segoe UI, Roboto, sans-serif"


# ---------- data ----------
def fix(g):
    if not g.is_valid:
        g = make_valid(g)
    if g.geom_type == "GeometryCollection":
        g = unary_union([p for p in g.geoms if p.geom_type in ("Polygon", "MultiPolygon")])
    return g


def load_psma():
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, "psma-vic-localities.geojson")
    if not os.path.exists(path):
        print("Downloading PSMA Victorian localities (about 8 MB)...")
        req = urllib.request.Request(PSMA_URL, headers={"User-Agent": "FieldGuideDeckBuilder/1.0"})
        with urllib.request.urlopen(req, timeout=300) as r, open(path, "wb") as f:
            f.write(r.read())
    with open(path, encoding="utf-8") as f:
        feats = json.load(f)["features"]
    parts = defaultdict(list)
    for ft in feats:
        parts[ft["properties"]["loc_pid"]].append(fix(shape(ft["geometry"])))
    return {pid: fix(unary_union(gs)) for pid, gs in parts.items()}


def load_suburbs(psma):
    subs = []
    with open(os.path.join(HERE, "data", "mel-suburbs.csv"), encoding="utf-8") as f:
        for row in csv.DictReader(f):
            g = psma[row["psma_loc_pid"]]
            subs.append({
                "name": row["name"],
                "council": row["council"],
                "also": [a for a in row["also_council"].split(";") if a],
                "region": row["region"],
                "area": float(row["area_km2"]),
                "postcodes": [p for p in row["postcodes"].split(";") if p],
                "geom": g,
            })
    return subs


# ---------- helpers ----------
def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def council_name(c):
    return f"{'Shire' if c in SHIRES else 'City'} of {c}"


def join_list(items):
    items = list(items)
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def km_between(a, b):
    return math.hypot((a[0] - b[0]) * 111.32 * KX, (a[1] - b[1]) * 110.57)


class View:
    """Maps lon/lat into a pixel rectangle, keeping the aspect ratio."""

    def __init__(self, bounds, rect, pad=0):
        x0, y0, x1, y1 = bounds
        rx, ry, rw, rh = rect
        bw, bh = (x1 - x0) * KX, (y1 - y0)
        self.s = min((rw - 2 * pad) / bw, (rh - 2 * pad) / bh)
        self.ox = rx + (rw - bw * self.s) / 2 - x0 * KX * self.s
        self.oy = ry + (rh - bh * self.s) / 2 + y1 * self.s

    def xy(self, lon, lat):
        return self.ox + lon * KX * self.s, self.oy - lat * self.s

    def lonlat_box(self, rect):
        rx, ry, rw, rh = rect
        lon0 = (rx - self.ox) / (KX * self.s)
        lon1 = (rx + rw - self.ox) / (KX * self.s)
        lat1 = (self.oy - ry) / self.s
        lat0 = (self.oy - ry - rh) / self.s
        return lon0, lat0, lon1, lat1

    def km_px(self):
        return self.s / 110.57


def polys(g):
    if g.is_empty:
        return []
    if g.geom_type == "Polygon":
        return [g]
    if g.geom_type == "MultiPolygon":
        return list(g.geoms)
    return [p for p in getattr(g, "geoms", []) if p.geom_type == "Polygon"]


def path_d(g, view, min_px=1.5):
    """Compact SVG path: integer pixels, relative moves, tiny islands dropped."""
    out = []
    for p in polys(g):
        b = p.bounds
        if max((b[2] - b[0]) * KX, b[3] - b[1]) * view.s < min_px:
            continue
        for ring in [p.exterior, *p.interiors]:
            pts = []
            for lon, lat in ring.coords:
                x, y = view.xy(lon, lat)
                pt = (round(x), round(y))
                if not pts or pt != pts[-1]:
                    pts.append(pt)
            if len(pts) < 4:
                continue
            seg = [f"M{pts[0][0]} {pts[0][1]}"]
            rel = []
            for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                rel.append(f"{bx - ax} {by - ay}")
            seg.append("l" + " ".join(rel) + "z")
            out.append("".join(seg))
    return "".join(out).replace(" -", "-")


# ---------- map layers ----------
def build_base(subs, psma):
    metro = fix(unary_union([s["geom"] for s in subs]))
    x0, y0, x1, y1 = metro.bounds
    mx, my = (x1 - x0) * 0.04, (y1 - y0) * 0.04
    bounds = (x0 - mx, y0 - my, x1 + mx, y1 + my)
    view = View(bounds, (0, 0, W, H))
    vis = box(*view.lonlat_box((0, 0, W, H)))
    land = fix(unary_union([g for g in psma.values() if g.intersects(vis.buffer(0.3))]))
    land = fix(land.buffer(0.0005).buffer(-0.0005))
    coarse_land = land.intersection(vis.buffer(0.01)).simplify(0.003, preserve_topology=True)

    tint = {r[1]: r[4] for r in REGIONS}
    by_council = defaultdict(list)
    for s in subs:
        by_council[(s["region"], s["council"])].append(s["geom"])
    council_layers = []
    for (region, council), gs in sorted(by_council.items()):
        g = fix(unary_union(gs)).simplify(0.0025, preserve_topology=True)
        council_layers.append(f'<path fill="{tint[region]}" d="{path_d(g, view)}"/>')
    outline = metro.simplify(0.0025, preserve_topology=True)

    gx, gy = view.xy(*GPO)
    labels = []
    for text, lon, lat in (("Port Phillip", 144.86, -38.11), ("Western Port", 145.29, -38.36)):
        x, y = view.xy(lon, lat)
        if 40 < x < W - 40 and 30 < y < H - 30:
            labels.append(f'<text x="{x:.0f}" y="{y:.0f}" font-size="26" font-style="italic" '
                          f'fill="{WATER_LABEL}" text-anchor="middle">{text}</text>')
    base = (
        f'<rect width="{W}" height="{H}" fill="{WATER}"/>'
        f'<path fill="{LAND}" d="{path_d(coarse_land, view, 3)}"/>'
        f'<g stroke="#ffffff" stroke-width="1.6" stroke-linejoin="round">{"".join(council_layers)}</g>'
        f'<path fill="none" stroke="{EDGE}" stroke-width="2" stroke-linejoin="round" d="{path_d(outline, view)}"/>'
        + "".join(labels)
    )
    cbd = (f'<circle cx="{gx:.0f}" cy="{gy:.0f}" r="6" fill="#1f2933" stroke="#ffffff" stroke-width="2"/>'
           + halo(gx + 10, gy - 10, "CBD", 'font-size="22" font-weight="700"', "#1f2933"))
    return view, land, base, cbd


def halo(x, y, text, attrs, colour):
    """Text with a white outline drawn underneath, so it reads over any fill."""
    return (f'<text x="{x:.0f}" y="{y:.0f}" {attrs} fill="#ffffff" stroke="#ffffff" stroke-width="5" '
            f'stroke-linejoin="round">{text}</text><text x="{x:.0f}" y="{y:.0f}" {attrs} fill="{colour}">{text}</text>')


def boxes_overlap(a, b):
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


def place_labels(cands, rect, taken):
    """Greedy label placement: skip a label rather than let it collide."""
    out = []
    rx, ry, rw, rh = rect
    for text, x, y, size in cands:
        w = len(text) * size * 0.56 + 6
        h = size + 4
        for dx, dy in ((0, 0), (0, -h), (0, h), (-w / 3, 0), (w / 3, 0)):
            bx = (x + dx - w / 2, y + dy - h / 2, x + dx + w / 2, y + dy + h / 2)
            if bx[0] < rx + 4 or bx[2] > rx + rw - 4 or bx[1] < ry + 30 or bx[3] > ry + rh - 34:
                continue
            if any(boxes_overlap(bx, t) for t in taken):
                continue
            taken.append(bx)
            out.append((text, x + dx, y + dy + size * 0.35, size))
            break
    return out


def inset_svg(sub, subs, tree_idx, land, rect):
    rx, ry, rw, rh = rect
    g = sub["geom"]
    x0, y0, x1, y1 = g.bounds
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    span = max((x1 - x0) * KX, y1 - y0) * 1.9
    span = max(span, 0.03)  # never closer than about 3 km across
    half = span / 2
    bounds = (cx - half / KX, cy - half, cx + half / KX, cy + half)
    view = View(bounds, rect)
    vis = box(*view.lonlat_box(rect))
    clip_id = "c"
    parts = [f'<clipPath id="{clip_id}"><rect x="{rx}" y="{ry}" width="{rw}" height="{rh}" rx="10"/></clipPath>',
             f'<g clip-path="url(#{clip_id})"><rect x="{rx}" y="{ry}" width="{rw}" height="{rh}" fill="{WATER}"/>']
    tol = max(0.0002, span / 350)
    land_here = land.intersection(vis.buffer(0.002)).simplify(tol, preserve_topology=True)
    parts.append(f'<path fill="{LAND}" d="{path_d(land_here, view)}"/>')
    nearby = [s for s in subs if s is not sub and s["geom"].intersects(vis)]
    near_names = set(sub["neighbours"])
    near_d = "".join(path_d(s["geom"].intersection(vis.buffer(0.002)).simplify(tol, preserve_topology=True), view)
                     for s in nearby)
    parts.append(f'<path fill="#fbfaf6" stroke="{EDGE}" stroke-width="1.6" stroke-linejoin="round" d="{near_d}"/>')
    tg = g.simplify(tol * 0.6, preserve_topology=True)
    parts.append(f'<path fill="{TARGET}" fill-opacity="0.9" stroke="{TARGET_EDGE}" stroke-width="2.5" '
                 f'stroke-linejoin="round" d="{path_d(tg, view, 0)}"/>')

    # neighbour labels, biggest visible part first
    taken = []
    tb = tg.bounds
    tx0, ty1 = view.xy(tb[0], tb[1])
    tx1, ty0 = view.xy(tb[2], tb[3])
    taken.append((tx0 + (tx1 - tx0) * 0.25, ty0 + (ty1 - ty0) * 0.25, tx1 - (tx1 - tx0) * 0.25, ty1 - (ty1 - ty0) * 0.25))
    cands = []
    for s in sorted((s for s in nearby if s["name"] in near_names), key=lambda s: -s["geom"].intersection(vis).area):
        part = s["geom"].intersection(vis.buffer(-0.0015 * span / 0.03))
        if part.is_empty or part.area < (span ** 2) * 0.004:
            continue
        p = part.representative_point()
        x, y = view.xy(p.x, p.y)
        cands.append((s["name"], x, y, 20))
    labels = place_labels(cands, rect, taken)
    parts.append("".join(
        halo(x, y, esc(t), f'font-size="{sz}" text-anchor="middle"', "#2b2f33") for t, x, y, sz in labels))

    # scale bar
    nice = [0.25, 0.5, 1, 2, 3, 5, 10, 20]
    target_px = rw * 0.28
    km = max(k for k in nice if k * view.km_px() <= target_px) if nice[0] * view.km_px() <= target_px else nice[0]
    bar = km * view.km_px()
    bx, by = rx + 14, ry + rh - 16
    parts.append(f'<rect x="{bx - 6}" y="{by - 26}" width="{bar + 12 + 70}" height="36" rx="6" fill="#ffffff" fill-opacity="0.85"/>'
                 f'<path d="M{bx:.0f} {by - 8}v8h{bar:.0f}v-8" fill="none" stroke="#2b2f33" stroke-width="2.5"/>'
                 f'<text x="{bx + bar + 8:.0f}" y="{by + 1}" font-size="18" fill="#2b2f33">{km:g} km</text>')
    parts.append("</g>")
    parts.append(f'<rect x="{rx}" y="{ry}" width="{rw}" height="{rh}" rx="10" fill="none" stroke="#2b2f33" stroke-width="3"/>'
                 f'<rect x="{rx}" y="{ry}" width="128" height="34" rx="10" fill="#2b2f33"/>'
                 f'<text x="{rx + 14}" y="{ry + 24}" font-size="20" font-weight="700" fill="#ffffff">Up close</text>')
    return "".join(parts), bounds


def map_svg(sub, subs, base_view, land, base, cbd):
    g = sub["geom"]
    v = base_view
    b = g.bounds
    ax, ay1 = v.xy(b[0], b[1])
    ax1, ay = v.xy(b[2], b[3])
    tw, th = ax1 - ax, ay1 - ay
    mcx, mcy = (ax + ax1) / 2, (ay + ay1) / 2
    ring_r = max(tw, th) / 2 + 14
    small = max(tw, th) < 40

    size = 380
    m = 16
    corners = [(m, H - size - m), (W - size - m, H - size - m), (W - size - m, m), (m, m)]
    tbox = (mcx - ring_r - 10, mcy - ring_r - 10, mcx + ring_r + 10, mcy + ring_r + 10)
    gx, gy = v.xy(*GPO)
    cbox = (gx - 20, gy - 40, gx + 70, gy + 20)
    rect = None
    for cx, cy in corners:
        r = (cx, cy, cx + size, cy + size)
        if not boxes_overlap(r, tbox) and not boxes_overlap(r, cbox):
            rect = (cx, cy, size, size)
            break
    if rect is None:
        rect = (corners[0][0], corners[0][1], size, size)

    target = g.simplify(0.0006, preserve_topology=True)
    layers = [f'<path fill="{TARGET}" stroke="{TARGET_EDGE}" stroke-width="2" stroke-linejoin="round" d="{path_d(target, v, 0)}"/>']
    if small:
        layers.append(f'<circle cx="{mcx:.0f}" cy="{mcy:.0f}" r="{ring_r:.0f}" fill="none" stroke="{TARGET}" stroke-width="4"/>')
    inset, ib = inset_svg(sub, subs, None, land, rect)
    # show the inset's area on the overview when it is big enough to see
    x0, y1 = v.xy(ib[0], ib[1])
    x1, y0 = v.xy(ib[2], ib[3])
    if x1 - x0 > 2 * ring_r + 8:
        layers.append(f'<rect x="{x0:.0f}" y="{y0:.0f}" width="{x1 - x0:.0f}" height="{y1 - y0:.0f}" '
                      f'fill="none" stroke="#2b2f33" stroke-width="2" stroke-dasharray="8 6"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
            f'font-family="{FONT}">{base}{"".join(layers)}{cbd}{inset}</svg>')


# ---------- cards ----------
def neighbours(subs):
    out = {}
    for s in subs:
        gb = s["geom"].buffer(0.0002)
        out[s["name"]] = sorted(o["name"] for o in subs
                                if o is not s and o["geom"].intersects(gb) and o["geom"].intersection(gb).area > 2e-8)
    return out


def make_card(s, nbs):
    g = s["geom"]
    c = g.centroid if g.centroid.within(g) else g.representative_point()
    dist = km_between((c.x, c.y), GPO)
    dx = (c.x - GPO[0]) * KX
    dy = c.y - GPO[1]
    brg = (math.degrees(math.atan2(dx, dy)) + 360) % 360
    direction = DIR8[int((brg + 22.5) // 45) % 8]
    name = s["name"]
    if name == "Melbourne":
        where = "The CBD: the central city grid around the Melbourne GPO."
        wiki = "Melbourne city centre"
    else:
        km = f"{dist:.1f}" if dist < 10 else f"{dist:.0f}"
        where = f"{km} km {direction} of the CBD."
        wiki = f"{name}, Victoria"
    near = nbs[name]
    look = where + (f" Neighbours: {join_list(near)}." if near else "")

    council = council_name(s["council"])
    about = f"{name} is in the {council}, in the {s['region']} region."
    if s["also"]:
        about += f" Part of it is in the {join_list(council_name(a) for a in s['also'])}."
    area = f"{s['area']:.1f}" if s["area"] < 10 else f"{s['area']:.0f}"
    pcs = s["postcodes"]
    about += f" It covers about {area} km²"
    if pcs:
        about += f" and has the postcode{'s' if len(pcs) > 1 else ''} {join_list(pcs)}."
    else:
        about += "."
    return {
        "id": f"mel-suburb-{slug(name)}",
        "name": name,
        "subtitle": council,
        "badge": ", ".join(pcs),
        "description": about,
        "keyFeatures": look,
        "sourceUrl": "https://en.wikipedia.org/w/index.php?search=" + wiki.replace(",", "%2C").replace(" ", "+"),
        "imageUrl": f"data/packs/{MAP_DIR}/{slug(name)}.svg",
        "noAutoImage": True,
        "imageCredit": "Map from ABS and PSMA boundaries",
        "imageLicense": "CC BY 4.0",
    }


DECK_TEXT = {
    "Inner Metro": "The CBD and the inner suburbs of the Cities of Melbourne, Port Phillip and Yarra.",
    "Inner South East": "Leafy middle-ring suburbs of Bayside, Boroondara, Glen Eira and Stonnington.",
    "Northern": "From Brunswick and Preston out to Craigieburn, Whittlesea and the Nillumbik bush.",
    "Western": "From Footscray and Essendon out to Melton, Sunbury's west and Werribee.",
    "Eastern": "Box Hill, Ringwood and Knox out to the Dandenong Ranges and the Yarra Valley.",
    "Southern": "Dandenong, Frankston and Casey down to Cardinia and the Mornington Peninsula.",
}


def build(outdir):
    psma = load_psma()
    subs = load_suburbs(psma)
    print(f"{len(subs)} suburbs")
    view, land, base, cbd = build_base(subs, psma)
    nbs = neighbours(subs)
    for s in subs:
        s["neighbours"] = nbs[s["name"]]
    map_dir = os.path.join(outdir, MAP_DIR)
    os.makedirs(map_dir, exist_ok=True)
    total = 0
    for s in subs:
        svg = map_svg(s, subs, view, land, base, cbd)
        with open(os.path.join(map_dir, slug(s["name"]) + ".svg"), "w", encoding="utf-8") as f:
            f.write(svg)
        total += len(svg)
    print(f"maps: {total / 1e6:.1f} MB")

    for rid, title, icon, colour, _ in REGIONS:
        members = sorted((s for s in subs if s["region"] == title), key=lambda s: s["name"])
        deck = {
            "id": f"deck-mel-suburbs-{rid}",
            "title": f"Melbourne Suburbs: {title}",
            "category": "Places",
            "icon": icon,
            "color": colour,
            "description": DECK_TEXT[title],
            "region": "Greater Melbourne, Australia",
            "attribution": ("Suburbs and areas: ABS Suburbs and Localities 2021, CC BY 4.0. Map boundaries: "
                            "incorporates or developed using Administrative Boundaries ©PSMA Australia Limited "
                            "licensed by the Commonwealth of Australia under CC BY 4.0 (2017 release, so a few "
                            "newer estates may differ). Regions: Plan Melbourne 2017-2050."),
            "cards": [make_card(s, nbs) for s in members],
        }
        with open(os.path.join(outdir, f"deck-mel-suburbs-{rid}.json"), "w", encoding="utf-8") as f:
            json.dump(deck, f, ensure_ascii=False, indent=1)
        print(f"{deck['id']}: {len(deck['cards'])} cards")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(HERE, "..", "data", "packs"))
    build(ap.parse_args().out)
