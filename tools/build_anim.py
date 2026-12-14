"""Animated faces using the watch's native 'anima' widget (frame animation, learned from w693/w695).

Each face is rendered as a full scene per frame; the static background is frame 0 and the
anima frames are crops of the animated region. Data widgets draw on top.
  python tools/build_anim.py matrix <out_dir> <name> [frames]
  python tools/build_anim.py neon   <out_dir> <name> [frames]
"""
import sys, os, json, math, random
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, os.path.dirname(__file__))
from build_face import enc_raw, seg_digit, colon, text_img, icon, finish, pack, W, H
from build_terminal import mono

GOTH = "C:/Windows/Fonts/msgothic.ttc"
CONS = "C:/Windows/Fonts/consolab.ttf"
SIG = "ALX"

def anima_item(x, y, w, h, n, ms):
    return {"widget": "custom", "type": "anima", "x": x, "y": y, "w": w, "h": h, "time": ms, "turn": 0,
            "animatype": "normal", "animaicon": "anima", "frame": n, "animabpp": 16, "animaformat": "png"}

def wdg(t, box, font, n, **kw):
    x, y, w, h = box
    d = {"widget": "custom", "type": t, "isShowAddwh": True, "x": x, "y": y, "w": w, "h": h,
         "fgcolor": "0xFFFFFFFF", "fgrender": "0xFFFFFFFF", "align": "left", "font": font, "fontnum": n}
    d.update(kw); return d

def face_json(name, items, bkground="files83.png"):
    return {"version": 1, "clouddialversion": 3, "preview": "preview.png", "name": name, "author": "ALX",
            "description": "IDW13", "deviceId": "IDW13", "bluetooth": False, "disturb": False, "battery": False,
            "compress": "LZ4", "item": items, "bkground": bkground}

