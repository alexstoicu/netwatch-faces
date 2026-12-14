"""Preview GIFs of animation ideas for the yellow cyberpunk face (w902). Preview only.
python tools/yellow_fx.py <yellow_mock.png> <out_dir>"""
import sys, os, math, random
from PIL import Image, ImageDraw, ImageChops, ImageFilter
sys.path.insert(0, os.path.dirname(__file__))
from build_face import text_img, finish, YEL, YEL_D, RED, W, H
from build_anim import flame

MS = 200

def save(name, frames, ms=MS):
    global OUT
    fr = [f.convert("RGB").resize((W * 2, H * 2), Image.NEAREST) for f in frames]
    fr[0].save(os.path.join(OUT, name + ".gif"), save_all=True, append_images=fr[1:], duration=ms, loop=0)

def black(im, box):
    ImageDraw.Draw(im).rectangle(box, fill=(0, 0, 0, 255))

# ---- 1. glitch hit -------------------------------------------------------------------
def glitch(im, seed, strength=1.0):
    rnd = random.Random(seed); r, g, b, a = im.split()
    s = int(3 * strength)
    r = ImageChops.offset(r, s, 0); b = ImageChops.offset(b, -s, 1)
    out = Image.merge("RGBA", (r, g, b, a))
    for _ in range(int(4 * strength)):  # torn slices
        y = rnd.randint(10, H - 20); h = rnd.randint(3, 12); dx = rnd.randint(-10, 10)
        sl = out.crop((0, y, W, y + h)); out.paste(ImageChops.offset(sl, dx, 0), (0, y))
    if strength > 0.8:  # cyan/red ghost tint on one band
        y = rnd.randint(40, 220); band = out.crop((0, y, W, y + 6))
        out.paste(ImageChops.multiply(band, Image.new("RGBA", band.size, (80, 255, 255, 255))), (0, y))
    return out

def fx_glitch(im, t, period=15):
    k = t % period
    return glitch(im, t, 1.0) if k == 0 else glitch(im, t, 0.5) if k == 1 else im

# ---- 2. scanner sweep (only over dark pixels = behind panels/text) ----------------------
def fx_scan(im, t, n=24):
    y = int(8 + (H - 16) * (t % n) / n)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
    for k in range(10): d.line([(6, y - k), (W - 6, y - k)], fill=YEL + (int(90 * (1 - k / 10)),))
    layer = layer.filter(ImageFilter.GaussianBlur(0.8))
    dark = im.convert("L").point(lambda v: 255 if v < 45 else 0)
    layer.putalpha(ImageChops.multiply(layer.split()[3], dark))
    out = im.copy(); out.alpha_composite(layer); return out

# ---- 3. breathing frame ------------------------------------------------------------------
def fx_breathe(im, t, n=10):
    f = 0.55 + 0.45 * (0.5 + 0.5 * math.cos(2 * math.pi * t / n))
    px = im.load(); out = im.copy(); po = out.load()
    for y in range(H):
        for x in range(W):
            r, g, b, a = px[x, y]
            if r > 90 and g > 80 and b < 60 and not (60 < y < 160 and 30 < x < 210):  # yellow outlines, not the time
                po[x, y] = (int(r * f), int(g * f), b, a)
    return out

# ---- 4. live bottom bars -----------------------------------------------------------------
def bars(im, levels):
    out = im.copy(); d = ImageDraw.Draw(out); black(out, (24, 254, 216, 266))
    for i in range(12):
        x = 30 + i * 15; col = YEL if levels[i] else (60, 56, 10)
        d.polygon([(x, 256), (x + 10, 256), (x + 7, 264), (x - 3, 264)], fill=col + (255,))
    return out

def fx_bars_meter(im, t):
    rnd = random.Random(t); peak = 4 + int(4 * (0.5 + 0.5 * math.sin(t * 0.9))) + rnd.randint(-1, 2)
    return bars(im, [i < peak for i in range(12)])

def fx_bars_run(im, t):
    return bars(im, [abs(i - (t % 14) + 1) <= 1 for i in range(12)])

