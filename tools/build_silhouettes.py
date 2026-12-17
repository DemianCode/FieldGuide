#!/usr/bin/env python3
"""Build the aircraft silhouettes deck.

Each card gets a two-view silhouette (from above and from the side) drawn
by this script from the aircraft's published dimensions: length, wingspan,
fuselage size, wing sweep and taper, tail layout and where the engines sit.
The drawings are simplified, but every part is placed and sized to scale,
so the things a spotter looks for (engine count and position, high or low
wing, T-tail or not, winglets, sweep) come out right.

Nothing is downloaded. Output:
  data/packs/deck-aircraft-silhouettes.json
  data/packs/silhouettes/aircraft/<slug>.svg

Needs: pip install shapely
Run:   python3 tools/build_silhouettes.py
"""
import json
import math
import os
import re

from shapely.geometry import Polygon, box
from shapely.ops import unary_union

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACKS = os.path.join(ROOT, "data", "packs")
IMG_DIR = os.path.join(PACKS, "silhouettes", "aircraft")
IMG_URL = "data/packs/silhouettes/aircraft/{}.svg"

W, H = 1200, 900
BG, INK, LABEL = "#f1f5f9", "#1e293b", "#64748b"

# ---------------------------------------------------------------- aircraft
# Units are metres. x runs from the nose (0) to the tail (L). Key names:
#   L, S, d (fuselage width), dh (fuselage height, default d)
#   nose: nose length; ns: nose bluntness (2 round, 1.2 pointed); nz: nose tip height (-1..1 of dh/2)
#   tl: tail cone length; tup: tail end height above the belly (fraction of dh); te: tail end depth (fraction of dh)
#   wing: x (leading edge at the centreline), cr, ct, sw (leading-edge sweep, deg), z (low/mid/high),
#         dih (dihedral, deg), kink (fraction of half-span where an unswept inner trailing edge ends),
#         shape (trap/ellipse/custom), tip (none/winglet/blended/split/fence/raked), wh (winglet height)
#   ht: tailplane x, span, cr, ct, sw, z ("fus" or "T"), dih
#   vt: fin x, h, cr, ct, sw, dorsal (x where a dorsal fillet starts), twin (y of each fin), cant (deg)
#   eng: list of engines. kind pod (jet under the wing), rear (jet on the rear fuselage),
#        prop (wing nacelle), nose (single nose propeller), box (Concorde-style paired nacelles)
AIRCRAFT = [
    # ------------------------------------------------ airliners
    dict(slug="airbus-a320", name="Airbus A320", maker="Airbus", role="Narrow-body airliner",
         badge="2 jets", L=37.6, S=35.8, d=3.95, nose=4.6, tl=11, tup=0.55,
         wing=dict(x=12.6, cr=7.6, ct=1.5, sw=27, z="low", dih=5, kink=0.33, tip="blended", wh=2.4),
         ht=dict(x=31.3, span=12.5, cr=3.9, ct=1.3, sw=33),
         vt=dict(x=29.4, h=5.9, cr=6.0, ct=1.9, sw=40),
         eng=[dict(kind="pod", y=5.75, len=4.5, dia=2.3, fwd=2.6)],
         desc="The A320 is Airbus's best-selling short and medium-haul jet and the backbone of Jetstar's domestic fleet. It seats about 150 to 180 people.",
         look="Two round engines hung under the wings. Upturned sharklets on the tips of newer jets. Blunt nose and a fin with no long fillet in front of it."),
    dict(slug="airbus-a321neo", name="Airbus A321neo", maker="Airbus", role="Narrow-body airliner",
         badge="2 jets", L=44.5, S=35.8, d=3.95, nose=4.6, tl=11, tup=0.55,
         wing=dict(x=16.6, cr=7.6, ct=1.5, sw=27, z="low", dih=5, kink=0.33, tip="blended", wh=2.4),
         ht=dict(x=38.2, span=12.5, cr=3.9, ct=1.3, sw=33),
         vt=dict(x=36.3, h=5.9, cr=6.0, ct=1.9, sw=40),
         eng=[dict(kind="pod", y=5.75, len=5.0, dia=2.5, fwd=3.0)],
         desc="The stretched member of the A320 family, with new engines. Jetstar and Qantas fly long-range versions on busy domestic and short international routes.",
         look="Same wings and tail as the A320 on a much longer body, so the wings look set far back. Big round engines that reach well ahead of the wing."),
    dict(slug="airbus-a220-300", name="Airbus A220-300", maker="Airbus", role="Narrow-body airliner",
         badge="2 jets", L=38.7, S=35.1, d=3.7, nose=4.2, tl=10.5, tup=0.55,
         wing=dict(x=14.0, cr=7.4, ct=1.4, sw=28, z="low", dih=5, kink=0.3, tip="raked"),
         ht=dict(x=33.0, span=11.5, cr=3.7, ct=1.2, sw=33),
         vt=dict(x=30.8, h=6.6, cr=6.0, ct=2.2, sw=42),
         eng=[dict(kind="pod", y=4.8, len=4.8, dia=2.3, fwd=3.0)],
         desc="Designed by Bombardier as the CSeries and taken over by Airbus. QantasLink is bringing it in to replace its Boeing 717s.",
         look="Very large engines for its size, slung low and far forward. Plain wing tips with no winglets, and a tall fin."),
    dict(slug="boeing-737-800", name="Boeing 737-800", maker="Boeing", role="Narrow-body airliner",
         badge="2 jets", L=39.5, S=35.8, d=3.76, nose=4.4, tl=10, tup=0.6,
         wing=dict(x=14.4, cr=7.9, ct=1.3, sw=28, z="low", dih=6, kink=0.32, tip="blended", wh=2.5),
         ht=dict(x=33.8, span=14.4, cr=4.2, ct=1.3, sw=35),
         vt=dict(x=31.1, h=6.9, cr=6.3, ct=2.0, sw=38, dorsal=25.5),
         eng=[dict(kind="pod", y=4.9, len=4.1, dia=1.9, fwd=3.3)],
         desc="One of the most common airliners in Australian skies, flown by Qantas and Virgin Australia on domestic routes. It seats about 170 to 190 people.",
         look="Engines tucked close under the wing and pushed well forward. A long low fillet runs forward from the fin along the top of the body. Tall blended winglets."),
    dict(slug="boeing-737-max-8", name="Boeing 737 MAX 8", maker="Boeing", role="Narrow-body airliner",
         badge="2 jets", L=39.5, S=35.9, d=3.76, nose=4.4, tl=11, tup=0.6,
         wing=dict(x=14.4, cr=7.9, ct=1.3, sw=28, z="low", dih=6, kink=0.32, tip="split", wh=2.9),
         ht=dict(x=33.8, span=14.4, cr=4.2, ct=1.3, sw=35),
         vt=dict(x=31.1, h=6.9, cr=6.3, ct=2.0, sw=38, dorsal=25.5),
         eng=[dict(kind="pod", y=4.9, len=4.7, dia=2.1, fwd=3.6)],
         desc="The newest 737, with bigger, quieter engines. Virgin Australia flies it alongside its older 737-800s.",
         look="Split winglets that point both up and down. Larger engines than the 737-800 with saw-tooth edges at the back. Same long fin fillet."),
    dict(slug="embraer-e190", name="Embraer E190", maker="Embraer", role="Regional jet",
         badge="2 jets", L=36.2, S=28.7, d=3.0, nose=3.8, tl=9.5, tup=0.6,
         wing=dict(x=14.0, cr=6.4, ct=1.2, sw=28, z="low", dih=5, kink=0.32, tip="winglet", wh=1.7),
         ht=dict(x=31.2, span=10.0, cr=3.2, ct=1.2, sw=33),
         vt=dict(x=29.2, h=5.7, cr=5.4, ct=2.0, sw=40),
         eng=[dict(kind="pod", y=4.2, len=3.8, dia=1.6, fwd=2.4)],
         desc="A Brazilian jet seating about 100 people. In Australia it is flown by Alliance Airlines, including on QantasLink routes.",
         look="Looks like a small A320 but with a slimmer body, smaller engines and short swept winglets. The fin is tall for the size of the jet."),
    dict(slug="boeing-717", name="Boeing 717", maker="Boeing", role="Regional jet",
         badge="2 jets at tail", L=37.8, S=28.5, d=3.34, nose=4.6, tl=9, tup=0.7, te=0.25,
         wing=dict(x=15.4, cr=6.6, ct=1.4, sw=27, z="low", dih=4, kink=0.28),
         ht=dict(x=34.0, span=12.2, cr=3.0, ct=1.4, sw=31, z="T"),
         vt=dict(x=31.1, h=4.3, cr=5.6, ct=3.4, sw=45),
         eng=[dict(kind="rear", x=27.6, len=5.4, dia=1.75, z=1.55)],
         desc="A short-haul jet that began life as the McDonnell Douglas MD-95. QantasLink has long used it on domestic routes and is now replacing it with the A220.",
         look="Two engines mounted on the sides of the rear fuselage, a T-tail with the tailplane on top of the fin, and a clean wing with nothing hanging under it."),
    dict(slug="fokker-100", name="Fokker 100", maker="Fokker", role="Regional jet",
         badge="2 jets at tail", L=35.5, S=28.1, d=3.3, nose=4.2, tl=9, tup=0.65, te=0.25,
         wing=dict(x=13.6, cr=5.9, ct=1.4, sw=20, z="low", dih=3, kink=0.25),
         ht=dict(x=32.0, span=10.0, cr=2.8, ct=1.4, sw=26, z="T"),
         vt=dict(x=28.8, h=4.3, cr=5.3, ct=3.4, sw=42),
         eng=[dict(kind="rear", x=26.2, len=5.6, dia=1.6, z=1.4)],
         desc="A Dutch regional jet from the late 1980s. Alliance Airlines flies many of them on charter and mining routes around Australia.",
         look="Like the 717 it has rear-mounted engines and a T-tail, but the wing is less swept and the engines sit further back with long exhausts."),
    dict(slug="airbus-a330-300", name="Airbus A330-300", maker="Airbus", role="Wide-body airliner",
         badge="2 jets", L=63.7, S=60.3, d=5.64, nose=6.6, tl=18, tup=0.55,
         wing=dict(x=22.4, cr=12.2, ct=2.6, sw=32, z="low", dih=5.5, kink=0.32, tip="winglet", wh=2.7),
         ht=dict(x=54.6, span=19.4, cr=6.4, ct=2.3, sw=33),
         vt=dict(x=51.6, h=8.6, cr=8.4, ct=2.9, sw=42),
         eng=[dict(kind="pod", y=9.4, len=6.2, dia=3.0, fwd=4.0)],
         desc="A twin-engine wide-body used by Qantas on domestic and Asian routes, and by many visiting airlines.",
         look="A long wide body with two engines, a long thin swept wing and sharp upright winglets. It shares its tail and nose with the four-engine A340."),
    dict(slug="airbus-a350-900", name="Airbus A350-900", maker="Airbus", role="Wide-body airliner",
         badge="2 jets", L=66.8, S=64.8, d=5.96, nose=6.4, tl=18, tup=0.55,
         wing=dict(x=24.0, cr=13.0, ct=2.4, sw=34, z="low", dih=6, kink=0.3, tip="blended", wh=3.6),
         ht=dict(x=57.0, span=19.9, cr=6.6, ct=2.3, sw=34),
         vt=dict(x=53.6, h=9.4, cr=8.8, ct=3.0, sw=42),
         eng=[dict(kind="pod", y=10.2, len=7.0, dia=3.5, fwd=4.8)],
         desc="Airbus's newest long-haul twin, built largely from carbon fibre. Many airlines fly it into Melbourne, and Qantas has ordered a longer version for non-stop flights to London and New York.",
         look="Wingtips that curve smoothly upward, very large engines, and a dark painted surround on the cockpit windows that looks like a mask."),
    dict(slug="boeing-787-9", name="Boeing 787-9 Dreamliner", maker="Boeing", role="Wide-body airliner",
         badge="2 jets", L=62.8, S=60.1, d=5.77, nose=7.0, ns=1.7, tl=17, tup=0.55,
         wing=dict(x=23.6, cr=11.8, ct=1.8, sw=34, z="low", dih=7, kink=0.3, tip="raked"),
         ht=dict(x=54.0, span=19.4, cr=6.4, ct=2.2, sw=35),
         vt=dict(x=50.5, h=9.0, cr=8.4, ct=2.8, sw=42),
         eng=[dict(kind="pod", y=9.8, len=7.0, dia=3.2, fwd=4.6)],
         desc="A long-haul twin flown by Qantas on routes such as Perth to London. Jetstar flies the shorter 787-8.",
         look="Long, very flexible wings that bend up in flight and end in raked tips with no winglets. A smooth rounded nose and saw-tooth edges on the back of the engines."),
    dict(slug="boeing-777-300er", name="Boeing 777-300ER", maker="Boeing", role="Wide-body airliner",
         badge="2 jets", L=73.9, S=64.8, d=6.2, nose=7.2, tl=19, tup=0.6, te=0.2,
         wing=dict(x=27.8, cr=14.0, ct=2.2, sw=33, z="low", dih=6, kink=0.3, tip="raked"),
         ht=dict(x=64.2, span=21.5, cr=7.2, ct=2.5, sw=35),
         vt=dict(x=60.4, h=9.3, cr=9.6, ct=3.2, sw=42),
         eng=[dict(kind="pod", y=9.7, len=7.4, dia=3.9, fwd=4.4)],
         desc="The largest twin-engine airliner in common service. Many long-haul airlines fly it into Melbourne, Emirates among them.",
         look="Two huge engines, about as wide as a 737's body. Raked wingtips, and a tail cone squeezed into a flat vertical blade instead of a point."),
    dict(slug="airbus-a380", name="Airbus A380", maker="Airbus", role="Double-deck airliner",
         badge="4 jets", L=72.7, S=79.8, d=7.14, dh=8.4, nose=6.8, ns=1.8, nz=-0.25, tl=17, tup=0.62,
         wing=dict(x=24.2, cr=18.0, ct=4.0, sw=35, z="low", dih=5.5, kink=0.28, tip="fence", wh=1.6),
         ht=dict(x=61.2, span=30.4, cr=8.6, ct=3.0, sw=36),
         vt=dict(x=57.0, h=11.4, cr=12.6, ct=4.2, sw=40),
         eng=[dict(kind="pod", y=14.8, len=6.6, dia=3.0, fwd=3.8),
              dict(kind="pod", y=25.9, len=6.6, dia=3.0, fwd=3.2)],
         desc="The world's largest airliner, with two full passenger decks. Qantas and Emirates fly it to Melbourne.",
         look="Four engines and a tall, deep body with two decks all the way along. The huge wing is broad at the root and has small fences on the tips."),
    dict(slug="boeing-747-8", name="Boeing 747-8", maker="Boeing", role="Wide-body airliner",
         badge="4 jets", L=76.3, S=68.4, d=6.5, nose=6.5, tl=18, tup=0.6,
         hump=(28.0, 2.4),
         wing=dict(x=23.0, cr=15.2, ct=3.0, sw=40, z="low", dih=7, kink=0.3, tip="raked"),
         ht=dict(x=66.8, span=22.2, cr=8.0, ct=2.6, sw=37),
         vt=dict(x=63.0, h=10.4, cr=9.4, ct=3.2, sw=45),
         eng=[dict(kind="pod", y=12.0, len=7.0, dia=3.3, fwd=4.2),
              dict(kind="pod", y=21.0, len=7.0, dia=3.3, fwd=3.4)],
         desc="The last and longest version of the original jumbo jet. Most still flying today carry cargo.",
         look="The famous hump of the upper deck behind the cockpit, four engines and a strongly swept wing."),
    dict(slug="atr-72", name="ATR 72", maker="ATR", role="Regional turboprop",
         badge="2 props", L=27.2, S=27.1, d=2.57, dh=2.65, nose=2.8, tl=8.5, tup=0.75, te=0.22,
         bump=(10.5, 15.5, 0.45),
         wing=dict(x=11.2, cr=2.6, ct=1.4, sw=2, z="high", dih=1),
         ht=dict(x=24.6, span=7.3, cr=1.8, ct=1.2, sw=10, z="T"),
         vt=dict(x=21.6, h=4.2, cr=4.0, ct=2.2, sw=35, dorsal=18.5),
         eng=[dict(kind="prop", y=4.05, len=4.6, dia=1.15, fwd=2.2, prop=3.9)],
         desc="A French-Italian turboprop seating about 70, one of the most common regional aircraft in the world.",
         look="High straight wing, a T-tail, and short engine nacelles with six-bladed propellers. Bulges low on the body hold the landing gear."),
    dict(slug="dash-8-q400", name="De Havilland Canada Dash 8-400", maker="De Havilland Canada", role="Regional turboprop",
         badge="2 props", L=32.8, S=28.4, d=2.69, nose=3.0, tl=9, tup=0.7, te=0.22,
         wing=dict(x=13.3, cr=3.1, ct=1.5, sw=2, z="high", dih=2),
         ht=dict(x=29.6, span=8.6, cr=2.2, ct=1.4, sw=12, z="T"),
         vt=dict(x=26.0, h=5.0, cr=4.4, ct=3.1, sw=32, dorsal=23.0),
         eng=[dict(kind="prop", y=4.1, len=8.0, dia=1.3, fwd=2.4, prop=4.1)],
         desc="The fastest of the common regional turboprops, flown by QantasLink across eastern Australia. Often called the Q400.",
         look="A long thin body, high straight wing and T-tail. The engine nacelles are very long and stretch well behind the wing, because the main wheels fold into them."),
    dict(slug="saab-340", name="Saab 340", maker="Saab", role="Regional turboprop",
         badge="2 props", L=19.7, S=21.4, d=2.31, nose=2.4, tl=6.5, tup=0.68, te=0.25,
         wing=dict(x=7.8, cr=2.7, ct=1.2, sw=3, z="low", dih=7),
         ht=dict(x=16.3, span=9.2, cr=2.0, ct=1.1, sw=12, dih=7),
         vt=dict(x=15.2, h=3.4, cr=3.4, ct=1.7, sw=38, dorsal=12.5),
         eng=[dict(kind="prop", y=3.3, len=4.3, dia=1.05, fwd=1.8, prop=3.35)],
         desc="A Swedish 34-seat turboprop. Rex (Regional Express) flies it to towns all over regional Australia.",
         look="Low wing with clear dihedral, a wide tailplane with upturned dihedral too, and engines sitting on top of the wing. Short, stubby body."),
    # ------------------------------------------------ general aviation
    dict(slug="cessna-172", name="Cessna 172 Skyhawk", maker="Cessna", role="Light aircraft",
         badge="1 prop", L=8.3, S=11.0, d=1.12, dh=1.45, nose=1.6, ns=2.2, nz=0.1, tl=4.6, tup=0.62, te=0.18,
         cabin_drop=(4.0, 0.35),
         wing=dict(x=2.3, cr=1.63, ct=1.12, sw=0, z="high", dih=1.7, taper_from=0.47, strut=0.48),
         ht=dict(x=7.0, span=3.45, cr=1.2, ct=0.8, sw=8),
         vt=dict(x=6.6, h=1.3, cr=1.4, ct=0.7, sw=38, dorsal=4.7),
         eng=[dict(kind="nose", prop=1.9)],
         desc="The most-produced aircraft ever and the classic flying school trainer, seen at Moorabbin and country airfields everywhere.",
         look="High wing held up by a single strut on each side, one propeller, a swept fin and a tail boom that tapers away behind the cabin."),
    dict(slug="piper-pa-28", name="Piper PA-28 Cherokee", maker="Piper", role="Light aircraft",
         badge="1 prop", L=7.3, S=10.7, d=1.1, dh=1.3, nose=1.6, ns=2.2, nz=0.0, tl=4.0, tup=0.5, te=0.2,
         canopy=(1.9, 4.2, 0.35),
         wing=dict(x=2.2, cr=1.6, ct=1.1, sw=0, z="low", dih=7, taper_from=0.45),
         ht=dict(x=6.3, span=3.7, cr=0.8, ct=0.8, sw=0),
         vt=dict(x=6.0, h=1.2, cr=1.1, ct=0.6, sw=32, dorsal=5.0),
         eng=[dict(kind="nose", prop=1.88)],
         desc="A four-seat trainer and touring aircraft, the low-wing rival to the Cessna 172 at flying schools.",
         look="Low wing with strong dihedral, no struts, one propeller and an all-moving tailplane at the bottom of the fin."),
    dict(slug="cessna-208-caravan", name="Cessna 208 Caravan", maker="Cessna", role="Utility turboprop",
         badge="1 prop", L=12.7, S=15.9, d=1.6, dh=1.75, nose=3.0, ns=1.8, nz=-0.1, tl=5.2, tup=0.65, te=0.18,
         bump=(3.4, 9.6, 0.45),
         wing=dict(x=4.2, cr=1.98, ct=1.2, sw=0, z="high", dih=3, taper_from=0.4, strut=0.55),
         ht=dict(x=11.4, span=6.3, cr=1.6, ct=1.0, sw=8),
         vt=dict(x=10.6, h=2.3, cr=2.0, ct=1.0, sw=38, dorsal=8.6),
         eng=[dict(kind="nose", prop=2.7)],
         desc="A rugged single-engine turboprop that carries passengers, freight and skydivers to short dirt strips. Often fitted with a cargo pod under the belly.",
         look="High strut-braced wing, a long nose holding a turbine engine, and a cargo pod slung under the body."),
    dict(slug="pilatus-pc-12", name="Pilatus PC-12", maker="Pilatus", role="Utility turboprop",
         badge="1 prop", L=14.4, S=16.3, d=1.55, dh=1.65, nose=3.2, ns=1.8, nz=-0.05, tl=5.4, tup=0.6, te=0.2,
         wing=dict(x=5.4, cr=2.3, ct=1.15, sw=3, z="low", dih=5, tip="winglet", wh=0.8),
         ht=dict(x=13.3, span=5.2, cr=1.3, ct=0.8, sw=15, z="T"),
         vt=dict(x=11.4, h=2.3, cr=2.4, ct=1.5, sw=42, dorsal=9.5),
         eng=[dict(kind="nose", prop=2.67)],
         desc="A Swiss single-engine turboprop. The Royal Flying Doctor Service uses it as a flying ambulance across outback Australia.",
         look="One propeller, a low wing with small winglets and a T-tail with a tall swept fin. Larger and longer than a piston single."),
    dict(slug="beechcraft-king-air-350", name="Beechcraft King Air 350", maker="Beechcraft", role="Twin turboprop",
         badge="2 props", L=14.2, S=17.7, d=1.37, dh=1.45, nose=2.6, ns=1.8, nz=-0.05, tl=5.0, tup=0.62, te=0.2,
         wing=dict(x=5.2, cr=2.3, ct=1.0, sw=4, z="low", dih=6, tip="winglet", wh=0.7),
         ht=dict(x=13.1, span=5.6, cr=1.3, ct=0.8, sw=15, z="T"),
         vt=dict(x=11.4, h=2.4, cr=2.4, ct=1.4, sw=40, dorsal=9.8),
         eng=[dict(kind="prop", y=2.6, len=3.6, dia=0.75, fwd=1.6, prop=2.67)],
         desc="A twin turboprop used for charter, survey and air ambulance work. The Royal Flying Doctor Service flies the King Air too.",
         look="Two propellers close to the body, a low wing with winglets and a T-tail. Its slim nose sits well ahead of the engines."),
    # ------------------------------------------------ RAAF
    dict(slug="f-35a-lightning-ii", name="F-35A Lightning II", maker="Lockheed Martin", role="RAAF stealth fighter",
         badge="1 jet", L=15.7, S=10.7, d=2.9, dh=1.9, nose=5.0, ns=1.35, nz=-0.1, tl=3.0, tup=0.5, te=0.35,
         canopy=(2.7, 5.6, 0.55), taper_w=0.45, fore=(4.2, 7.0, 1.5),
         wing=dict(x=6.0, cr=6.8, ct=1.3, sw=33, z="mid", dih=-2, te_sw=-14),
         ht=dict(x=11.9, span=6.7, cr=3.0, ct=0.9, sw=33, te_sw=-14, z="mid"),
         vt=dict(x=11.1, h=2.4, cr=2.8, ct=1.0, sw=40, twin=1.25, cant=25),
         eng=[],
         desc="The RAAF's main fighter, flown from Williamtown and Tindal. It is built to be hard to see on radar.",
         look="A wide, flat body with angled edges, a diamond-shaped wing and tailplane whose back edges sweep forward, and two fins leaning outward."),
    dict(slug="fa-18f-super-hornet", name="F/A-18F Super Hornet", maker="Boeing", role="RAAF fighter",
         badge="2 jets", L=18.3, S=13.6, d=2.5, dh=1.7, nose=4.4, ns=1.4, nz=-0.1, tl=2.8, tup=0.45, te=0.4,
         canopy=(2.8, 7.0, 0.6), taper_w=0.55, fore=(4.8, 8.0, 1.25),
         lex=[(4.0, 0.62), (6.5, 1.25), (8.4, 1.85), (9.4, 2.3)],
         wing=dict(x=8.6, cr=5.0, ct=1.6, sw=28, z="mid", dih=-3, te_sw=-8, tip="rail"),
         ht=dict(x=14.4, span=7.0, cr=2.9, ct=1.0, sw=42, z="mid", dih=-2),
         vt=dict(x=11.8, h=3.0, cr=3.2, ct=1.3, sw=42, twin=1.3, cant=20),
         eng=[],
         desc="A two-seat strike fighter based at Amberley. The RAAF also flies the EA-18G Growler, an electronic warfare version that looks almost the same.",
         look="Long strakes running forward from the wing roots beside the cockpit, two fins leaning outward and a long two-seat canopy."),
    dict(slug="bae-hawk-127", name="BAE Hawk 127", maker="BAE Systems", role="RAAF jet trainer",
         badge="1 jet", L=12.4, S=9.9, d=1.0, dh=1.5, nose=3.6, ns=1.5, nz=-0.1, tl=3.4, tup=0.55, te=0.3,
         canopy=(2.2, 5.4, 0.55), intakes=(4.0, 6.8, 0.42),
         wing=dict(x=5.2, cr=3.0, ct=1.0, sw=26, z="low", dih=2),
         ht=dict(x=10.6, span=4.4, cr=1.4, ct=0.6, sw=30, dih=-10),
         vt=dict(x=9.2, h=2.1, cr=2.6, ct=0.9, sw=45),
         eng=[],
         desc="The RAAF's lead-in fighter trainer, where pilots learn to fly fast jets before moving on to the F-35.",
         look="A slim jet with a stepped two-seat canopy, intakes on each side of the body, a low swept wing and a tailplane that droops downward."),
    dict(slug="pilatus-pc-21", name="Pilatus PC-21", maker="Pilatus", role="RAAF trainer",
         badge="1 prop", L=11.2, S=9.1, d=0.95, dh=1.35, nose=2.6, ns=1.6, nz=-0.05, tl=3.6, tup=0.5, te=0.25,
         canopy=(2.6, 5.8, 0.6),
         wing=dict(x=4.0, cr=2.2, ct=1.0, sw=12, z="low", dih=6),
         ht=dict(x=9.9, span=4.0, cr=1.3, ct=0.7, sw=20),
         vt=dict(x=9.2, h=1.9, cr=1.8, ct=0.8, sw=42, dorsal=7.6),
         eng=[dict(kind="nose", prop=2.4)],
         desc="The RAAF's basic trainer at East Sale in Gippsland, a turboprop built to handle like a jet.",
         look="A single propeller on a pointed nose, a long two-seat bubble canopy and a slightly swept low wing."),
    dict(slug="c-130j-hercules", name="C-130J Hercules", maker="Lockheed Martin", role="RAAF transport",
         badge="4 props", L=29.8, S=40.4, d=4.3, dh=4.6, nose=3.2, ns=2.2, nz=-0.1, tl=10.5, tup=0.78, te=0.2,
         bump=(11.0, 17.5, 0.6), sponson=(11.0, 17.5, 0.55),
         wing=dict(x=10.6, cr=4.9, ct=2.4, sw=2, z="high", dih=2),
         ht=dict(x=25.6, span=16.3, cr=3.6, ct=1.6, sw=6),
         vt=dict(x=23.4, h=6.0, cr=5.6, ct=2.6, sw=22, dorsal=19.5),
         eng=[dict(kind="prop", y=4.9, len=5.0, dia=1.25, fwd=2.6, prop=4.1),
              dict(kind="prop", y=9.9, len=5.0, dia=1.25, fwd=2.4, prop=4.1)],
         desc="The RAAF's tactical transport, based at Richmond. It can land on short rough strips and drop cargo by parachute.",
         look="Four propellers on a high straight wing, a short rounded nose and a rear fuselage that sweeps up to the tail, where the loading ramp is."),
    dict(slug="c-17a-globemaster-iii", name="C-17A Globemaster III", maker="Boeing", role="RAAF heavy transport",
         badge="4 jets", L=53.0, S=51.8, d=6.85, dh=6.9, nose=6.0, nz=-0.15, tl=17, tup=0.82, te=0.18,
         bump=(18.0, 33.0, 0.9), sponson=(18.0, 33.0, 0.8),
         wing=dict(x=19.0, cr=11.0, ct=3.2, sw=28, z="high", dih=-3, tip="winglet", wh=2.9),
         ht=dict(x=48.0, span=19.8, cr=5.0, ct=2.6, sw=28, z="T", dih=-2),
         vt=dict(x=42.4, h=8.4, cr=8.6, ct=5.4, sw=40),
         eng=[dict(kind="pod", y=8.6, len=5.6, dia=2.6, fwd=3.4),
              dict(kind="pod", y=14.6, len=5.6, dia=2.6, fwd=3.0)],
         desc="A huge four-jet transport based at Amberley, able to carry tanks or helicopters to rough runways.",
         look="High swept wing drooping toward the tips, four jets, winglets, a T-tail, and a deep body with bulging gear fairings and an upswept tail."),
    dict(slug="kc-30a", name="Airbus KC-30A", maker="Airbus", role="RAAF air-to-air refueller",
         badge="2 jets", L=58.8, S=60.3, d=5.64, nose=6.6, tl=18, tup=0.55, boom=True,
         wing=dict(x=20.4, cr=12.2, ct=2.6, sw=32, z="low", dih=5.5, kink=0.32, tip="winglet", wh=2.7),
         ht=dict(x=49.8, span=19.4, cr=6.4, ct=2.3, sw=33),
         vt=dict(x=46.8, h=8.6, cr=8.4, ct=2.9, sw=42),
         eng=[dict(kind="pod", y=9.4, len=6.2, dia=3.0, fwd=4.0),
              dict(kind="store", y=25.0, len=4.2, dia=0.9, fwd=0.6)],
         desc="An A330-200 airliner converted into a flying fuel tanker. It refuels other aircraft in flight from a boom under its tail or from hose pods under the wings.",
         look="An A330 shape with a refuelling boom stowed under the tail and two small pods hanging near the wingtips."),
    dict(slug="p-8a-poseidon", name="P-8A Poseidon", maker="Boeing", role="RAAF maritime patrol",
         badge="2 jets", L=39.5, S=37.6, d=3.76, nose=4.4, tl=11, tup=0.6,
         wing=dict(x=14.4, cr=7.9, ct=1.3, sw=28, z="low", dih=6, kink=0.32, tip="raked"),
         ht=dict(x=33.8, span=14.4, cr=4.2, ct=1.3, sw=35),
         vt=dict(x=31.1, h=6.9, cr=6.3, ct=2.0, sw=38, dorsal=25.5),
         eng=[dict(kind="pod", y=4.9, len=4.1, dia=1.9, fwd=3.3)],
         desc="A submarine hunter based on the Boeing 737, flown from Edinburgh in South Australia.",
         look="A 737 body with raked wingtips instead of winglets and almost no cabin windows."),
    dict(slug="e-7a-wedgetail", name="E-7A Wedgetail", maker="Boeing", role="RAAF airborne radar",
         badge="2 jets", L=33.6, S=35.8, d=3.76, nose=4.4, tl=10, tup=0.6,
         radar=(16.2, 26.9, 1.3, 1.0), ventral=True,
         wing=dict(x=12.0, cr=7.9, ct=1.3, sw=28, z="low", dih=6, kink=0.32, tip="blended", wh=2.5),
         ht=dict(x=28.0, span=14.4, cr=4.2, ct=1.3, sw=35),
         vt=dict(x=25.3, h=6.9, cr=6.3, ct=2.0, sw=38, dorsal=20.0),
         eng=[dict(kind="pod", y=4.9, len=4.1, dia=1.9, fwd=3.3)],
         desc="An airborne early warning aircraft based at Williamtown. Its radar can watch the sky over a huge area.",
         look="A 737 with a flat radar beam standing on top of the body, like a fin on its back, and small fins under the tail."),
    # ------------------------------------------------ classics
    dict(slug="supermarine-spitfire", name="Supermarine Spitfire", maker="Supermarine", role="Second World War fighter",
         badge="1 prop", L=9.5, S=11.2, d=0.9, dh=1.3, nose=3.2, ns=1.6, nz=0.05, tl=4.4, tup=0.45, te=0.15,
         canopy=(3.4, 4.9, 0.45), bump=(3.6, 4.6, 0.0),
         wing=dict(x=2.5, cr=2.5, ct=0, sw=0, z="low", dih=6, shape="ellipse"),
         ht=dict(x=8.5, span=3.2, cr=1.1, ct=0, sw=0, shape="ellipse"),
         vt=dict(x=8.3, h=1.6, cr=1.2, ct=0.5, sw=20, round=True),
         eng=[dict(kind="nose", prop=3.27)],
         desc="The famous British fighter of the Second World War. Restored Spitfires still fly at air shows around Australia.",
         look="A graceful elliptical wing with curved tips, a long nose, a bubble canopy and a rounded fin."),
    dict(slug="douglas-dc-3", name="Douglas DC-3", maker="Douglas", role="Classic airliner",
         badge="2 props", L=19.7, S=29.0, d=2.4, dh=2.5, nose=2.6, ns=1.8, nz=0.0, tl=8.0, tup=0.5, te=0.15,
         wing=dict(x=5.6, cr=4.3, ct=1.3, sw=15, z="low", dih=5, centre=2.9),
         ht=dict(x=16.4, span=8.7, cr=2.5, ct=1.1, sw=10),
         vt=dict(x=15.6, h=3.0, cr=3.4, ct=1.3, sw=30, round=True, dorsal=13.5),
         eng=[dict(kind="prop", y=2.85, len=4.0, dia=1.5, fwd=1.6, prop=3.5)],
         desc="The airliner that made air travel common in the 1930s and 40s. Australia's airlines flew many, and a few restored ones still fly.",
         look="Two big round radial engines, a wing with a straight centre section and swept-back outer panels, and a rounded fin."),
    dict(slug="concorde", name="Concorde", maker="BAC and Aerospatiale", role="Supersonic airliner",
         badge="4 jets", L=61.7, S=25.6, d=2.88, dh=3.3, nose=13.0, ns=1.25, nz=-0.1, tl=6, tup=0.55, te=0.35,
         wing=dict(z="mid-low", dih=0, shape="custom",
                   le=[(1.4, 15.5), (2.2, 22.0), (3.4, 28.5), (5.2, 35.0), (7.8, 41.0), (10.6, 47.0), (12.8, 53.2)],
                   te=[(12.8, 56.4), (8.0, 57.6), (1.4, 58.6)], root_z=-0.8, thick=1.4),
         ht=None,
         vt=dict(x=48.8, h=7.4, cr=11.2, ct=2.6, sw=48),
         eng=[dict(kind="box", y0=2.4, y1=6.5, x0=38.0, x1=58.0, h=1.6)],
         desc="The Anglo-French airliner that flew at twice the speed of sound from 1976 to 2003. It visited Australia on special flights.",
         look="A slender delta wing with curved leading edges, no tailplane, a long pointed nose and four engines in two boxes under the wing."),
]