def finish_face(out_dir, name, scenes, region, ms, fonts, items, sample, sim_secs=None):
    """scenes: list of full RGBA frames. region: (x,y,w,h) animated. sample: [(glyph_names, (x,y))] for mock/preview."""
    os.makedirs(out_dir, exist_ok=True)
    x, y, w, h = region
    F = {n: im for _, gl in fonts for n, im in gl}
    def with_values(sc):
        im = sc.copy()
        for names, (px, py) in sample:
            for n in names: im.alpha_composite(F[n], (px, py)); px += F[n].width
        return im
    shown = [with_values(s) for s in scenes]
    gif = []
    for k in range(max(len(scenes), 12000 // ms if sim_secs else len(scenes))):   # simulate ~12 s if seconds widgets
        im = with_values(scenes[k % len(scenes)])
        if sim_secs:
            sec = (k * ms // 1000) % 60
            for font, (px, py) in sim_secs:
                for dch in f"{sec:02d}": g = F[f"{font}_{dch}"]; im.alpha_composite(g, (px, py)); px += g.width
        gif.append(im.convert("RGB").resize((W * 2, H * 2), Image.NEAREST))
    gif[0].save(os.path.join(out_dir, "anim.gif"), save_all=True, append_images=gif[1:], duration=ms, loop=0)
    shown[0].resize((W * 2, H * 2), Image.NEAREST).save(os.path.join(out_dir, "mock2x.png"))
    items = [anima_item(x, y, w, h, len(scenes), ms)] + items
    blobs = [("iwf.json", json.dumps(face_json(name, items), separators=(",", ":"), ensure_ascii=False).encode()),
             ("font.json", json.dumps({"item": [{"name": n, "bpp": 16, "format": "png"} for n, _ in fonts]}).encode()),
             ("files83.png", enc_raw(scenes[0], alpha=False)),
             ("preview.png", enc_raw(shown[0].convert("RGB").resize((174, 196), Image.LANCZOS), alpha=False))]
    for i, s in enumerate(scenes):
        blobs.append((f"anima_{i}", enc_raw(s.crop((x, y, x + w, y + h)), alpha=False)))
    for _, gl in fonts:
        for n, im in gl: blobs.append((n, enc_raw(im)))
    return pack(blobs, out_dir, name)

# =====================================================================================
#  GHOST TERMINAL // MATRIX
# =====================================================================================
G, GD, AMB = (60, 255, 120), (24, 110, 50), (255, 176, 0)
BGC = (0, 6, 2)
CW, CH, FS = 9, 18, 14
TOP, BOT = (14, 28, 226, 90), (14, 190, 226, 256)
RY0, RY1 = 24, 262                       # animated band (top status + bottom sync line stay static)
COLW, ROWH = 12, 13
KANA = "0101010101010101" + "0123456789ABCDEF"

def glyph(ch, color, alpha, mirror=False):
    f = ImageFont.truetype(GOTH if ord(ch) > 127 else CONS, 12 * 4)
    im = Image.new("RGBA", (COLW * 4, ROWH * 4), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((COLW * 2, ROWH * 2), ch, font=f, fill=color + (alpha,), anchor="mm")
    if mirror: im = im.transpose(Image.FLIP_LEFT_RIGHT)
    return im.resize((COLW, ROWH), Image.LANCZOS)

def matrix_rain(n, seed=7):
    """n seamless frames. Each column: speed s rows/frame, pattern period s*n rows -> loops perfectly."""
    rnd = random.Random(seed); cols = W // COLW; rows = (RY1 - RY0) // ROWH + 2
    frames = [Image.new("RGBA", (W, H), (0, 0, 0, 0)) for _ in range(n)]
    cache = {}
    def g(ch, col, a, m):
        k = (ch, col, a, m)
        if k not in cache: cache[k] = glyph(ch, col, a, m)
        return cache[k]
    sig_spots = []
    for c in range(cols):
        s = rnd.choice((1, 1, 1, 2)); P = s * n
        trail = rnd.randint(max(2, P // 2), P - 1)
        phase = rnd.randrange(P)
        env = [rnd.random() < 0.5 for _ in range(rows)]                  # static on/off segments
        for i in range(1, rows):
            if rnd.random() < 0.7: env[i] = env[i - 1]
        chars = [[rnd.choice(KANA) for _ in range(rows)] for _ in range(n)]
        for t in range(n):
            for r in range(rows):
                if not env[r]: continue
                d = (r - phase - s * t) % P                               # distance behind the head
                if d > trail: continue
                if d == 0: col, a = (170, 255, 190), 200
                else: col, a = G, int(150 * (1 - d / (trail + 1)) ** 1.4) + 20
                ch = chars[t][r] if rnd.random() < 0.85 or d == 0 else rnd.choice(KANA)
                frames[t].alpha_composite(g(ch, col, a, False), (c * COLW, RY0 + r * ROWH - ROWH // 2))
    # signature: discreet ALX, vertical in one frame, horizontal in another, mid-trail brightness
    for t, (vert, cx, ry) in ((0, (True, 2, 10)), (n // 2, (False, 14, 6))):
        for i, ch in enumerate(SIG):
            x = (cx if vert else cx + i) * COLW; y = RY0 + (ry + i if vert else ry) * ROWH - ROWH // 2
            frames[t].alpha_composite(Image.new("RGBA", (COLW, ROWH), (0, 0, 0, 255)), (x, y))
            frames[t].alpha_composite(g(ch, (150, 255, 180), 150, False), (x, y))
    clip = Image.new("L", (W, H), 0); ImageDraw.Draw(clip).rectangle([0, 27, W, 258], fill=255)
    for f in frames: f.putalpha(Image.composite(f.split()[3], Image.new("L", (W, H), 0), clip))
    return frames

def matrix_static_layer():
    """Panels (see-through), frame, labels, time halo: drawn over the rain in every frame."""
    S = 4; L = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0)); d = ImageDraw.Draw(L)
    d.rounded_rectangle([4 * S, 4 * S, 236 * S, 280 * S], radius=30 * S, outline=G + (255,), width=2 * S)
    for x0, y0, x1, y1 in (TOP, BOT):
        d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], radius=8 * S, fill=(0, 10, 3, 205), outline=GD + (255,), width=S)
    L = finish(L, W, H, True)
    halo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(halo).rounded_rectangle([30, 104, 210, 176], radius=14, fill=(0, 4, 1, 150))
    halo = halo.filter(ImageFilter.GaussianBlur(6))
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0)); out.alpha_composite(halo); out.alpha_composite(L)
    put = lambda im, x, y: out.alpha_composite(im, (x, y))
    put(mono("root@netwatch:~$", 12, G), 26, 9); put(mono("BAT", 12, GD), 158, 9)
    for i, t in enumerate(("> HR", "> TEMP", "> DATE")): put(mono(t, FS, GD), 20, 31 + 19 * i)
    put(mono("bpm", FS, G), 128, 31)
    for i, t in enumerate(("> STEPS", "> KCAL", "> DIST")): put(mono(t, FS, GD), 20, 194 + 20 * i)
    put(mono("km", FS, G), 160, 234)
    put(mono("usr:ALX [##########----] SYNC", 10, GD), 22, 263)
    return out

def build_matrix(out_dir, name, n=3, ms=600):
    rain = matrix_rain(n); top = matrix_static_layer()
    scenes = []
    for t in range(n):
        sc = Image.new("RGBA", (W, H), BGC + (255,)); sc.alpha_composite(rain[t]); sc.alpha_composite(top); scenes.append(sc)
    digits = "0123456789"; m = lambda c, col: mono(c, FS, col, CW, CH)
    TX, TY, TW, TH = 38, 110, 38, 60
    fonts = [
        ("g13", [(f"g13_{i}", seg_digit(c, TW, TH, G, thick=6)) for i, c in enumerate(digits)]
                + [("g13_10", Image.new("RGBA", (12, TH), (0, 0, 0, 0)))]),
        ("g20", [(f"g20_{i}", m(c, G)) for i, c in enumerate(digits)] + [("g20_10", m(".", G))]),
        ("g22", [(f"g22_{i}", m(c, AMB)) for i, c in enumerate(digits)] + [("g22_10", m("%", AMB))]),
        ("g23", [(f"g23_{i}", m(c, AMB)) for i, c in enumerate(digits)] + [("g23_10", m("-", AMB)),
                 ("g23_11", mono("°C", FS, AMB, 2 * CW, CH)), ("g23_12", mono("°F", FS, AMB, 2 * CW, CH))]),
        ("week", [(f"week_en_{d}", mono(d[:3].upper(), FS, G, 3 * CW, CH)) for d in ["mon", "tue", "wed", "thur", "fri", "sat", "sun"]]),
        ("month", [(f"month_en_{mo}", mono(mo[:3].upper(), FS, G, 3 * CW, CH)) for mo in
                   ["jan", "feb", "mar", "apr", "may", "june", "july", "aug", "sept", "oct", "nov", "dec"]]),
    ]
    VX = 96
    B = {"time": (TX, TY, 4 * TW + 12, TH), "battery": (192, 8, 4 * CW, CH), "heartrate": (VX, 30, 3 * CW, CH),
         "weather": (VX, 49, 5 * CW, CH), "week": (VX, 68, 3 * CW, CH), "day": (VX + 3 * CW + 5, 68, 2 * CW, CH),
         "month": (VX + 5 * CW + 10, 68, 3 * CW, CH), "step": (VX + 14, 193, 6 * CW, CH),
         "calorie": (VX + 14, 213, 5 * CW, CH), "distance": (VX + 14, 233, 5 * CW, CH)}
    items = [wdg("time", B["time"], "g13", 11), wdg("battery", B["battery"], "g22", 11),
             wdg("heartrate", B["heartrate"], "g20", 10), wdg("weather", B["weather"], "g23", 13, style=2),
             wdg("week", B["week"], "week", 7, style=0), wdg("day", B["day"], "g20", 10),
             wdg("month", B["month"], "month", 12, style=0), wdg("step", B["step"], "g20", 10),
             wdg("calorie", B["calorie"], "g20", 10), wdg("distance", B["distance"], "g20", 11, metricinch=1)]
    sample = [(["g13_2", "g13_2", "g13_10", "g13_4", "g13_7"], B["time"][:2]), (["g22_5", "g22_8", "g22_10"], B["battery"][:2]),
              (["g20_7", "g20_2"], B["heartrate"][:2]), (["g23_10", "g23_3", "g23_11"], B["weather"][:2]),
              (["week_en_sun"], B["week"][:2]), (["g20_1", "g20_4"], B["day"][:2]), (["month_en_dec"], B["month"][:2]),
              (["g20_8", "g20_6", "g20_4", "g20_0"], B["step"][:2]), (["g20_4", "g20_1", "g20_2"], B["calorie"][:2]),
              (["g20_5", "g20_10", "g20_2", "g20_4"], B["distance"][:2])]
    return finish_face(out_dir, name, scenes, (0, RY0, W, RY1 - RY0), ms, fonts, items, sample)

# =====================================================================================
#  NEON GRID // SYNTHWAVE
# =====================================================================================
PINK, CY, PUR, NEON, WHITE = (255, 40, 200), (0, 235, 255), (150, 60, 255), (255, 70, 230), (255, 255, 255)
HZ = 200                                   # horizon
GY0 = 196                                  # animated band starts here (includes horizon glow)

def flame(s, color, k):
    """3-state burning flame (k = 0,1,2): flicker height, sway and inner core."""
    S = 4; z = s * S; im = Image.new("RGBA", (z, z), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    sway = (0, 0.06, -0.05)[k]; top = (0.04, 0.12, 0.0)[k]; wid = (1.0, 0.94, 1.04)[k]
    cx = 0.5 + sway
    outer = [(cx, top), (0.5 + 0.34 * wid, 0.48), (0.5 + 0.30 * wid, 0.80), (0.5, 0.97), (0.5 - 0.30 * wid, 0.80),
             (0.5 - 0.34 * wid, 0.50), (0.5 - 0.2, 0.32 + 0.05 * k), (0.5 - 0.1, 0.48)]
    d.polygon([(x * z, y * z) for x, y in outer], fill=color + (255,))
    ct = (0.42, 0.50, 0.38)[k]
    inner = [(0.5 + sway * 0.6, ct), (0.66, 0.72), (0.5, 0.9), (0.34, 0.72)]
    d.polygon([(x * z, y * z) for x, y in inner], fill=(255, 240, 200, 255))
    return finish(im, s, s, True)

def neon_glow(draw_fn, blur=2.2, k=0.7):
    S = 4; im = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0)); draw_fn(ImageDraw.Draw(im), S)
    small = im.resize((W, H), Image.LANCZOS)
    gl = small.filter(ImageFilter.GaussianBlur(blur)); gl.putalpha(gl.split()[3].point(lambda v: int(v * k)))
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0)); out.alpha_composite(gl); out.alpha_composite(small); return out

def clip_round(im, r=32):
    m = Image.new("L", (W, H), 0); ImageDraw.Draw(m).rounded_rectangle([6, 6, 234, 278], radius=r, fill=255)
    a = Image.composite(im.split()[3], Image.new("L", (W, H), 0), m); im.putalpha(a); return im

def neon_sky():
    bg = Image.new("RGBA", (W, H), (6, 0, 16, 255))
    # gradient sky
    d = ImageDraw.Draw(bg)
    for y in range(HZ):
        t = y / HZ; d.line([(0, y), (W, y)], fill=(int(6 + 40 * t ** 2), 0, int(16 + 30 * t), 255))
    rnd = random.Random(3)
    for _ in range(40):
        x, y = rnd.randint(10, 230), rnd.randint(10, HZ - 40); a = rnd.randint(60, 200)
        d.point((x, y), fill=(255, 220, 255, a))
    # striped sun
    S = 4; sun = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0)); sd = ImageDraw.Draw(sun)
    y = 84.0; gap = 1.0
    while y < HZ:
        t = (y - 84) / (HZ - 84); h = max(2, 8 - t * 5)
        sd.rectangle([50 * S, y * S, 190 * S, (y + h) * S], fill=(255, int(210 - t * 170), int(70 + t * 120), 150))
        y += h + gap; gap += 0.7
    mask = Image.new("L", (W * S, H * S), 0); ImageDraw.Draw(mask).ellipse([60 * S, 82 * S, 180 * S, 202 * S], fill=255)
    sun.putalpha(Image.composite(sun.split()[3], Image.new("L", sun.size, 0), mask))
    sun = sun.resize((W, H), Image.LANCZOS)
    glow = sun.filter(ImageFilter.GaussianBlur(10)); bg.alpha_composite(glow); bg.alpha_composite(sun)
    return bg

