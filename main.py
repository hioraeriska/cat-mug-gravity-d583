"""Gravity did it: a calm tabby, paw still resting on the toppled mug.

Pure standard library. Draws one deterministic 1024x1024 PNG scene with
scanline shapes (ellipses, polygons, thick strokes, a tiny bitmap font)
and writes it to the output directory as entry.png.
"""
import math
import os
import struct
import zlib

W = H = 1024
px = bytearray(W * H * 3)


def blend(x, y, color, a=1.0):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        if a >= 1.0:
            px[i], px[i + 1], px[i + 2] = color
        elif a > 0.0:
            px[i] = int(px[i] * (1 - a) + color[0] * a)
            px[i + 1] = int(px[i + 1] * (1 - a) + color[1] * a)
            px[i + 2] = int(px[i + 2] * (1 - a) + color[2] * a)


def span(y, x0, x1, color, a=1.0):
    if y < 0 or y >= H:
        return
    x0 = max(0, int(x0)); x1 = min(W - 1, int(x1))
    if x1 < x0:
        return
    if a >= 1.0:
        row = bytes(color) * (x1 - x0 + 1)
        i = (y * W + x0) * 3
        px[i:i + len(row)] = row
    else:
        for x in range(x0, x1 + 1):
            blend(x, y, color, a)


def rect(x0, y0, x1, y1, color, a=1.0):
    for y in range(int(y0), int(y1) + 1):
        span(y, x0, x1, color, a)


def vgrad(x0, y0, x1, y1, top, bottom):
    n = max(1, int(y1) - int(y0))
    for y in range(int(y0), int(y1) + 1):
        t = (y - y0) / n
        span(y, x0, x1, tuple(int(top[c] + (bottom[c] - top[c]) * t) for c in range(3)))