# ---------------------------------------------------------------- geometry

def prof(t, n=2.0):
    """Nose curve: 0 at the tip, 1 at full width. n=2 is round, lower is sharper."""
    t = min(max(t, 0.0), 1.0)
    return (1 - (1 - t) ** n) ** (1 / n)


def half_width(a, x):
    L, d, nl, ns, tl = a["L"], a["d"], a["nose"], a.get("ns", 2.0), a["tl"]
    w = d / 2
    if a.get("fore"):
        # fighters: slim nose and cockpit, widening where the intakes start
        x1, x2, nd = a["fore"]
        if x < x1:
            w = nd / 2 * (prof(x / nl, ns) if x < nl else 1.0)
        elif x < x2:
            t = (x - x1) / (x2 - x1)
            w = nd / 2 + (d / 2 - nd / 2) * (3 * t * t - 2 * t ** 3)
    elif x < nl:
        w *= prof(x / nl, ns)
    if a.get("taper_w") is not None and x > nl:
        # fighters: body narrows steadily toward the exhaust
        k = (x - nl) / (L - nl)
        w *= 1 - (1 - a["taper_w"]) * max(0.0, (k - 0.55) / 0.45)
    elif x > L - tl:
        t = (x - (L - tl)) / tl
        end = 0.08 * d
        w = w + (end - w) * t ** 1.4
    return max(w, 0.0)


