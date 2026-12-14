"""Ghost Terminal face: green hacker HUD with 0/1 bits popping in and out.

Animation trick (two analog hands as layers, pivot AX,AY):
  MINUTE hand = dense disk of 0/1 bits on rings, one slot every 6 deg (moves 6 deg/min: near still)
  SECOND hand = opaque mask disk (background colour) with a few holes on the same 6-deg grid,
                drawn on top, jumping 6 deg every second.
Each second the holes land on different bits, so bits appear / disappear at fixed spots
while the rest of the disk stays black.
Usage: python tools/build_terminal.py <out_dir> <name>
"""
import sys, os, json, math, random
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(__file__))
from build_face import enc_raw, seg_digit, finish, pack, W, H

G, GD, AMB = (60, 255, 120), (24, 110, 50), (255, 176, 0)
BG = (0, 8, 2)
CONS = "C:/Windows/Fonts/consolab.ttf"
AX, AY = 120, 140                      # hand pivot = centre of the gap between panels
RINGS = [20, 31, 42]                   # bit ring radii (all inside the gap)
DISK_R = RINGS[-1] + 7
TOP = (14, 28, 226, 90)                # top panel
BOT = (14, 190, 226, 256)              # bottom panel
TX, TY, TW, TH = 38, 110, 38, 60       # time: x, y, digit w, digit h (centred: 4*38+12 = 164)
CW, CH = 9, 18                         # mono value cell
FS = 14                                # value / label font size

def mono(txt, size, color, w=None, h=None, glow=False):
    f = ImageFont.truetype(CONS, size * 4); bb = f.getbbox(txt)
    w = w or (bb[2] - bb[0]) // 4 + 3; h = h or size + 4
    im = Image.new("RGBA", (w * 4, h * 4), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((4, h * 2), txt, font=f, fill=color + (255,), anchor="lm")
    return finish(im, w, h, glow)

def slots():
    for r in RINGS:
        for k in range(60):
            yield r, k

def step(r):
    return math.ceil(9 / (r * math.radians(6)))   # slots between bits so glyphs never touch

def polar(r, k, c):
    phi = math.radians(6 * k)
    return c + r * math.sin(phi), c - r * math.cos(phi)

def bits_layer(seed=13):
    """Minute hand: every slot holds a radially oriented 0 or 1 (skipping some on the tight inner ring)."""
    random.seed(seed); S = 4; D = 2 * DISK_R
    im = Image.new("RGBA", (D * S, D * S), (0, 0, 0, 0)); f = ImageFont.truetype(CONS, 10 * S)
    for r, k in slots():
        if k % step(r): continue
        ch = random.choice("01"); bright = random.random() < 0.15
        col, a = ((200, 255, 210), 255) if bright else (G, random.choice((150, 200, 230)))
        gl = Image.new("RGBA", (9 * S, 13 * S), (0, 0, 0, 0))
        ImageDraw.Draw(gl).text((4.5 * S, 6.5 * S), ch, font=f, fill=col + (a,), anchor="mm")
        gl = gl.rotate(-6 * k, resample=Image.BICUBIC, expand=True)
        x, y = polar(r, k, DISK_R)
        im.alpha_composite(gl, (int(x * S - gl.width / 2), int(y * S - gl.height / 2)))
    return im.resize((D, D), Image.LANCZOS)

def mask_layer(seed=29):
    """Second hand: opaque background-coloured disk with a few window holes on the slot grid."""
    random.seed(seed); S = 4; D = 2 * DISK_R
    im = Image.new("RGBA", (D * S, D * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.ellipse([0, 0, D * S - 1, D * S - 1], fill=BG + (255,))
    for r, k in slots():
        if random.random() < 0.12:
            x, y = polar(r, k, DISK_R); h = 5.5
            d.ellipse([(x - h) * S, (y - h) * S, (x + h) * S, (y + h) * S], fill=(0, 0, 0, 0))
    return im.resize((D, D), Image.LANCZOS)

def background():
    bg = Image.new("RGBA", (W, H), BG + (255,)); d = ImageDraw.Draw(bg)
    S = 4; fr = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0)); dd = ImageDraw.Draw(fr)
    dd.rounded_rectangle([4 * S, 4 * S, 236 * S, 280 * S], radius=30 * S, outline=G + (255,), width=2 * S)
    for x0, y0, x1, y1 in (TOP, BOT):
        dd.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], radius=8 * S, fill=(0, 14, 4, 235), outline=GD + (255,), width=S)
    bg.alpha_composite(finish(fr, W, H, True))
    put = lambda im, x, y: bg.alpha_composite(im, (x, y))
    put(mono("root@netwatch:~$", 12, G), 26, 9); put(mono("BAT", 12, GD), 158, 9)
    for i, t in enumerate(("> HR", "> TEMP", "> DATE")): put(mono(t, FS, GD), 20, 31 + 19 * i)
    put(mono("bpm", FS, G), 128, 31)
    for i, t in enumerate(("> STEPS", "> KCAL", "> DIST")): put(mono(t, FS, GD), 20, 194 + 20 * i)
    put(mono("km", FS, G), 160, 234)
    put(mono("[##########------] SYNC", 10, GD), 30, 261)
    return bg