def neon_grid(phase):
    """Perspective grid; horizontal lines at HZ + a*(g^(n+phase)-1): phase 0->1 loops seamlessly."""
    def draw(d, S):
        for i in range(-14, 15):
            d.line([((120 + i * 7) * S, HZ * S), ((120 + i * 46) * S, 300 * S)], fill=PUR + (170,), width=S)
        a, g = 1.6, 1.42
        for n in range(-1, 14):
            y = HZ + a * (g ** (n + phase) - 1)
            if y > 290: break
            if y >= HZ: d.line([(0, y * S), (W * S, y * S)], fill=PUR + (int(110 + min(1, (y - HZ) / 60) * 120),), width=S)
        d.line([(0, HZ * S), (W * S, HZ * S)], fill=(255, 120, 230, 255), width=S)
    return neon_glow(draw, 2.0, 0.8)

def neon_frame():
    def fr(d, S):
        d.rounded_rectangle([4 * S, 4 * S, 236 * S, 280 * S], radius=34 * S, outline=CY + (255,), width=2 * S)
        d.rounded_rectangle([12 * S, 12 * S, 228 * S, 272 * S], radius=28 * S, outline=PINK + (110,), width=S)
        for x0, y0, x1, y1 in ((16, 34, 116, 74), (124, 34, 224, 74)):
            d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], radius=10 * S, fill=(14, 0, 30, 230), outline=CY + (200,), width=S)
        d.rounded_rectangle([60 * S, 15 * S, 180 * S, 31 * S], radius=8 * S, fill=(14, 0, 30, 230), outline=PINK + (255,), width=S)
        d.rounded_rectangle([16 * S, 221 * S, 224 * S, 245 * S], radius=12 * S, fill=(14, 0, 30, 215), outline=PINK + (220,), width=S)
    L = neon_glow(fr)
    put = lambda im, x, y: L.alpha_composite(im, (x, y))
    put(icon("heart", 16, PINK), 22, 46); put(text_img("BPM", 10, PINK, glow=False), 76, 48)
    put(text_img("OUT", 9, CY, glow=False), 130, 48)
    put(icon("steps", 12, CY), 24, 227); put(icon("pin", 12, CY), 150, 227)
    put(text_img("KM", 11, CY, glow=False), 202, 226)
    return L