def profile(a, x):
    """Side view of the fuselage at x: (top z, bottom z)."""
    L, nl, ns, tl = a["L"], a["nose"], a.get("ns", 2.0), a["tl"]
    dh = a.get("dh", a["d"])
    h2 = dh / 2
    nz = a.get("nz", -0.15) * h2
    top, bot = h2, -h2
    if x < nl * 1.35:
        top = nz + (h2 - nz) * prof(x / (nl * 1.35), ns)
    if x < nl:
        bot = nz - (h2 + nz) * prof(x / nl, ns)
    zc = -h2 + a.get("tup", 0.6) * dh
    te = a.get("te", 0.12) * dh
    if x > L - tl:
        t = (x - (L - tl)) / tl
        bot = bot + ((zc - te / 2) - bot) * t ** 1.5
    if x > L - tl * 0.6:
        t = (x - (L - tl * 0.6)) / (tl * 0.6)
        top = top + ((zc + te / 2) - top) * t ** 2
    if a.get("cabin_drop"):
        x0, frac = a["cabin_drop"]
        if x > x0:
            t = min(1.0, (x - x0) / (L - x0))
            top = top - frac * dh * min(1.0, t * 1.8)
    if a.get("hump"):
        hx, hh = a["hump"]
        if x < hx:
            zh = nz + (h2 + hh - nz) * prof(x / (nl * 1.9), 1.7)
        elif x < hx + 6:
            t = (x - hx) / 6
            zh = h2 + hh * (1 + math.cos(math.pi * t)) / 2
        else:
            zh = -99
        top = max(top, zh)
    return top, bot


