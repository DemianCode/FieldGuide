"""SVG drawings for the everyday decks: waves and rips, beach flags, fire danger dials, warning levels.

Every drawing is original, simplified and not to scale. None of them carries a label, because
Quiz mode shows the picture and asks for the name.
"""
import math
import random

W, H = 1200, 900
SKY, SEA, DEEP, SAND, WET, FOAM = "#dbeafe", "#38a3c7", "#0b5677", "#ecd9a8", "#d2b67c", "#ffffff"
RED, YELLOW, INK = "#d32027", "#ffd21f", "#1e293b"


def svg(body, bg=SKY):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">'
            f'<rect width="{W}" height="{H}" fill="{bg}"/>{body}</svg>')


def path(d, fill="none", stroke=None, width=0, extra=""):
    s = f' stroke="{stroke}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"' if stroke else ""
    return f'<path d="{d}" fill="{fill}"{s} {extra}/>'


def puffs(points, r, seed=1, fill=FOAM):
    """A cluster of foam circles around each (x, y) point."""
    rnd = random.Random(seed)
    out = []
    for x, y in points:
        for _ in range(4):
            out.append(f'<circle cx="{x + rnd.uniform(-r, r):.0f}" cy="{y + rnd.uniform(-r, r) * .6:.0f}" '
                       f'r="{r * rnd.uniform(.4, .8):.0f}" fill="{fill}"/>')
    return "".join(out)


def arrow(x1, y1, x2, y2, color=FOAM, width=12):
    a = math.atan2(y2 - y1, x2 - x1)
    pts = " ".join(f"{x2 + 34 * math.cos(a + t):.0f},{y2 + 34 * math.sin(a + t):.0f}" for t in (0, 2.4, -2.4))
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{width}" '
            f'stroke-linecap="round"/><polygon points="{pts}" fill="{color}"/>')


# --- waves from the side: the sea is on the left, the shore on the right ---

def seabed(d):
    return path(d + f" L{W} {H} L0 {H} Z", SAND)


def spilling():
    sea = path(f"M0 470 C180 470 260 450 380 390 C450 350 520 318 570 318 C640 350 760 470 880 520 "
               f"C1000 545 1100 575 {W} 600 L{W} {H} L0 {H} Z", SEA)
    foam = puffs([(575 + i * 32, 325 + i * 22) for i in range(8)], 24, 2)
    return svg(sea + seabed("M0 800 C400 770 800 690 1200 602") + foam)


def plunging():
    sea = path(f"M0 480 C160 480 260 440 360 330 C430 250 530 200 640 210 C760 222 830 300 838 420 "
               f"C800 340 730 300 660 312 C580 330 560 420 590 500 C620 570 700 600 800 600 "
               f"C950 600 1080 600 {W} 612 L{W} {H} L0 {H} Z", SEA)
    lip = path("M480 238 C560 200 640 200 700 222 C790 255 832 330 838 420", stroke=FOAM, width=20)
    bank = seabed("M0 860 C260 850 420 830 520 700 C600 650 900 668 1200 615")
    return svg(sea + bank + lip + puffs([(842, 440), (850, 500), (860, 560), (900, 590), (800, 590)], 28, 3))


def surging():
    sea = path(f"M0 430 C200 430 330 400 480 370 C620 345 740 330 850 300 L900 {H} L0 {H} Z", SEA)
    rock = path(f"M{W} 170 L1080 190 L1010 250 L930 262 L850 330 L820 470 L760 560 L735 720 L690 {H} L{W} {H} Z",
                "#57534e")
    cracks = path("M1080 190 L1050 330 L1090 460 M930 262 L920 420 L860 560 M1000 520 L960 700", stroke="#44403c", width=7)
    wet = path("M930 262 L850 330 L820 470", stroke="#292524", width=16)
    arrows = arrow(560, 470, 720, 420) + arrow(690, 590, 530, 640)
    return svg(sea + rock + cracks + wet + arrows)


def shoredump():
    sea = path(f"M0 440 C260 440 420 420 540 330 C620 270 720 262 790 310 C850 355 866 430 862 500 "
               f"C830 430 780 400 730 412 C680 430 670 500 700 570 L760 640 L700 {H} L0 {H} Z", SEA)
    beach = path(f"M420 {H} C560 850 660 720 760 610 C860 520 1000 420 {W} 380 L{W} {H} Z", SAND)
    wet = path("M700 678 C780 590 850 530 930 480", stroke=WET, width=18)
    lip = path("M600 292 C700 250 790 290 830 360 C858 410 864 450 862 500", stroke=FOAM, width=18)
    return svg(sea + beach + wet + lip + puffs([(866, 510), (880, 535), (840, 545)], 24, 4))