def ellipse(cx, cy, rx, ry, color, a=1.0, y0=None, y1=None):
    lo = int(cy - ry) if y0 is None else max(int(cy - ry), int(y0))
    hi = int(cy + ry) if y1 is None else min(int(cy + ry), int(y1))
    for y in range(lo, hi + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        span(y, cx - dx, cx + dx, color, a)


def ring(cx, cy, rx, ry, thick, color, a=1.0, ang0=0.0, ang1=360.0):
    steps = max(24, int(max(rx, ry) * 2.2))
    for s in range(steps + 1):
        ang = math.radians(ang0 + (ang1 - ang0) * s / steps)
        x = cx + rx * math.cos(ang); y = cy + ry * math.sin(ang)
        ellipse(x, y, thick, thick, color, a)


def poly(points, color, a=1.0):
    ys = [p[1] for p in points]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        n = len(points)
        for i in range(n):
            x1, y1 = points[i]; x2, y2 = points[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(y, xs[i], xs[i + 1], color, a)


def line(x1, y1, x2, y2, thick, color, a=1.0):
    dist = math.hypot(x2 - x1, y2 - y1)
    steps = max(2, int(dist * 1.6))
    for s in range(steps + 1):
        t = s / steps
        ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, thick, thick, color, a)


def curve(points, thick, color, a=1.0):
    # Catmull-Rom through the points.
    pts = [points[0]] + list(points) + [points[-1]]
    for i in range(len(pts) - 3):
        p0, p1, p2, p3 = pts[i], pts[i + 1], pts[i + 2], pts[i + 3]
        steps = 40
        for s in range(steps + 1):
            t = s / steps; t2 = t * t; t3 = t2 * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t +
                       (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 +
                       (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t +
                       (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 +
                       (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            ellipse(x, y, thick, thick, color, a)


FONT = {
    'N': ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    'O': ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    'T': ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    'M': ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    'E': ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    ' ': ["00000"] * 7,
}


def text(x, y, s, scale, color):
    cx = x
    for ch in s:
        glyph = FONT[ch]
        for r, row in enumerate(glyph):
            for c, bit in enumerate(row):
                if bit == '1':
                    rect(cx + c * scale, y + r * scale,
                         cx + (c + 1) * scale - 2, y + (r + 1) * scale - 2, color)
        cx += 6 * scale


# ---------- palette ----------
CREAM = (250, 238, 214)
WALL_TOP = (246, 214, 160)
WALL_BOT = (233, 184, 126)
TILE = (214, 164, 110)
WOOD = (146, 94, 54)
WOOD_D = (116, 70, 38)
WOOD_L = (172, 118, 72)
FUR = (238, 150, 66)
FUR_D = (205, 112, 40)
FUR_DD = (170, 86, 30)
BELLY = (252, 232, 200)
PINK = (244, 150, 150)
TEAL = (28, 128, 138)
TEAL_D = (18, 96, 106)
COFFEE = (74, 42, 22)
COFFEE_L = (112, 68, 34)
DARK = (46, 30, 20)
WHITE = (255, 252, 246)

# ---------- kitchen backdrop ----------
vgrad(0, 0, W - 1, 640, WALL_TOP, WALL_BOT)
# tile grid on the backsplash
for gx in range(0, W, 128):
    rect(gx, 430, gx + 3, 640, TILE)
for gy in range(430, 641, 70):
    rect(0, gy, W - 1, gy + 3, TILE)
# window with morning light, upper left
rect(56, 52, 330, 372, (255, 246, 214))
vgrad(70, 66, 316, 358, (196, 226, 238), (250, 238, 196))
ellipse(252, 128, 42, 42, (255, 214, 110))
ellipse(150, 300, 120, 46, (168, 204, 150))
ellipse(290, 322, 90, 38, (150, 192, 134))
rect(186, 52, 200, 372, (146, 104, 64))
rect(56, 204, 330, 218, (146, 104, 64))
rect(48, 44, 338, 56, (120, 82, 48))
rect(48, 368, 338, 384, (120, 82, 48))
# light shaft
poly([(90, 380), (330, 380), (640, 700), (300, 700)], (255, 244, 200), 0.20)
# shelf with jars, upper right
rect(620, 210, 992, 228, WOOD_D)
rect(620, 228, 992, 236, WOOD)
for jx, jw, jh, jc in [(648, 62, 96, (206, 84, 64)), (728, 52, 76, (240, 196, 92)),
                       (798, 68, 110, (104, 158, 120)), (884, 54, 84, (238, 226, 200))]:
    rect(jx, 210 - jh, jx + jw, 210, jc)
    rect(jx - 3, 210 - jh - 14, jx + jw + 3, 210 - jh, WOOD_D)
    rect(jx + 8, 210 - jh + 12, jx + 16, 202, WHITE, 0.35)
# hanging pans
for hx, hr in [(560, 52), (968, 44)]:
    line(hx, 40, hx, 96, 4, DARK)
    ellipse(hx, 96 + hr, hr, hr, (96, 100, 108))
    ellipse(hx, 96 + hr, hr - 12, hr - 12, (128, 134, 142))
    ellipse(hx - hr // 3, 96 + hr - hr // 3, 12, 8, WHITE, 0.5)
# wall clock
ellipse(470, 120, 58, 58, WOOD_D)
ellipse(470, 120, 48, 48, CREAM)
line(470, 120, 470, 86, 5, DARK)
line(470, 120, 498, 132, 5, DARK)
ellipse(470, 120, 6, 6, (206, 84, 64))

# ---------- table ----------
vgrad(0, 640, W - 1, H - 1, WOOD_L, WOOD)
for gy in (716, 800, 888, 964):
    rect(0, gy, W - 1, gy + 5, WOOD_D)
for gx, gy, gl in [(80, 680, 260), (520, 676, 300), (180, 762, 340), (700, 758, 240),
                   (60, 848, 300), (560, 844, 360), (240, 928, 320), (760, 924, 200)]:
    line(gx, gy, gx + gl, gy + 6, 3, WOOD_D, 0.45)
rect(0, 640, W - 1, 652, (190, 138, 88))

# soft shadows under the actors
ellipse(400, 936, 300, 52, (90, 54, 28), 0.45)
ellipse(800, 920, 210, 44, (90, 54, 28), 0.45)

# ---------- coffee spill (under mug, over table) ----------
ellipse(806, 908, 196, 52, COFFEE)
ellipse(700, 886, 110, 34, COFFEE)
ellipse(918, 876, 92, 30, COFFEE)
ellipse(640, 924, 70, 24, COFFEE)
ellipse(806, 900, 150, 36, COFFEE_L, 0.55)
for dx, dy, dr in [(586, 872, 13), (548, 902, 9), (962, 922, 12), (990, 862, 8),
                   (668, 842, 8), (884, 830, 9), (612, 952, 10), (946, 962, 11)]:
    ellipse(dx, dy, dr, dr * 0.62, COFFEE)
# pawprints walking away from the spill toward the cat
for px_, py_, s in [(652, 966, 1.0), (596, 940, 0.92), (544, 968, 0.85), (492, 942, 0.78)]:
    ellipse(px_, py_, 17 * s, 13 * s, COFFEE, 0.9)
    for tx, ty in [(-20, -16), (-7, -22), (7, -22), (20, -16)]:
        ellipse(px_ + tx * s, py_ + ty * s, 6.5 * s, 8 * s, COFFEE, 0.9)
# scattered beans and a spoon
for bx, by in [(700, 962), (752, 976), (896, 970), (614, 900), (972, 906)]:
    ellipse(bx, by, 13, 9, COFFEE)
    curve([(bx - 9, by - 3), (bx, by + 2), (bx + 9, by - 3)], 2.5, (40, 22, 10))
line(918, 968, 992, 928, 7, (170, 176, 184))
ellipse(906, 974, 26, 15, (190, 196, 204))
ellipse(906, 974, 17, 9, (150, 156, 166))

# ---------- cat tail (behind body, curled round the side) ----------
curve([(190, 880), (96, 856), (72, 764), (118, 700)], 34, FUR)
curve([(190, 880), (96, 856), (72, 764), (118, 700)], 34, FUR_D, 0.0)
for tx, ty in [(92, 820), (80, 770), (96, 722)]:
    line(tx - 26, ty + 10, tx + 26, ty - 12, 11, FUR_DD)
ellipse(122, 692, 30, 30, BELLY)

# ---------- cat body, sitting bolt upright ----------
ellipse(392, 742, 212, 218, FUR)                       # torso
ellipse(392, 800, 128, 150, BELLY)                     # chest / belly
ellipse(238, 884, 96, 62, FUR)                         # haunch left
ellipse(548, 884, 96, 62, FUR)                         # haunch right
for sx, sy, ln in [(232, 700, 64), (224, 764, 58), (560, 700, 64), (568, 764, 58),
                    (300, 588, 46), (486, 588, 46)]:
    line(sx - ln // 2, sy, sx + ln // 2, sy + 14, 13, FUR_D)
# front legs straight down, paws neat and innocent
for lx in (330, 452):
    rect(lx - 34, 800, lx + 34, 922, FUR)
    ellipse(lx, 928, 46, 26, FUR)
    for toe in (-20, 0, 20):
        line(lx + toe, 916, lx + toe, 940, 4, FUR_DD)
# the guilty arm: stretched right, paw resting on the toppled mug
curve([(540, 720), (636, 742), (716, 776), (772, 800)], 40, FUR)
for ax, ay in [(618, 736), (676, 758)]:
    line(ax - 8, ay - 30, ax + 14, ay + 30, 12, FUR_D)

# ---------- cat head, huge and close ----------
# ears
poly([(238, 470), (262, 300), (372, 404)], FUR)
poly([(546, 470), (522, 300), (412, 404)], FUR)
poly([(268, 436), (284, 344), (344, 402)], PINK)
poly([(516, 436), (500, 344), (440, 402)], PINK)
ellipse(392, 512, 196, 176, FUR)                       # skull
ellipse(392, 596, 118, 82, BELLY)                     # muzzle
ellipse(272, 576, 62, 52, FUR)                         # cheeks
ellipse(512, 576, 62, 52, FUR)
# forehead stripes
for sx in (332, 392, 452):
    line(sx, 356, sx + (392 - sx) // 6, 424, 15, FUR_D)
for sx, sy in [(226, 512), (558, 512), (238, 566), (546, 566)]:
    line(sx - 30, sy, sx + 30, sy + 8, 11, FUR_D)
# raised innocent brows
curve([(272, 438), (318, 416), (362, 434)], 9, FUR_DD)
curve([(424, 434), (468, 416), (514, 438)], 9, FUR_DD)
# wide eyes, pupils glancing far right, away from the mug
for ex in (318, 468):
    ellipse(ex, 492, 52, 58, WHITE)
    ellipse(ex + 26, 480, 27, 34, (66, 148, 84))
    ellipse(ex + 30, 480, 13, 24, DARK)
    ellipse(ex + 20, 464, 9, 9, WHITE)
    ring(ex, 492, 52, 58, 5, FUR_DD)
# nose, whistling mouth, chin
poly([(368, 566), (416, 566), (392, 592)], (226, 110, 118))
ring(392, 626, 17, 20, 7, DARK)                        # little 'o' whistle
curve([(392, 592), (392, 606)], 5, DARK)
ellipse(392, 668, 30, 14, BELLY)
# whiskers, stiff with innocence
for wy, tilt in [(560, -26), (588, 0), (616, 26)]:
    line(300, wy, 128, wy + tilt, 5, WHITE, 0.9)
    line(484, wy, 656, wy + tilt, 5, WHITE, 0.9)
# blush
ellipse(258, 606, 34, 18, PINK, 0.55)
ellipse(526, 606, 34, 18, PINK, 0.55)
# musical notes from the whistle
for nx, ny, s in [(486, 600, 1.0), (548, 552, 0.8), (606, 512, 0.62)]:
    ellipse(nx, ny, 17 * s, 13 * s, DARK)
    rect(nx + 13 * s, ny - 52 * s, nx + 19 * s, ny, DARK)
    poly([(nx + 13 * s, ny - 52 * s), (nx + 44 * s, ny - 40 * s),
          (nx + 44 * s, ny - 18 * s), (nx + 13 * s, ny - 30 * s)], DARK)

# ---------- toppled mug, foreground right ----------
# body lying on its side, mouth facing viewer-left, coffee pouring out
ellipse(812, 824, 150, 104, TEAL_D)                    # shadowed underside
ellipse(806, 812, 150, 104, TEAL)                      # body
ellipse(806, 786, 138, 78, (44, 152, 162))             # lit top
ring(806, 812, 150, 104, 6, TEAL_D)
# open mouth of the mug (left ellipse) with coffee inside
ellipse(678, 812, 52, 92, TEAL_D)
ellipse(678, 812, 42, 80, COFFEE)
ellipse(672, 786, 26, 44, COFFEE_L, 0.8)
# pour stream from mouth to puddle
poly([(656, 852), (700, 852), (726, 916), (640, 916)], COFFEE)
ellipse(682, 918, 62, 16, COFFEE)
# handle, up in the air on the right
ring(952, 786, 52, 66, 17, TEAL)
ring(952, 786, 52, 66, 6, TEAL_D, 0.6)
# base ring
ellipse(940, 812, 26, 88, TEAL_D)
ellipse(934, 812, 18, 76, TEAL)
# the denial, printed on the mug
text(724, 764, "NOT", 9, WHITE)
text(724, 838, "ME", 9, WHITE)
# steam curls rising from the spill, kept clear of the lettering
for sx in (668, 892):
    curve([(sx, 760), (sx - 20, 708), (sx + 18, 660), (sx - 6, 616)], 6, WHITE, 0.45)
# splash droplets frozen mid-air
for dx, dy, dr in [(640, 780, 10), (606, 820, 8), (664, 736, 7), (700, 700, 6)]:
    ellipse(dx, dy, dr, dr * 1.5, COFFEE_L)

# ---------- the guilty arm over the mug, paw planted on top ----------
curve([(548, 706), (640, 700), (724, 706), (776, 716)], 36, FUR)
for ax, ay in [(628, 698), (688, 702)]:
    line(ax - 6, ay - 28, ax + 12, ay + 28, 11, FUR_D)
ellipse(788, 724, 58, 42, FUR)
for tx in (-36, -12, 12, 36):
    ellipse(788 + tx, 700, 17, 22, FUR)
    line(788 + tx, 684, 788 + tx, 700, 4, FUR_DD)
ellipse(788, 738, 30, 18, PINK, 0.8)                   # toe beans showing

# vignette to pull the eye to the joke
for y in range(H):
    for x in range(0, W, 4):
        d = math.hypot(x - 512, y - 512) / 724.0
        if d > 0.78:
            a = min(0.30, (d - 0.78) * 0.9)
            for xx in range(x, min(x + 4, W)):
                blend(xx, y, (70, 40, 18), a)


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw += px[y * W * 3:(y + 1) * W * 3]
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    out = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out, exist_ok=True)
    size = write_png(os.path.join(out, "entry.png"))
    print(f"entry.png {W}x{H} {size} bytes")


if __name__ == "__main__":
    main()