def fuselage(a, n=140):
    L = a["L"]
    xs = [L * (i / n) ** 1.0 for i in range(n + 1)]
    xs = sorted(set(xs + [a["nose"] * f for f in (0.02, 0.05, 0.1, 0.2)]))
    top_pts = [(x, half_width(a, x)) for x in xs] + [(x, -half_width(a, x)) for x in reversed(xs)]
    side_pts = [(x, profile(a, x)[0]) for x in xs] + [(x, profile(a, x)[1]) for x in reversed(xs)]
    top = Polygon(top_pts).buffer(0)
    side = Polygon(side_pts).buffer(0)
    return top, side


def mirror(pts):
    return [(x, -y) for x, y in pts]


def surface_top(s, y_root=0.0, total_span=None):
    """Planform of one side of a wing or tailplane, points (x, y)."""
    b = (total_span or s.get("span", 0)) / 2
    shape = s.get("shape", "trap")
    if shape == "ellipse":
        pts = []
        for i in range(0, 31):
            th = math.pi / 2 * i / 30
            y, c = b * math.sin(th), s["cr"] * math.cos(th)
            pts.append((s["x"] + 0.28 * (s["cr"] - c), y))
        back = []
        for i in range(30, -1, -1):
            th = math.pi / 2 * i / 30
            y, c = b * math.sin(th), s["cr"] * math.cos(th)
            back.append((s["x"] + 0.28 * (s["cr"] - c) + c, y))
        return pts + back
    if shape == "custom":
        return [(x, y) for y, x in s["le"]] + [(x, y) for y, x in s["te"]]
    x0, cr, ct, sw = s["x"], s["cr"], s["ct"], math.radians(s["sw"])
    le_tip = x0 + b * math.tan(sw)
    pts = [(x0, y_root)]
    if s.get("centre"):  # straight centre section, then swept outer panel (DC-3)
        yc = s["centre"]
        pts = [(x0, y_root), (x0, yc)]
        le_tip = x0 + (b - yc) * math.tan(sw)
    if s.get("taper_from"):  # constant chord inboard, tapered outboard (Cessna)
        yt = b * s["taper_from"]
        back = x0 + cr
        return [(x0, y_root), (x0, b), (x0 + ct, b), (back, yt), (back, y_root)]
    tip = s.get("tip", "none")
    if tip == "raked":
        yr = b * 0.9
        le_r = x0 + yr * math.tan(sw) if not s.get("centre") else le_tip
        c_r = cr + (ct - cr) * (yr / b)
        pts += [(le_r, yr), (le_r + c_r * 0.95, b)]
        te_tip = le_r + c_r
        te_end = (te_tip + 0.1, yr)
    else:
        pts += [(le_tip, b), (le_tip + ct, b)]
        te_end = None
    te_sw = s.get("te_sw")
    root_te = x0 + cr
    if te_end:
        pts.append(te_end)
    if s.get("kink"):
        yk = b * s["kink"]
        pts.append((root_te, yk))
    elif te_sw is not None:
        pass
    pts.append((root_te, y_root))
    return pts