def star_patch(w, h, seed, sig=False, frame=0):
    """One 'digit' of the seconds widget. Star POSITIONS are fixed per patch (seed);
    each digit (frame) only changes their brightness -> stars twinkle in place."""
    pos = random.Random(seed); rnd = random.Random(seed * 100 + frame); S = 4
    im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for _ in range(1):
        x, y = pos.uniform(2, w - 2), pos.uniform(2, h - 2); r = pos.choice((0.6, 0.8, 1.1))
        col = pos.choice(((255, 230, 255), (200, 240, 255), (255, 170, 240)))
        a = rnd.choice((70, 140, 220))                                    # twinkle: 3 intensity levels, never off
        d.ellipse([(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S], fill=col + (a,))
        if False:
            d.line([((x - 2.6) * S, y * S), ((x + 2.6) * S, y * S)], fill=col + (110,), width=S // 2)
            d.line([(x * S, (y - 2.6) * S), (x * S, (y + 2.6) * S)], fill=col + (110,), width=S // 2)
    if sig:  # ALX as a faint constellation
        pts = {"A": [(0, 6), (2, 0), (4, 6), (1, 3.5), (3, 3.5)], "L": [(0, 0), (0, 6), (3, 6)], "X": [(0, 0), (4, 6), (4, 0), (0, 6)]}
        segs = {"A": [(0, 1), (1, 2), (3, 4)], "L": [(0, 1), (1, 2)], "X": [(0, 1), (2, 3)]}
        ox = 6
        for ch in "ALX":
            P = [((ox + px * 1.5) * S, (8 + py * 1.5) * S) for px, py in pts[ch]]
            for a, b in segs[ch]: d.line([P[a], P[b]], fill=(255, 150, 235, 70), width=S // 2)
            for q in P: d.ellipse([q[0] - S * 0.6, q[1] - S * 0.6, q[0] + S * 0.6, q[1] + S * 0.6], fill=(255, 220, 255, 160))
            ox += 7
    return finish(im, w, h, True)

def build_neon(out_dir, name, n=4, ms=375):
    sky, top = neon_sky(), neon_frame()
    scenes = []
    for t in range(n):
        sc = sky.copy(); grid = clip_round(neon_grid(t / n)); sc.alpha_composite(grid)
        sc.alpha_composite(top); sc.alpha_composite(flame(12, PINK, t % 3), (92, 227)); scenes.append(sc)
    digits = "0123456789"
    T_W, T_H, T_C = 44, 72, 14
    tw = lambda s, size, col, w, h: text_img(s, size, col, w, h, anchor="mm", glow=True)
    fonts = [
        ("g13", [(f"g13_{i}", seg_digit(c, T_W, T_H, NEON, thick=7)) for i, c in enumerate(digits)] + [("g13_10", colon(T_C, T_H, NEON))]),
        ("g40", [(f"g40_{i}", tw(c, 19, PINK, 12, 22)) for i, c in enumerate(digits)] + [("g40_10", tw("-", 19, PINK, 12, 22))]),
        ("g41", [(f"g41_{i}", tw(c, 18, CY, 11, 22)) for i, c in enumerate(digits)] + [("g41_10", tw("-", 18, CY, 8, 22)),
                 ("g41_11", tw("°C", 18, CY, 22, 22)), ("g41_12", tw("°F", 18, CY, 22, 22))]),
        ("g42", [(f"g42_{i}", text_img(c, 10, PINK, 7, 12, anchor="mm", glow=False)) for i, c in enumerate(digits)]
                + [("g42_10", text_img("%", 10, PINK, 9, 12, anchor="mm", glow=False))]),
        ("g43", [(f"g43_{i}", tw(c, 13, WHITE, 8, 16)) for i, c in enumerate(digits)] + [("g43_10", tw(".", 13, WHITE, 4, 16))]),
        ("g44", [(f"g44_{i}", tw(c, 15, CY, 9, 18)) for i, c in enumerate(digits)]),
        ("week", [(f"week_en_{d}", tw(d[:3].upper(), 15, CY, 34, 18)) for d in ["mon", "tue", "wed", "thur", "fri", "sat", "sun"]]),
        ("month", [(f"month_en_{mo}", tw(mo[:3].upper(), 15, CY, 34, 18)) for mo in
                   ["jan", "feb", "mar", "apr", "may", "june", "july", "aug", "sept", "oct", "nov", "dec"]]),
    ]
    def pills(k):
        im = Image.new("RGBA", (78, 10), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        for i in range(8):
            on = i < round(k * 8 / 10)
            d.rounded_rectangle([i * 10, 1, i * 10 + 7, 9], radius=2, fill=(PINK if on else (60, 20, 60)) + (255,))
        return im
    fonts.append(("g83", [(f"g83_{i}", pills(i)) for i in range(11)]))
    if False: fonts.append(("g50", [(f"g50_{i}", star_patch(30, 26, 100, sig=(i == 7), frame=i)) for i in range(10)]))
    if False: fonts.append(("g52", [(f"g52_{i}", star_patch(30, 26, 300, frame=i)) for i in range(10)]))
    B = {"time": ((W - (4 * T_W + T_C)) // 2, 90, 4 * T_W + T_C, T_H), "batnum": (66, 17, 30, 12), "bat": (96, 18, 78, 10),
         "hr": (42, 43, 3 * 12, 22), "temp": (150, 43, 3 * 11 + 22, 22),
         "week": (74, 194, 34, 18), "day": (110, 194, 18, 18), "month": (132, 194, 34, 18),
         "step": (38, 225, 5 * 8, 16), "cal": (106, 225, 4 * 8, 16), "dist": (164, 225, 4 * 8 + 4, 16)}
    stars = []
    items = stars + [wdg("time", B["time"], "g13", 11), wdg("battery", B["batnum"], "g42", 11),
             {"widget": "custom", "x": B["bat"][0], "y": B["bat"][1], "w": B["bat"][2], "h": B["bat"][3], "bgcolor": "0x00000000",
              "bgrender": "0x00000000", "type": "gradient", "content": "battery", "font": "g83", "fontnum": 11},
             wdg("heartrate", B["hr"], "g40", 11), wdg("weather", B["temp"], "g41", 13, style=2),
             wdg("week", B["week"], "week", 7, style=0), wdg("day", B["day"], "g44", 10), wdg("month", B["month"], "month", 12, style=0),
             wdg("step", B["step"], "g43", 10), wdg("calorie", B["cal"], "g43", 10), wdg("distance", B["dist"], "g43", 11, metricinch=1)]
    sample = [(["g50_3", "g50_7"], (16, 160)), (["g52_3", "g52_7"], (164, 160)),
              (["g13_2", "g13_2", "g13_10", "g13_4", "g13_7"], B["time"][:2]), (["g42_5", "g42_8", "g42_10"], B["batnum"][:2]),
              (["g83_6"], B["bat"][:2]), (["g40_7", "g40_2"], B["hr"][:2]), (["g41_10", "g41_3", "g41_11"], B["temp"][:2]),
              (["week_en_sun"], B["week"][:2]), (["g44_1", "g44_4"], B["day"][:2]), (["month_en_dec"], B["month"][:2]),
              (["g43_8", "g43_6", "g43_4", "g43_0"], B["step"][:2]), (["g43_4", "g43_1", "g43_2"], B["cal"][:2]),
              (["g43_5", "g43_10", "g43_2", "g43_4"], B["dist"][:2])]
    sample = sample[2:]
    return finish_face(out_dir, name, scenes, (0, GY0, W, H - GY0), ms, fonts, items, sample,
                       sim_secs=None)

if __name__ == "__main__":
    kind, out, name = sys.argv[1], sys.argv[2], sys.argv[3]
    n = int(sys.argv[4]) if len(sys.argv) > 4 else None
    if kind == "matrix": build_matrix(out, name, n or 4)
    else: build_neon(out, name, n or 6)