def backwash():
    sea = path(f"M0 470 C140 470 250 430 340 400 C420 380 470 440 520 440 C560 430 590 330 620 318 "
               f"C650 330 670 440 720 500 L700 {H} L0 {H} Z", SEA)
    beach = path(f"M330 {H} C520 800 640 640 760 540 C880 460 1030 380 {W} 340 L{W} {H} Z", SAND)
    sheet = path("M700 590 C790 505 900 440 1040 390", stroke=SEA, width=26)
    return svg(sea + beach + sheet + puffs([(618, 312), (606, 300), (636, 322)], 20, 5)
               + arrow(1010, 345, 830, 440, DEEP) + arrow(330, 330, 480, 350, DEEP))


def closeout():
    face = path(f"M0 330 L{W} 330 L{W} 640 L0 640 Z", "#2b8fb3")
    sea = path(f"M0 300 L{W} 300 L{W} {H} L0 {H} Z", SEA)
    curl = path("M0 300 C200 270 1000 270 1200 300 L1200 400 " + " ".join(
        f"Q{1150 - i * 100} {470 + (i % 2) * 40} {1100 - i * 100} 400" for i in range(12)) + " Z", FOAM)
    foam = puffs([(i * 62, 640) for i in range(21)], 46, 6)
    return svg(sea + face + curl + foam)