def le_at(s, y):
    if s.get("shape") == "custom":
        for (y0, x0), (y1, x1) in zip(s["le"], s["le"][1:]):
            if y0 <= y <= y1:
                return x0 + (x1 - x0) * (y - y0) / (y1 - y0)
        return s["le"][-1][1]
    if s.get("centre") and y <= s["centre"]:
        return s["x"]
    if s.get("centre"):
        return s["x"] + (y - s["centre"]) * math.tan(math.radians(s["sw"]))
    if s.get("taper_from"):
        return s["x"]
    return s["x"] + y * math.tan(math.radians(s["sw"]))


def chord_at(s, y, b):
    if s.get("taper_from"):
        yt = b * s["taper_from"]
        return s["cr"] if y <= yt else s["cr"] + (s["ct"] - s["cr"]) * (y - yt) / (b - yt)
    return s["cr"] + (s["ct"] - s["cr"]) * (y / b)


def wing_z(a, w):
    dh = a.get("dh", a["d"])
    if w.get("root_z") is not None:
        return w["root_z"]
    t = max(0.12 * w.get("cr", 1.0), 0.18)
    return {"low": -dh / 2 + 0.2 * t, "mid-low": -dh * 0.25, "mid": 0.0, "high": dh / 2 + 0.3 * t}[w["z"]]