# ---- 5. tick around the frame (one lap / minute on the watch; faster here) ----------------
PER = [(26, 4), (214, 4), (236, 26), (236, 258), (214, 280), (26, 280), (4, 258), (4, 26)]
def perimeter_point(u):
    segs = list(zip(PER, PER[1:] + PER[:1])); L = [math.dist(a, b) for a, b in segs]; s = u * sum(L)
    for (a, b), l in zip(segs, L):
        if s <= l: return a[0] + (b[0] - a[0]) * s / l, a[1] + (b[1] - a[1]) * s / l
        s -= l
def fx_tick(im, t, n=30):
    out = im.copy(); x, y = perimeter_point((t % n) / n)
    dot = Image.new("RGBA", (W * 4, H * 4), (0, 0, 0, 0)); ImageDraw.Draw(dot).ellipse([(x - 3) * 4, (y - 3) * 4, (x + 3) * 4, (y + 3) * 4], fill=(255, 255, 200, 255))
    out.alpha_composite(finish(dot, W, H, True)); return out

# ---- 6. heartbeat trace in the HR panel ---------------------------------------------------
ECG = [0, 0, 0, 0, -1, 0, 0, 6, -9, 3, 0, 0, 1, 1, 0, 0, 0, 0, 0, 0]
def fx_heart(im, t, n=10):
    out = im.copy(); x0, x1, yb = 16, 112, 77; head = x0 + (x1 - x0) * (t % n) / (n - 1)
    lay = Image.new("RGBA", (W * 4, H * 4), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    pts = []
    for i in range(x1 - x0):
        x = x0 + i; v = ECG[int(i / (x1 - x0) * len(ECG) * 2) % len(ECG)]
        pts.append((x * 4, (yb - v * 0.5) * 4))
    for (xa, ya), (xb, yb2) in zip(pts, pts[1:]):
        age = (head * 4 - xa) / 4
        if 0 <= age < 40: d.line([(xa, ya), (xb, yb2)], fill=RED + (int(255 * (1 - age / 40)),), width=4)
    out.alpha_composite(finish(lay, W, H, True)); return out

# ---- 7. ALX glitch flash in place of the bottom label ---------------------------------------
def fx_alx(im, t, period=15):
    if t % period not in (7, 8): return im
    out = im.copy(); black(out, (40, 266, 200, 280))
    lab = text_img("// ALX //", 11, YEL, glow=True)
    out.alpha_composite(lab, ((W - lab.width) // 2, 266))
    if t % period == 7: out = glitch(out, t, 0.5)
    return out

# ---- 8. burning flame (kcal icon at 128,50, size 20) ------------------------------------------
def fx_flame(im, t):
    out = im.copy(); black(out, (127, 49, 149, 71)); ImageDraw.Draw(out).rectangle((127, 49, 149, 71), fill=(18, 18, 10, 255))
    out.alpha_composite(flame(20, YEL, t % 3), (128, 50)); return out

if __name__ == "__main__":
    base = Image.open(sys.argv[1]).convert("RGBA"); OUT = sys.argv[2]; os.makedirs(OUT, exist_ok=True)
    N = 30
    save("1_glitch", [fx_glitch(base, t) for t in range(N)])
    save("2_scanner", [fx_scan(base, t) for t in range(24)], 120)
    save("3_breathing", [fx_breathe(base, t) for t in range(10)])
    save("4a_bars_meter", [fx_bars_meter(base, t) for t in range(N)])
    save("4b_bars_runner", [fx_bars_run(base, t) for t in range(14)], 150)
    save("5_tick", [fx_tick(base, t) for t in range(30)], 150)
    save("6_heartbeat", [fx_heart(base, t) for t in range(10)], 100)
    save("7_alx_flash", [fx_alx(base, t) for t in range(N)])
    save("8_flame", [fx_flame(base, t) for t in range(9)], 180)
    combo = []
    for t in range(N):
        im = fx_flame(base, t); im = fx_heart(im, t); im = fx_bars_meter(im, t); im = fx_alx(im, t); im = fx_glitch(im, t)
        combo.append(im)
    save("9_combo_glitch_bars_heart_flame_alx", combo)
    combo2 = []
    for t in range(N):
        im = fx_scan(base, t % 24); im = fx_flame(im, t); im = fx_bars_run(im, t); im = fx_alx(im, t)
        combo2.append(im)
    save("10_combo_scanner_runner_flame_alx", combo2, 150)
    print("ok")