def build(out_dir, name):
    digits = "0123456789"
    m = lambda c, col: mono(c, FS, col, CW, CH)
    fonts = [
        ("g13", [(f"g13_{i}", seg_digit(c, TW, TH, G, thick=6)) for i, c in enumerate(digits)]
                + [("g13_10", Image.new("RGBA", (12, TH), (0, 0, 0, 0)))]),          # no colon, just a gap
        ("g20", [(f"g20_{i}", m(c, G)) for i, c in enumerate(digits)] + [("g20_10", m(".", G))]),
        ("g22", [(f"g22_{i}", m(c, AMB)) for i, c in enumerate(digits)] + [("g22_10", m("%", AMB))]),
        ("g23", [(f"g23_{i}", m(c, AMB)) for i, c in enumerate(digits)] + [("g23_10", m("-", AMB)),
                 ("g23_11", mono("°C", FS, AMB, 2 * CW, CH)), ("g23_12", mono("°F", FS, AMB, 2 * CW, CH))]),
        ("week", [(f"week_en_{d}", mono(d[:3].upper(), FS, G, 3 * CW, CH)) for d in ["mon", "tue", "wed", "thur", "fri", "sat", "sun"]]),
        ("month", [(f"month_en_{mo}", mono(mo[:3].upper(), FS, G, 3 * CW, CH)) for mo in
                   ["jan", "feb", "mar", "apr", "may", "june", "july", "aug", "sept", "oct", "nov", "dec"]]),
    ]
    bits, mask = bits_layer(), mask_layer(); tiny = Image.new("RGBA", (4, 4), (0, 0, 0, 0))
    def wdg(t, x, y, w, h, font, n, **kw):
        d = {"widget": "custom", "type": t, "isShowAddwh": True, "x": x, "y": y, "w": w, "h": h,
             "fgcolor": "0xFFFFFFFF", "fgrender": "0xFFFFFFFF", "align": "left", "font": font, "fontnum": n}
        d.update(kw); return d
    VX = 96  # value column
    L = {  # widget boxes
        "time": (TX, TY, 4 * TW + 12, TH), "battery": (192, 8, 4 * CW, CH),
        "heartrate": (VX, 30, 3 * CW, CH), "weather": (VX, 49, 3 * CW + 2 * CW, CH),
        "week": (VX, 68, 3 * CW, CH), "day": (VX + 3 * CW + 5, 68, 2 * CW, CH), "month": (VX + 5 * CW + 10, 68, 3 * CW, CH),
        "step": (VX + 14, 193, 6 * CW, CH), "calorie": (VX + 14, 213, 5 * CW, CH), "distance": (VX + 14, 233, 5 * CW, CH)}
    items = [  # watch (bits + mask) first so data widgets draw over it
        {"widget": "watch", "type": "time", "x": 0, "y": 0, "w": W, "h": H, "stepless_rotation": 0, "fgcolor": "0xFFFFFFFF",
         "second": "s.png", "seccenterx": DISK_R, "seccentery": DISK_R, "secanchorx": AX, "secanchory": AY,
         "minute": "m.png", "mincenterx": DISK_R, "mincentery": DISK_R, "minanchorx": AX, "minanchory": AY,
         "hour": "h.png", "hourcenterx": 2, "hourcentery": 2, "houranchorx": AX, "houranchory": AY},
        wdg("time", *L["time"], "g13", 11),
        wdg("battery", *L["battery"], "g22", 11),
        wdg("heartrate", *L["heartrate"], "g20", 10),
        wdg("weather", *L["weather"], "g23", 13, style=2),
        wdg("week", *L["week"], "week", 7, style=0),
        wdg("day", *L["day"], "g20", 10),
        wdg("month", *L["month"], "month", 12, style=0),
        wdg("step", *L["step"], "g20", 10),
        wdg("calorie", *L["calorie"], "g20", 10),
        wdg("distance", *L["distance"], "g20", 11, metricinch=1),
    ]
    face = {"version": 1, "clouddialversion": 3, "preview": "preview.png", "name": name, "author": "alex",
            "description": "IDW13", "deviceId": "IDW13", "bluetooth": False, "disturb": False, "battery": False,
            "compress": "LZ4", "item": items, "bkground": "files83.png"}
    bg = background()

    # --- simulated frames (mock + animated gif): minute hand fixed, second hand ticks ---
    F = {n: im for _, gl in fonts for n, im in gl}
    def frame(t, minute=47):
        im = bg.copy()
        im.alpha_composite(bits.rotate(-6 * minute, resample=Image.BICUBIC), (AX - DISK_R, AY - DISK_R))
        im.alpha_composite(mask.rotate(-6 * t, resample=Image.BICUBIC), (AX - DISK_R, AY - DISK_R))
        def row(names, key):
            x, y = L[key][:2]
            for n in names: im.alpha_composite(F[n], (x, y)); x += F[n].width
        row(["g13_2", "g13_2", "g13_10", "g13_4", "g13_7"], "time")
        row(["g22_5", "g22_8", "g22_10"], "battery"); row(["g20_7", "g20_2"], "heartrate")
        row(["g23_10", "g23_3", "g23_11"], "weather"); row(["week_en_sun"], "week"); row(["g20_1", "g20_4"], "day")
        row(["month_en_dec"], "month"); row(["g20_8", "g20_6", "g20_4", "g20_0"], "step")
        row(["g20_4", "g20_1", "g20_2"], "calorie"); row(["g20_5", "g20_10", "g20_2", "g20_4"], "distance")
        return im
    os.makedirs(out_dir, exist_ok=True)
    frames = [frame(t).convert("RGB").resize((W * 2, H * 2), Image.NEAREST) for t in range(12)]
    frames[0].save(os.path.join(out_dir, "anim.gif"), save_all=True, append_images=frames[1:], duration=1000, loop=0)
    mock = frame(0); mock.save(os.path.join(out_dir, "mock.png"))
    mock.resize((W * 2, H * 2), Image.NEAREST).save(os.path.join(out_dir, "mock2x.png"))

    blobs = [("iwf.json", json.dumps(face, separators=(",", ":"), ensure_ascii=False).encode()),
             ("font.json", json.dumps({"item": [{"name": n, "bpp": 16, "format": "png"} for n, _ in fonts]}).encode()),
             ("files83.png", enc_raw(bg, alpha=False)),
             ("preview.png", enc_raw(mock.convert("RGB").resize((174, 196), Image.LANCZOS), alpha=False)),
             ("s.png", enc_raw(mask)), ("m.png", enc_raw(bits)), ("h.png", enc_raw(tiny))]
    for _, gl in fonts:
        for n, im in gl: blobs.append((n, enc_raw(im)))
    return pack(blobs, out_dir, name)

if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "w911")