def side_slab(x0, x1, z, t, xt0, xt1, zt, tt):
    """Side view of a lifting surface: hull of its root and tip sections."""
    root = box(x0, z - t / 2, x1, z + t / 2)
    tip = box(xt0, zt - tt / 2, max(xt1, xt0 + 0.05), zt + tt / 2)
    return unary_union([root, tip]).convex_hull


def winglet(kind, xl, ct, z, wh):
    """Side view shape of a wingtip device starting at the tip leading edge xl."""
    if kind in ("winglet",):
        return Polygon([(xl + 0.15 * ct, z), (xl + ct, z), (xl + ct + 0.55 * wh, z + wh),
                        (xl + 0.6 * ct + 0.55 * wh, z + wh)])
    if kind == "blended":
        return Polygon([(xl - 0.2 * ct, z - 0.1), (xl + ct, z - 0.1), (xl + ct + 0.45 * wh, z + wh),
                        (xl + 0.55 * ct + 0.45 * wh, z + wh), (xl + 0.3 * ct, z + 0.35 * wh)])
    if kind == "split":
        up = winglet("blended", xl, ct, z, wh)
        down = Polygon([(xl + 0.2 * ct, z), (xl + ct, z), (xl + 0.95 * ct + 0.35 * wh, z - 0.4 * wh),
                        (xl + 0.7 * ct + 0.35 * wh, z - 0.4 * wh)])
        return unary_union([up, down])
    if kind == "fence":
        return Polygon([(xl - 0.4, z - 0.55 * wh), (xl + 0.4 * ct, z), (xl - 0.2, z + wh), (xl + 0.9 * ct, z + wh * 0.9),
                        (xl + ct, z), (xl + 0.6 * ct, z - 0.5 * wh)]).convex_hull
    return None


def pod_shape(x, c, length, dia):
    """Jet engine nacelle outline along x, centred on c (works for top and side)."""
    r = dia / 2
    return Polygon([(x, c - 0.85 * r), (x + 0.08 * length, c - r), (x + 0.7 * length, c - 0.92 * r),
                    (x + length, c - 0.55 * r), (x + length + 0.06 * length, c - 0.25 * r),
                    (x + length + 0.06 * length, c + 0.25 * r), (x + length, c + 0.55 * r),
                    (x + 0.7 * length, c + 0.92 * r), (x + 0.08 * length, c + r), (x, c + 0.85 * r)])


def nacelle_shape(x, c, length, dia):
    """Propeller nacelle: rounded front with spinner, tapering behind."""
    r = dia / 2
    return Polygon([(x - 0.35 * dia, c), (x - 0.1 * dia, c - 0.45 * r), (x + 0.15 * length, c - r),
                    (x + 0.65 * length, c - r), (x + length, c - 0.35 * r), (x + length, c + 0.35 * r),
                    (x + 0.65 * length, c + r), (x + 0.15 * length, c + r), (x - 0.1 * dia, c + 0.45 * r)])


