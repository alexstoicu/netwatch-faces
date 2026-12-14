"""Animated yellow cyberpunk face = the w902 build + effects.
  - anima strip over the top panels: ECG heartbeat trace (HR) + burning flame (kcal), 8 frames
  - 'second' widgets as a timer: on seconds x6,x7,x8 a scan line steps down the screen,
    on x9 a glitch overlay (torn slices + colour fringe + '// ALX //') covers everything.
    Glyphs 0-5 are blank 1px (they are also used as the tens digit).
python tools/build_yellow_anim.py <out_dir> <name>
"""
import sys, os, json, struct, random
from PIL import Image, ImageDraw, ImageChops
sys.path.insert(0, os.path.dirname(__file__))
import build_face, iwfimg
from build_face import enc_raw, text_img, finish, pack, YEL, RED, W, H
from build_anim import flame
from yellow_fx import glitch, ECG

OUT, NAME = sys.argv[1], sys.argv[2]
MS = 350
TEAR = os.environ.get("GLITCH") == "tear"     # w935 style: torn slices over the time (no ghosts)
NF = 16 if TEAR else 12                                       # strip frames (heartbeat sweep; flame = 8-state cycle x2)
STRIP = (12, 66, 104, 18)                     # heartbeat trace only                     # x, y, w, h  (both top panels)
SCAN_Y = [96, 150, 204]                       # scan line on seconds x6, x7, x8

def unpack(path):
    o = open(path, "rb").read(); n = struct.unpack("<H", o[6:8])[0]; res = []
    for i in range(n):
        e = o[8 + 40 * i:48 + 40 * i]; nm = e[:32].split(b"\0")[0].decode(); a, b = struct.unpack("<II", e[32:])
        res.append((nm, o[a:a + b]))
    return res

# 1) base face (w902 design) -> resources
build_face.build(OUT, NAME)
res = unpack(os.path.join(OUT, NAME + ".iwf")); R = dict(res)
face = json.loads(R["iwf.json"]); fonts = json.loads(R["font.json"])
bg = iwfimg.decode(R["files83.png"]).convert("RGBA")
tiny = Image.new("RGBA", (8, 8), (0, 0, 0, 0))   # blank glyph (1x1 may break the renderer)