def wave_set():
    sea = path(f"M0 260 L{W} 260 L{W} 760 L0 760 Z", DEEP)
    out = [sea]
    for y, t, c in ((285, 20, "#12688c"), (335, 36, "#1b7ba1"), (410, 58, "#2b8fb3"), (515, 86, "#38a3c7")):
        out.append(path(f"M0 {y + t} C300 {y - t * .5:.0f} 900 {y - t * .5:.0f} {W} {y + t} L{W} {y + t * 1.7:.0f} L0 {y + t * 1.7:.0f} Z", c))
        out.append(path(f"M60 {y + t * .72:.0f} C330 {y - t * .42:.0f} 870 {y - t * .42:.0f} 1140 {y + t * .72:.0f}", stroke=FOAM, width=max(3, t // 9)))
    out.append(path(f"M0 700 L{W} 700 L{W} 770 L0 770 Z", "#7cc4dc"))
    out.append(path(f"M0 750 C300 735 800 775 {W} 750 L{W} {H} L0 {H} Z", SAND))
    return svg("".join(out))


# --- beaches from above: open sea at the top, sand at the bottom ---

def beach_base(shallow="#7cc4dc"):
    return (f'<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{DEEP}"/>'
            f'<stop offset="1" stop-color="{SEA}"/></linearGradient></defs>'
            f'<rect width="{W}" height="700" fill="url(#g)"/>'
            f'<rect y="560" width="{W}" height="160" fill="{shallow}"/>'
            + path(f"M0 700 C300 680 500 720 760 700 C950 688 1050 712 {W} 700 L{W} {H} L0 {H} Z", SAND)
            + path(f"M0 700 C300 680 500 720 760 700 C950 688 1050 712 {W} 700", stroke=WET, width=16))


def breakers(x0, x1, ys, seed=7, r=20):
    out = []
    for n, y in enumerate(ys):
        pts = [(x, y + 8 * math.sin(x / 60 + n)) for x in range(int(x0), int(x1) + 1, 34)]
        out.append(puffs(pts, r, seed + n))
    return "".join(out)


def bank(x, y, rx, ry, fill="#9bd3dd"):
    return f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="{fill}"/>'


def channelrip():
    gap = path("M470 690 C520 640 540 560 545 440 C548 330 500 230 440 170 L760 170 C700 230 655 330 655 440 "
               "C660 560 690 640 740 690 Z", "#0d6286")
    return svg(beach_base() + bank(230, 470, 290, 150) + bank(970, 470, 290, 150) + gap
               + breakers(20, 480, (370, 450, 530, 610)) + breakers(720, 1180, (370, 450, 530, 610), 20)
               + arrow(600, 640, 600, 470) + arrow(600, 400, 600, 240))


def headlandrip():
    rock = path(f"M0 {H} L0 150 L90 130 L190 200 L215 330 L290 430 L300 560 L360 660 L350 760 L250 {H} Z", "#57534e")
    tex = path("M60 220 L130 360 L90 520 L190 640 M180 420 L230 560 L170 740", stroke="#44403c", width=9)
    lane = path("M370 700 C330 600 330 500 300 400 C270 300 260 220 300 130 L480 130 C440 230 460 320 490 430 "
                "C510 540 530 630 560 700 Z", "#0d6286")
    return svg(beach_base() + bank(880, 470, 360, 150) + lane + rock + tex
               + breakers(570, 1180, (370, 450, 530, 610)) + arrow(450, 640, 415, 470) + arrow(400, 390, 375, 220))


def flashrip():
    plume = path("M500 700 C540 600 540 500 550 400 C470 400 400 340 420 260 C440 180 540 150 610 160 "
                 "C720 150 800 200 800 280 C800 350 740 400 660 400 C660 500 690 600 730 700 Z", "#c9b27a", extra='opacity="0.9"')
    messy = puffs([(random.Random(i).uniform(20, 1180), random.Random(i + 99).uniform(330, 650)) for i in range(48)], 24, 8)
    core = path("M560 690 C590 600 595 500 600 330 M600 330 C560 260 500 270 480 300 M600 330 C650 260 710 270 730 300",
                stroke="#a98f55", width=14)
    return svg(beach_base() + messy + plume + core)


def feeder():
    trough = path("M80 690 C240 610 500 600 800 610 C860 600 900 540 905 400 L1040 400 C1040 560 1030 660 960 690 "
                  "C700 670 300 700 80 690 Z", "#0d6286")
    return svg(beach_base("#7cc4dc") + bank(430, 440, 420, 110) + trough + breakers(30, 840, (350, 425, 500))
               + breakers(1090, 1190, (350, 425, 500, 575), 30)
               + arrow(200, 650, 390, 645) + arrow(500, 645, 740, 648) + arrow(972, 610, 972, 470))


def sandbank():
    return svg(beach_base("#a9dbe3") + bank(600, 480, 640, 150, "#cfe6cf")
               + breakers(10, 1190, (360, 440, 520, 600), 40, 18))


def beachbreak():
    b = [(190, 420), (560, 510), (960, 400)]
    return svg(beach_base() + "".join(bank(x, y + 20, 170, 85) for x, y in b)
               + "".join(breakers(x - 120, x + 120, (y - 20, y + 45), 50 + x) for x, y in b))


def pointbreak():
    land = path(f"M0 {H} L0 250 C140 200 330 230 420 330 C480 420 560 520 760 600 C950 660 1100 690 {W} 700 L{W} {H} Z", "#7d9a5b")
    edge = path("M0 250 C140 200 330 230 420 330 C480 420 560 520 760 600 C950 660 1100 690 1200 700", stroke="#57534e", width=44)
    lines = "".join(path(f"M{470 + i * 150} {300 + i * 82} C{620 + i * 140} {210 + i * 82} {800 + i * 110} {170 + i * 85} {W} {150 + i * 92}",
                         stroke="#8fd0e3", width=9) for i in range(4))
    foam = "".join(puffs([(470 + i * 150 + k * 32, 300 + i * 82 - k * 18) for k in range(5)], 18, 60 + i) for i in range(4))
    return svg(f'<rect width="{W}" height="{H}" fill="#1b7ba1"/>' + lines + land + edge + foam)


def reefbreak():
    reef = path("M330 330 C380 250 520 270 620 250 C760 230 880 280 890 360 C900 440 780 470 640 455 C500 470 330 440 330 330 Z", "#6b5b3e")
    dots = "".join(f'<circle cx="{400 + (i * 97) % 440}" cy="{310 + (i * 53) % 110}" r="{10 + i % 3 * 5}" fill="#8a7550"/>' for i in range(16))
    return svg(beach_base() + reef + dots + breakers(350, 880, (262, 300), 70, 22))


def help_signal():
    sea = path(f"M0 420 L{W} 420 L{W} {H} L0 {H} Z", SEA)
    waves = "".join(path(f"M{x} {y} q40 -22 80 0 q40 22 80 0", stroke="#8fd0e3", width=8)
                    for x, y in ((80, 520), (850, 500), (180, 760), (900, 740), (60, 640), (960, 620)))
    skin = "#a56a43"
    arm = path("M690 560 C715 470 712 380 705 270", stroke=skin, width=52)
    hand = f'<ellipse cx="703" cy="232" rx="32" ry="42" fill="{skin}"/>'
    body = path("M480 640 C500 570 560 545 610 548 C670 545 720 560 735 640 Z", "#1d4ed8")
    head = f'<circle cx="600" cy="480" r="72" fill="{skin}"/>' + path("M528 474 C530 390 670 390 672 474 C640 440 560 440 528 474 Z", "#292524")
    face = '<circle cx="576" cy="486" r="7" fill="#1e293b"/><circle cx="624" cy="486" r="7" fill="#1e293b"/><ellipse cx="600" cy="518" rx="14" ry="11" fill="#1e293b"/>'
    water = path(f"M330 620 q55 -34 110 0 q55 34 110 0 q55 -34 110 0 q55 34 110 0 q55 -34 110 0 L880 700 L330 700 Z", SEA) \
        + path("M330 620 q55 -34 110 0 q55 34 110 0 q55 -34 110 0 q55 34 110 0 q55 -34 110 0", stroke="#d6f0f8", width=12)
    return svg(sea + waves + arm + hand + body + head + face + water)


# --- flags, dials and triangles ---

def flag(cells):
    """cells: list of (x, y, w, h, colour) as fractions of the flag."""
    x0, y0, w, h = 330, 150, 640, 420
    body = "".join(f'<rect x="{x0 + a * w:.0f}" y="{y0 + b * h:.0f}" width="{c * w:.0f}" height="{d * h:.0f}" fill="{col}"/>'
                   for a, b, c, d, col in cells)
    return svg(path(f"M0 640 L{W} 640 L{W} 760 L0 760 Z", SEA) + path(f"M0 740 C400 710 800 770 {W} 735 L{W} {H} L0 {H} Z", SAND)
               + f'<rect x="306" y="120" width="24" height="700" rx="8" fill="#64748b"/>' + body
               + f'<rect x="{x0}" y="{y0}" width="{w}" height="{h}" fill="none" stroke="{INK}" stroke-width="4"/>')


def quartered(a, b):
    return flag([(0, 0, .5, .5, a), (.5, 0, .5, .5, b), (0, .5, .5, .5, b), (.5, .5, .5, .5, a)])


def dial(level):
    """Fire danger dial with four equal wedges. level is 0 to 3."""
    cx, cy, r = 600, 640, 460
    cols = ["#5fb246", "#fdd835", "#f57c1f", "#8e1b1f"]

    def pt(deg, rad):
        return cx - rad * math.cos(math.radians(deg)), cy - rad * math.sin(math.radians(deg))
    out = [f'<rect x="90" y="120" width="1020" height="640" rx="36" fill="#ffffff" stroke="{INK}" stroke-width="8"/>']
    for i, c in enumerate(cols):
        (x1, y1), (x2, y2) = pt(i * 45, r), pt(i * 45 + 45, r)
        out.append(path(f"M{cx} {cy} L{x1:.1f} {y1:.1f} A{r} {r} 0 0 1 {x2:.1f} {y2:.1f} Z", c, "#ffffff", 8))
    (tx, ty), (ax, ay), (bx, by) = pt(level * 45 + 22.5, r - 50), pt(level * 45 + 112.5, 22), pt(level * 45 - 67.5, 22)
    out.append(f'<polygon points="{tx:.1f},{ty:.1f} {ax:.1f},{ay:.1f} {bx:.1f},{by:.1f}" fill="{INK}" stroke="#ffffff" stroke-width="5"/>')
    out.append(f'<circle cx="{cx}" cy="{cy}" r="46" fill="{INK}"/>')
    out.append(f'<rect x="230" y="764" width="30" height="136" fill="#64748b"/><rect x="940" y="764" width="30" height="136" fill="#64748b"/>')
    return svg("".join(out), "#e2e8f0")


def triangle(colour):
    return svg(path("M600 150 L980 760 L220 760 Z", colour, INK, 34)
               + f'<rect x="572" y="360" width="56" height="210" rx="26" fill="{INK}"/><circle cx="600" cy="650" r="36" fill="{INK}"/>',
               "#f1f5f9")


DRAWINGS = {
    "spilling": spilling, "plunging": plunging, "surging": surging, "shoredump": shoredump, "backwash": backwash,
    "closeout": closeout, "set": wave_set, "beachbreak": beachbreak, "pointbreak": pointbreak, "reefbreak": reefbreak,
    "channelrip": channelrip, "headlandrip": headlandrip, "flashrip": flashrip, "feeder": feeder, "sandbank": sandbank,
    "help": help_signal,
    "flagry": lambda: flag([(0, 0, 1, .5, RED), (0, .5, 1, .5, YELLOW)]),
    "flagred": lambda: flag([(0, 0, 1, 1, RED)]),
    "flagyellow": lambda: flag([(0, 0, 1, 1, YELLOW)]),
    "flagrw": lambda: quartered(RED, "#ffffff"),
    "flagbw": lambda: quartered("#111111", "#ffffff"),
    "fire1": lambda: dial(0), "fire2": lambda: dial(1), "fire3": lambda: dial(2), "fire4": lambda: dial(3),
    "warn1": lambda: triangle("#fdd835"), "warn2": lambda: triangle("#f57c1f"), "warn3": lambda: triangle(RED),
}