def build_views(a):
    top_parts, side_parts = [], []
    fus_top, fus_side = fuselage(a)
    top_parts.append(fus_top)
    side_parts.append(fus_side)
    L, d = a["L"], a["d"]
    dh = a.get("dh", d)

    # bumps under the body (gear fairings, cargo pods) and canopies on top
    if a.get("bump") and a["bump"][2] > 0:
        x0, x1, h = a["bump"]
        pts = []
        for i in range(31):
            t = i / 30
            x = x0 + (x1 - x0) * t
            pts.append((x, profile(a, x)[1] + 0.3 - (h + 0.3) * math.sin(math.pi * t) ** 0.5))
        pts += [(x1, 0), (x0, 0)]
        side_parts.append(Polygon(pts).buffer(0))
    if a.get("sponson"):
        x0, x1, w = a["sponson"]
        pts = []
        for i in range(31):
            t = i / 30
            x = x0 + (x1 - x0) * t
            pts.append((x, d / 2 - 0.2 + (w + 0.2) * math.sin(math.pi * t) ** 0.5))
        pts += [(x1, 0), (x0, 0)]
        top_parts += [Polygon(pts).buffer(0), Polygon(mirror(pts)).buffer(0)]
    if a.get("canopy"):
        x0, x1, h = a["canopy"]
        pts = []
        for i in range(31):
            t = i / 30
            x = x0 + (x1 - x0) * t
            pts.append((x, profile(a, x)[0] - 0.2 + (h + 0.2) * math.sin(math.pi * t ** 0.8) ** 0.6))
        pts += [(x1, 0), (x0, 0)]
        side_parts.append(Polygon(pts).buffer(0))
    if a.get("intakes"):
        x0, x1, w = a["intakes"]
        for sgn in (1, -1):
            pts = [(x0, sgn * (d / 2 - 0.1)), (x0 + 0.3, sgn * (d / 2 + w)), (x1, sgn * (d / 2 + w * 0.7)),
                   (x1 + 1.5, sgn * (d / 2 - 0.1))]
            top_parts.append(Polygon(pts).buffer(0))
    if a.get("lex"):
        pts = [(x, y) for x, y in a["lex"]]
        x_start = pts[0][0]
        poly = pts + [(pts[-1][0] + 1.0, 0.5), (x_start, 0.5)]
        top_parts += [Polygon(poly).buffer(0), Polygon(mirror(poly)).buffer(0)]

    # wing
    w = dict(a["wing"])
    if w.get("shape") != "custom":
        w["span"] = a["S"]
    b = a["S"] / 2
    wpts = surface_top(w)
    top_parts += [Polygon(wpts).buffer(0), Polygon(mirror(wpts)).buffer(0)]
    zr = wing_z(a, w)
    dih = math.tan(math.radians(w.get("dih", 0)))
    if w.get("shape") == "custom":
        xs_root = [p[1] for p in w["le"][:1]] + [w["te"][-1][1]]
        side_parts.append(side_slab(w["le"][0][1], w["te"][-1][1], zr, w.get("thick", 1.0),
                                    w["le"][-1][1], w["te"][0][1], zr, 0.3))
        b_tip_le, ct = w["le"][-1][1], w["te"][0][1] - w["le"][-1][1]
    else:
        cr, ct = w["cr"], w["ct"]
        tip_le = le_at(w, b)
        tip_c = max(ct, 0.15)
        if w.get("tip") == "raked":
            tip_le = le_at(w, b * 0.9) + 0.4 * chord_at(w, b * 0.9, b)
            tip_c = chord_at(w, b * 0.9, b) * 0.6
        zt = zr + (b - d / 2) * dih
        side_parts.append(side_slab(w["x"], w["x"] + cr, zr, max(0.12 * cr, 0.18), tip_le, tip_le + tip_c, zt,
                                    max(0.1 * max(ct, 0.6), 0.12)))
        wl = winglet(w.get("tip", "none"), le_at(w, b), max(ct, 0.4), zt, w.get("wh", 1.0))
        if wl is not None:
            side_parts.append(wl)
        if w.get("tip") == "rail":  # wingtip missile rail (Super Hornet)
            top_parts += [box(tip_le - 1.2, b - 0.1, tip_le + 2.4, b + 0.18),
                          box(tip_le - 1.2, -b - 0.18, tip_le + 2.4, -b + 0.1)]
        if w.get("strut"):
            ys = b * w["strut"]
            xs = le_at(w, ys) + 0.35 * chord_at(w, ys, b)
            zs = zr + (ys - d / 2) * dih - 0.1
            xb = w["x"] + 0.55 * cr
            side_parts.append(Polygon([(xb - 0.08, -dh / 2 + 0.25), (xb + 0.1, -dh / 2 + 0.25),
                                       (xs + 0.1, zs), (xs - 0.08, zs)]))

    # tailplane
    ht = a.get("ht")
    vt = a["vt"]
    fin_root_z = profile(a, vt["x"] + vt["cr"] / 2)[0] - 0.25
    if ht:
        hpts = surface_top(ht)
        top_parts += [Polygon(hpts).buffer(0), Polygon(mirror(hpts)).buffer(0)]
        if ht.get("z") == "T":
            hz = fin_root_z + vt["h"] - 0.15
        elif ht.get("z") == "mid":
            hz = 0.0
        else:
            hz = profile(a, ht["x"] + ht["cr"] / 2)
            hz = hz[1] + 0.55 * (hz[0] - hz[1])
        hb = ht["span"] / 2
        hdih = math.tan(math.radians(ht.get("dih", 0)))
        tip_le = le_at(ht, hb)
        side_parts.append(side_slab(ht["x"], ht["x"] + ht["cr"], hz, max(0.1 * ht["cr"], 0.15),
                                    tip_le, tip_le + max(ht["ct"], 0.2), hz + hb * hdih, 0.12))

    # fin(s)
    sw = math.tan(math.radians(vt["sw"]))
    cant = math.radians(vt.get("cant", 0))
    hv = vt["h"] * math.cos(cant)
    xf = vt["x"]
    if vt.get("round"):
        pts = [(xf, fin_root_z)]
        for i in range(21):
            th = math.pi / 2 * i / 20
            pts.append((xf + vt["cr"] * 0.35 * (1 - math.cos(th)) + hv * sw * math.sin(th) * 0.6,
                        fin_root_z + hv * math.sin(th)))
        pts += [(xf + vt["cr"] * 0.55 + hv * sw * 0.6, fin_root_z + hv * 0.98), (xf + vt["cr"], fin_root_z)]
        fin = Polygon(pts).convex_hull
    else:
        fin = Polygon([(xf, fin_root_z), (xf + hv * sw, fin_root_z + hv),
                       (xf + hv * sw + vt["ct"], fin_root_z + hv), (xf + vt["cr"], fin_root_z)])
    side_parts.append(fin)
    if vt.get("dorsal"):
        xd = vt["dorsal"]
        side_parts.append(Polygon([(xd, profile(a, xd)[0] - 0.05),
                                   (xf + 0.3 * hv * sw, fin_root_z + 0.3 * hv),
                                   (xf + 0.6 * vt["cr"], fin_root_z)]).buffer(0))
    if vt.get("twin"):
        y0 = vt["twin"]
        for sgn in (1, -1):
            yt = y0 + vt["h"] * math.sin(cant)
            top_parts.append(Polygon([(xf, sgn * y0), (xf + vt["cr"], sgn * y0),
                                      (xf + hv * sw + vt["ct"], sgn * yt), (xf + hv * sw, sgn * yt)]).buffer(0.08))
    else:
        top_parts.append(box(xf + 0.2 * vt["cr"], -0.12, min(L - 0.2, xf + vt["cr"]), 0.12))

    # extras
    if a.get("radar"):
        x0, x1, h, ped = a["radar"]
        zt = profile(a, (x0 + x1) / 2)[0]
        side_parts += [box(x0, zt + ped, x1, zt + ped + h),
                       box(x0 + 0.3 * (x1 - x0), zt - 0.2, x0 + 0.55 * (x1 - x0), zt + ped + 0.1)]
        top_parts.append(box(x0, -0.5, x1, 0.5))
    if a.get("ventral"):
        xv = L - a["tl"] * 0.6
        zb = profile(a, xv)[1]
        side_parts.append(Polygon([(xv - 0.6, zb + 0.2), (xv + 1.8, zb + 0.4), (xv + 2.2, zb - 1.0), (xv + 1.2, zb - 1.0)]))
    if a.get("boom"):
        xb = L - a["tl"] * 0.75
        zb = profile(a, xb)[1]
        ln, ang = 15.0, math.radians(28)
        x2, z2 = xb + ln * math.cos(ang), zb - ln * math.sin(ang)
        side_parts.append(Polygon([(xb - 1.5, zb + 0.4), (xb + 1.5, zb + 0.4), (x2 + 0.2, z2 + 0.25), (x2, z2 - 0.25)]))
        top_parts.append(box(xb, -0.3, xb + ln * math.cos(ang), 0.3))

    # engines
    for e in a["eng"]:
        k = e["kind"]
        if k in ("pod", "store"):
            y = e["y"]
            xl = le_at(w, y)
            x = xl - e["fwd"]
            wz_y = zr + (y - d / 2) * dih
            zc = wz_y - 0.5 * e["dia"] - 0.25 * e["dia"]
            if k == "store":
                zc = wz_y - 0.65 * e["dia"]
            for sgn in (1, -1):
                top_parts.append(pod_shape(x, sgn * y, e["len"], e["dia"]))
            side_parts.append(pod_shape(x, zc, e["len"], e["dia"]))
            if k == "pod":
                c = chord_at(w, y, b)
                side_parts.append(Polygon([(x + 0.3 * e["len"], zc + 0.3 * e["dia"]), (x + 0.95 * e["len"], zc + 0.3 * e["dia"]),
                                           (xl + 0.55 * c, wz_y), (xl + 0.05 * c, wz_y)]).convex_hull)
                for sgn in (1, -1):
                    top_parts.append(box(x + 0.4 * e["len"], sgn * y - 0.15, xl + 0.4 * c, sgn * y + 0.15))
        elif k == "rear":
            y = d / 2 + e["dia"] / 2 + 0.2
            for sgn in (1, -1):
                top_parts.append(pod_shape(e["x"], sgn * y, e["len"], e["dia"]))
                top_parts.append(box(e["x"] + 0.35 * e["len"], min(sgn * y, 0), e["x"] + 0.8 * e["len"], max(sgn * y, 0)))
            side_parts.append(pod_shape(e["x"], e["z"], e["len"], e["dia"]))
        elif k == "prop":
            y = e["y"]
            xl = le_at(w, y)
            x = xl - e["fwd"]
            wz_y = zr + (y - d / 2) * dih
            zc = wz_y - 0.3 * e["dia"] if w["z"] == "high" else wz_y + 0.15 * e["dia"]
            for sgn in (1, -1):
                top_parts.append(nacelle_shape(x, sgn * y, e["len"], e["dia"]))
                top_parts.append(box(x - 0.45 * e["dia"], sgn * y - e["prop"] / 2, x - 0.3 * e["dia"], sgn * y + e["prop"] / 2))
            side_parts.append(nacelle_shape(x, zc, e["len"], e["dia"]))
            side_parts.append(box(x - 0.45 * e["dia"], zc - e["prop"] / 2, x - 0.3 * e["dia"], zc + e["prop"] / 2))
        elif k == "nose":
            nzc = a.get("nz", -0.15) * dh / 2
            p = e["prop"]
            top_parts.append(Polygon([(-0.45, 0), (0.05, -0.22), (0.3, 0), (0.05, 0.22)]))
            top_parts.append(box(-0.22, -p / 2, -0.1, p / 2))
            side_parts.append(Polygon([(-0.45, nzc), (0.05, nzc - 0.22), (0.3, nzc), (0.05, nzc + 0.22)]))
            side_parts.append(box(-0.22, nzc - p / 2, -0.1, nzc + p / 2))
        elif k == "box":
            for sgn in (1, -1):
                ya, yb = sorted((sgn * e["y0"], sgn * e["y1"]))
                top_parts.append(Polygon([(e["x0"], ya + 0.2), (e["x0"] + 1.5, ya), (e["x1"], ya),
                                          (e["x1"], yb), (e["x0"] + 1.5, yb), (e["x0"], yb - 0.2)]))
            zt = zr - 0.6
            side_parts.append(Polygon([(e["x0"], zt), (e["x0"] + 3.0, zt - e["h"]), (e["x1"], zt - e["h"]),
                                       (e["x1"], zt + 0.6), (e["x0"], zt + 0.6)]))

    top = unary_union([p.buffer(0) for p in top_parts])
    side = unary_union([p.buffer(0) for p in side_parts])
    return top, side