# 2) anima strip: heartbeat + flame
def flame2(s, ph):
    """Layered flame; ph in [0,1) loops seamlessly."""
    import math
    S = 4; z = s * S; im = Image.new("RGBA", (z, z), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    def tongue(scale, col, k, ox=0.0, base=0.97):
        pts_l, pts_r = [], []
        for i in range(25):
            v = i / 24                                   # 0 bottom -> 1 tip
            wdt = scale * 0.34 * math.sqrt(max(0, math.sin(math.pi * min(1, v * 0.9 + 0.1)))) * (1 - v) ** 0.85
            wdt *= 1 + 0.18 * math.sin(2 * math.pi * (ph * 2 + v * 2.2 + k))
            cx = 0.5 + ox + 0.14 * v ** 1.6 * math.sin(2 * math.pi * (ph + k * 0.37) + v * 2)
            yy = base - v * scale * (0.9 + 0.1 * math.sin(2 * math.pi * (ph * 2 + k)))
            pts_l.append(((cx - wdt) * z, yy * z)); pts_r.append(((cx + wdt) * z, yy * z))
        d.polygon(pts_l + pts_r[::-1], fill=col)
    tongue(0.55, (230, 70, 0, 255), 0.6, -0.17)          # side tongues
    tongue(0.62, (230, 70, 0, 255), 0.1, 0.16)
    tongue(1.00, (255, 120, 0, 255), 0.0)
    tongue(0.80, YEL + (255,), 0.25)
    tongue(0.42, (255, 255, 215, 255), 0.5)
    return finish(im, s, s, True)

def heart_layer(t, n=NF):
    x0, x1, yb = 16, 112, 77; head = x0 + (x1 - x0) * (t % n) / (n - 1)
    lay = Image.new("RGBA", (W * 4, H * 4), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    pts = [((x0 + i) * 4, (yb - ECG[int(i / (x1 - x0) * len(ECG) * 2) % len(ECG)] * 0.5) * 4) for i in range(x1 - x0)]
    for (xa, ya), (xb, yb2) in zip(pts, pts[1:]):
        age = (head * 4 - xa) / 4
        if 0 <= age < 50: d.line([(xa, ya), (xb, yb2)], fill=RED + (int(255 * (1 - age / 50) ** 1.2),), width=5)
    hx = int(head - x0); hy = pts[min(hx, len(pts) - 1)][1]
    d.ellipse([head * 4 - 7, hy - 7, head * 4 + 7, hy + 7], fill=(255, 200, 210, 255))
    return finish(lay, W, H, True)

flame_bg = bg.crop((128, 50, 148, 70))
strip_frames = []
for t in range(NF):
    sc = bg.copy(); sc.paste(Image.new("RGBA", (20, 20), (18, 18, 10, 255)), (128, 50))
    sc.alpha_composite(heart_layer(t))
    x, y, w, h = STRIP; strip_frames.append(sc.crop((x, y, x + w, y + h)))
bg_static = bg.copy(); bg_static.paste(Image.new("RGBA", (20, 20), (18, 18, 10, 255)), (128, 50))
bg_static.alpha_composite(flame(20, YEL, 0), (128, 50))

# 3) timer overlays
def scan_glyph():
    im = Image.new("RGBA", (W - 1, 12), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for k in range(10): d.line([(6, 11 - k), (W - 8, 11 - k)], fill=YEL + (int(120 * (1 - k / 10)),))
    d.line([(6, 11), (W - 8, 11)], fill=(255, 255, 200, 230))
    return im

def glitch_glyph(seed=5, light=False):
    full = bg_static.copy()
    lab = text_img("// ALX //", 11, YEL, glow=True)
    ImageDraw.Draw(full).rectangle((40, 266, 200, 280), fill=(0, 0, 0, 255)); full.alpha_composite(lab, ((W - lab.width) // 2, 266))
    if light: full = bg_static.copy()
    g = glitch(full, seed, 0.5 if light else 1.0)
    rnd = random.Random(seed); mask = Image.new("L", (W, H), 0); md = ImageDraw.Draw(mask)
    for _ in range(3 if light else 9):
        y = rnd.randint(90, 200) if light else rnd.randint(94, 150); md.rectangle((0, y, W, y + rnd.randint(2, 6 if light else 11)), fill=255)
    if not light: md.rectangle((0, 264, W, 282), fill=255)                          # ALX label always shown
    fringe = ImageChops.difference(g.convert("RGB"), full.convert("RGB")).convert("L").point(lambda v: 150 if v > 40 else 0)
    alpha = ImageChops.lighter(mask, fringe); g.putalpha(alpha)
    return g.crop((1, 88, W, 204)) if light else (g.crop((8, 92, W, 160)), g.crop((8, 264, 168, 282)))

fonts_new = []
def timer_font(fname, special):
    h = max(im.height for im in special.values())          # blank digits must be as tall as the real one
    blank = Image.new("RGBA", (8, h), (0, 0, 0, 0))
    glyphs = [(f"{fname}_{i}", special.get(i, blank)) for i in range(10)]
    fonts_new.append((fname, glyphs)); return fname
sg = scan_glyph()
gl_band, gl_alx = glitch_glyph()
timer = [("g64", {9: gl_alx}, 264, 18)]
if TEAR: timer.insert(0, ("g63", {9: gl_band}, 92, 68))
timer_items = []
for fname, special, y, h in timer:
    timer_font(fname, special)
    timer_items.append({"widget": "custom", "type": "second", "isShowAddwh": True, "x": 0, "y": y, "w": W, "h": h,
                        "fgcolor": "0xFFFFFFFF", "fgrender": "0xFFFFFFFF", "align": "left", "font": fname, "fontnum": 10})

# 3b) glitch = cyan ghost copies of the LIVE time, left and right, hidden by a cover except on :x9
glitch_items = []
if not TEAR:
    from build_face import seg_digit, colon, T_W, T_H, T_C, L as FL
    CYG = (0, 240, 255)
    def ghost(im):
        a = im.split()[3].point(lambda v: int(v * 0.85)); out = Image.new("RGBA", im.size, CYG + (0,)); out.putalpha(a); return out
    ghost_font = [(f"g14_{i}", ghost(seg_digit(c, T_W, T_H, YEL, thick=6))) for i, c in enumerate("0123456789")] + [("g14_10", ghost(colon(T_C, T_H, YEL)))]
    fonts_new.append(("g14", ghost_font))
    tx, ty, tw, th = FL["time"]; CVH = th + 4; CVW = 232
    cover = Image.new("RGBA", (CVW, CVH), (0, 0, 0, 255)); cover.paste(Image.new("RGBA", (8, CVH), (0, 0, 0, 0)), (0, 0))
    fonts_new.append(("g65", [(f"g65_{i}", cover) for i in range(9)] + [("g65_9", Image.new("RGBA", (8, CVH), (0, 0, 0, 0)))]))
    def tw_(t, x, font):
        return {"widget": "custom", "type": "time", "isShowAddwh": True, "x": x, "y": ty, "w": tw, "h": th,
                "fgcolor": "0xFFFFFFFF", "fgrender": "0xFFFFFFFF", "align": "left", "font": font, "fontnum": 11}
    glitch_items = [tw_("time", tx - 7, "g14"), tw_("time", tx + 7, "g14"),
                    {"widget": "custom", "type": "second", "isShowAddwh": True, "x": -CVW, "y": ty - 2, "w": 2 * CVW, "h": CVH,
                     "fgcolor": "0xFFFFFFFF", "fgrender": "0xFFFFFFFF", "align": "left", "font": "g65", "fontnum": 10}]

# 4) assemble json: anima first, base widgets, timer overlays last (on top of everything)
x, y, w, h = STRIP
anima = {"widget": "custom", "type": "anima", "x": x, "y": y, "w": w, "h": h, "time": MS * len(strip_frames), "turn": 0,
         "animatype": "normal", "animaicon": "anima", "frame": len(strip_frames), "animabpp": 16, "animaformat": "png"}
face["item"] = [anima] + glitch_items + face["item"] + timer_items     # ghosts + cover under the real time
fonts["item"] += [{"name": n, "bpp": 16, "format": "png"} for n, _ in fonts_new]
blobs = [("iwf.json", json.dumps(face, separators=(",", ":")).encode()),
         ("font.json", json.dumps(fonts, separators=(",", ":")).encode()),
         ("files83.png", enc_raw(bg_static, alpha=False))]
blobs += [(n, b) for n, b in res if n not in ("iwf.json", "font.json", "files83.png")]
blobs += [(f"anima_{i}", enc_raw(f, alpha=False)) for i, f in enumerate(strip_frames)]
for _, gl in fonts_new:
    for n, im in gl: blobs.append((n, enc_raw(im)))
size = pack(blobs, OUT, NAME, dedupe=True)

# 5) preview gif: 12 s at the anima rate, with the seconds timer
mock = Image.open(os.path.join(OUT, "mock.png")).convert("RGBA")   # base mock with sample values
gif = []
for k in range(12000 // MS):
    sec = (k * MS // 1000) % 60
    im = mock.copy(); im.paste(strip_frames[k % NF], (x, y))
    # re-draw values sitting inside the strip (HR digits / kcal digits) from the mock
    for box in ((40, 47, 91, 73), (90, 56, 116, 72), (152, 47, 216, 73), (196, 64, 222, 78)):
        im.paste(mock.crop(box), box[:2])
    ones = sec % 10
    if ones == 9 and not TEAR:   # ghosts appear around the real digits
        G = dict(ghost_font); lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        for dx in (-7, 7):
            px = tx + dx
            for n in ["g14_1", "g14_0", "g14_10", "g14_2", "g14_4"]: lay.alpha_composite(G[n], (px, ty)); px += G[n].width
        under = Image.new("RGBA", (W, H), (0, 0, 0, 0)); under.alpha_composite(lay)
        top = im.crop((tx, ty, tx + tw, ty + th)); bgcut = bg_static.crop((tx, ty, tx + tw, ty + th))
        diff = ImageChops.difference(top.convert("RGB"), bgcut.convert("RGB")).convert("L").point(lambda v: 255 if v > 30 else 0)
        digits_only = top.copy(); digits_only.putalpha(diff)
        im.alpha_composite(under); im.alpha_composite(digits_only, (tx, ty))
    for fname, special, yy, hh in timer:
        if ones in special: im.alpha_composite(special[ones], (8, yy))
    gif.append(im.convert("RGB").resize((W * 2, H * 2), Image.NEAREST))
gif[0].save(os.path.join(OUT, "anim.gif"), save_all=True, append_images=gif[1:], duration=MS, loop=0)
print("unpacked", size)