# ---------------------------------------------------------------- SVG

def path_d(geom, tx, ty, s, flip):
    def ring(coords):
        pts = []
        for x, y in coords:
            X = tx + x * s
            Y = ty + (-y if flip else y) * s
            pts.append(f"{X:.1f} {Y:.1f}")
        return "M" + "L".join(pts) + "Z"
    polys = getattr(geom, "geoms", [geom])
    out = []
    for p in polys:
        p = p.simplify(0.02)
        out.append(ring(p.exterior.coords))
        for r in p.interiors:
            out.append(ring(r.coords))
    return "".join(out)


def nice_bar(span_m, scale):
    for m in (1, 2, 5, 10, 20, 50):
        if m * scale >= 110:
            return m
    return 50


def svg_for(a, top, side):
    tb, sb = top.bounds, side.bounds
    width_m = max(tb[2], sb[2]) - min(tb[0], sb[0])
    top_h, side_h = tb[3] - tb[1], sb[3] - sb[1]
    gap_px, label_px, margin = 90, 40, 50
    s = min((W - 2 * margin) / width_m, (H - 2 * margin - gap_px - label_px) / (top_h + side_h))
    x0m = min(tb[0], sb[0])
    used_h = (top_h + side_h) * s + gap_px + label_px
    oy = (H - used_h) / 2 + label_px
    ox = (W - width_m * s) / 2 - x0m * s
    top_ty = oy - tb[1] * s
    side_ty = oy + top_h * s + gap_px + sb[3] * s
    bar = nice_bar(width_m, s)
    bx, by = W - margin - bar * s, H - 26
    lab_top_y = oy - 14
    lab_side_y = oy + top_h * s + gap_px - 14
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">'
            f'<rect width="{W}" height="{H}" fill="{BG}"/>'
            f'<g fill="{INK}" fill-rule="evenodd">'
            f'<path d="{path_d(top, ox, top_ty, s, False)}"/>'
            f'<path d="{path_d(side, ox, side_ty, s, True)}"/></g>'
            f'<g font-family="Helvetica, Arial, sans-serif" font-size="22" fill="{LABEL}">'
            f'<text x="{margin}" y="{lab_top_y:.0f}">From above</text>'
            f'<text x="{margin}" y="{lab_side_y:.0f}">From the side</text>'
            f'<text x="{bx + bar * s / 2:.0f}" y="{by - 12:.0f}" text-anchor="middle">{bar} m</text></g>'
            f'<rect x="{bx:.1f}" y="{by:.0f}" width="{bar * s:.1f}" height="5" fill="{LABEL}"/>'
            f'</svg>')


# ---------------------------------------------------------------- deck

def card(a):
    return {
        "id": f"silhouette-{a['slug']}",
        "name": a["name"],
        "subtitle": f"{a['maker']} · {a['role']}",
        "badge": a["badge"],
        "description": f"{a['desc']} Length {a['L']:g} m, wingspan {a['S']:g} m.",
        "keyFeatures": a["look"],
        "sourceUrl": "https://en.wikipedia.org/w/index.php?search=" + a["name"].replace(" ", "+"),
        "imageUrl": IMG_URL.format(a["slug"]),
        "imageCredit": "Silhouette drawn for FieldGuide from published dimensions",
        "imageLicense": "MIT",
        "noAutoImage": True,
    }


def main():
    os.makedirs(IMG_DIR, exist_ok=True)
    cards = []
    for a in AIRCRAFT:
        top, side = build_views(a)
        with open(os.path.join(IMG_DIR, a["slug"] + ".svg"), "w", encoding="utf-8") as f:
            f.write(svg_for(a, top, side))
        cards.append(card(a))
    deck = {
        "id": "deck-aircraft-silhouettes",
        "title": "Aircraft Silhouettes",
        "category": "Aircraft",
        "icon": "🛫",
        "color": "#334155",
        "region": "Australian skies",
        "description": "Learn to tell aircraft apart by shape alone: airliners and regional aircraft over Melbourne, "
                       "light aircraft, RAAF types and a few classics. Each card shows the aircraft from above and "
                       "from the side, drawn to scale.",
        "attribution": "Silhouettes drawn for FieldGuide by tools/build_silhouettes.py from published dimensions "
                       "(simplified shapes, parts to scale). Text written for FieldGuide.",
        "cards": cards,
    }
    with open(os.path.join(PACKS, "deck-aircraft-silhouettes.json"), "w", encoding="utf-8") as f:
        json.dump(deck, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(len(cards), "silhouettes written")


if __name__ == "__main__":
    main()
