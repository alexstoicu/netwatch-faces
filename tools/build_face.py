"""Build a cyberpunk digital face (.iwf.lz) for the ID208 Plus.
Format (decoded 2026-12-13 from stock faces, see docs/FORMAT.md):
  outer  = repeated [u32 BE compressed_len][FastLZ chunk of <=4096 raw bytes]
  iwf    = "iwf\\0" u16 ver=1 u16 count, TOC count*(name[32], u32 off, u32 size), blobs
  image  = "RAW\\0" u16 w u16 h, 0x85, flag(0x66 alpha / 0x00), 00 00, u32 alpha_off,
           RGB565 big-endian pixels, then 4-bit alpha rows padded to whole bytes.
Usage: python tools/build_face.py <out_dir> [name]
"""
import sys, os, json, struct
from PIL import Image, ImageDraw, ImageFilter, ImageFont
sys.path.insert(0, os.path.dirname(__file__))
import fastlz

W, H = 240, 284
YEL = (252, 238, 10)
YEL_D = (120, 112, 0)
CYAN = (0, 240, 255)
RED = (255, 60, 90)
PANEL = (18, 18, 10)
FONT = "C:/Windows/Fonts/bahnschrift.ttf"

# ---------------- image encoding ----------------
def enc_raw(im, alpha=True):
    im = im.convert("RGBA"); w, h = im.size; px = im.load()
    rgb = bytearray()
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if alpha and a < 255:  # store colour un-premultiplied
                pass
            v = ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)
            rgb += bytes((v >> 8, v & 255))
    hdr = b"RAW\0" + struct.pack("<HH", w, h)
    if not alpha:
        return hdr + bytes((0x85, 0, 0, 0)) + b"\0" * 4 + rgb
    rb = (w + 1) // 2; al = bytearray(rb * h)
    for y in range(h):
        for x in range(w):
            n = (px[x, y][3] + 8) // 17
            if x % 2 == 0: al[y * rb + x // 2] |= n << 4
            else: al[y * rb + x // 2] |= n
    return hdr + bytes((0x85, 0x66, 0, 0)) + struct.pack("<I", len(rgb)) + rgb + al

# ---------------- drawing helpers ----------------
SEG = {  # a b c d e f g
    "0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd",
    "6": "afgedc", "7": "abc", "8": "abcdefg", "9": "abcdfg", "-": "g"}

def seg_digit(ch, w, h, color, thick=None, glow=True):
    S = 4; Wb, Hb = w * S, h * S
    t = (thick or max(3, w // 6)) * S; m = 2 * S; g = S  # margin, gap
    im = Image.new("RGBA", (Wb, Hb), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    x0, x1 = m, Wb - m; y0, y1 = m, Hb - m; ym = Hb // 2
    sk = int(Wb * 0.10)  # italic skew at top
    def P(x, y):  # skew: shift right as y goes up
        return (x + sk * (y1 - y) / (y1 - y0), y)
    def hseg(y):
        c = t / 2
        pts = [(x0 + g + c, y - c), (x1 - g - c, y - c), (x1 - g, y), (x1 - g - c, y + c), (x0 + g + c, y + c), (x0 + g, y)]
        d.polygon([P(*p) for p in pts], fill=color + (255,))
    def vseg(x, ya, yb):
        c = t / 2
        pts = [(x, ya + g), (x + c, ya + g + c), (x + c, yb - g - c), (x, yb - g), (x - c, yb - g - c), (x - c, ya + g + c)]
        d.polygon([P(*p) for p in pts], fill=color + (255,))
    xl, xr = x0 + t / 2, x1 - t / 2; yt, yb2 = y0 + t / 2, y1 - t / 2
    if ch == "1": xr = (x0 + x1) / 2 + t / 2
    if ch == "1":
        vseg(xr, yt, yb2); return finish(im, w, h, glow)
    for s in SEG[ch]:
        if s == "a": hseg(yt)
        if s == "g": hseg(ym)
        if s == "d": hseg(yb2)
        if s == "b": vseg(xr, yt, ym)
        if s == "c": vseg(xr, ym, yb2)
        if s == "f": vseg(xl, yt, ym)
        if s == "e": vseg(xl, ym, yb2)
    return finish(im, w, h, glow)

def finish(im, w, h, glow):
    small = im.resize((w, h), Image.LANCZOS)
    if not glow: return small
    gl = small.filter(ImageFilter.GaussianBlur(1.6))
    a = gl.split()[3].point(lambda v: int(v * 0.55))
    gl.putalpha(a)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0)); out.alpha_composite(gl); out.alpha_composite(small)
    return out

def colon(w, h, color, dot=False):
    S = 4; im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    r = max(2, w // 4) * S; cx = w * S // 2
    ys = [h * S - 2 * S - r] if dot else [int(h * S * 0.32), int(h * S * 0.68)]
    for y in ys: d.rectangle([cx - r, y - r, cx + r, y + r], fill=color + (255,))
    return finish(im, w, h, True)

def text_img(txt, size, color, w=None, h=None, anchor="lm", glow=True):
    f = ImageFont.truetype(FONT, size)
    bb = f.getbbox(txt); tw = bb[2] - bb[0] + 4; th = size + 4
    w = w or tw; h = h or th
    S = 4; im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    fS = ImageFont.truetype(FONT, size * S)
    x = 1 * S if anchor[0] == "l" else (w * S // 2 if anchor[0] == "m" else w * S - S)
    d.text((x, h * S // 2), txt, font=fS, fill=color + (255,), anchor=anchor)
    return finish(im, w, h, glow)

def battery_level(n, w, h):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    segs = 10; gap = 2; sw = (w - gap * (segs - 1)) / segs
    for i in range(segs):
        x = int(i * (sw + gap)); col = YEL if i < n else (60, 56, 10)
        if i < n and n <= 2: col = RED
        d.polygon([(x + 3, 0), (x + sw, 0), (x + sw - 3, h - 1), (x, h - 1)], fill=col + (255,))
    return im

# ---------------- icons (drawn at 4x) ----------------
def icon(kind, s, color):
    S = 4; im = Image.new("RGBA", (s * S, s * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im); z = s * S
    c = color + (255,)
    if kind == "heart":
        r = z * 0.24
        d.ellipse([z * 0.08, z * 0.14, z * 0.08 + 2 * r, z * 0.14 + 2 * r], fill=c)
        d.ellipse([z * 0.92 - 2 * r, z * 0.14, z * 0.92, z * 0.14 + 2 * r], fill=c)
        d.polygon([(z * 0.1, z * 0.42), (z * 0.9, z * 0.42), (z * 0.5, z * 0.9)], fill=c)
        d.line([(z * 0.12, z * 0.5), (z * 0.36, z * 0.5), (z * 0.45, z * 0.3), (z * 0.56, z * 0.68), (z * 0.64, z * 0.5), (z * 0.88, z * 0.5)], fill=(0, 0, 0, 255), width=int(z * 0.07))
    if kind == "flame":
        d.polygon([(z * 0.5, z * 0.05), (z * 0.82, z * 0.5), (z * 0.78, z * 0.8), (z * 0.5, z * 0.95), (z * 0.22, z * 0.8), (z * 0.18, z * 0.52), (z * 0.34, z * 0.3), (z * 0.4, z * 0.5)], fill=c)
        d.polygon([(z * 0.5, z * 0.45), (z * 0.64, z * 0.72), (z * 0.5, z * 0.88), (z * 0.36, z * 0.72)], fill=(0, 0, 0, 255))
    if kind == "steps":
        for ox, oy in ((0.12, 0.12), (0.52, 0.38)):
            d.ellipse([z * ox, z * oy, z * (ox + 0.3), z * (oy + 0.42)], fill=c)
            d.ellipse([z * (ox + 0.04), z * (oy + 0.46), z * (ox + 0.26), z * (oy + 0.6)], fill=c)
    if kind == "bolt":
        d.polygon([(z * 0.58, z * 0.02), (z * 0.2, z * 0.56), (z * 0.48, z * 0.56), (z * 0.38, z * 0.98), (z * 0.8, z * 0.4), (z * 0.52, z * 0.4)], fill=c)
    if kind == "pin":
        d.ellipse([z * 0.2, z * 0.05, z * 0.8, z * 0.65], fill=c)
        d.polygon([(z * 0.24, z * 0.45), (z * 0.76, z * 0.45), (z * 0.5, z * 0.96)], fill=c)
        d.ellipse([z * 0.38, z * 0.23, z * 0.62, z * 0.47], fill=(0, 0, 0, 255))
    return finish(im, s, s, True)

# ---------------- layout ----------------
# widget geometry (x, y, w, h) on the 240x284 canvas
T_W, T_H, T_C = 38, 58, 14                       # time digits, colon width
L = {
    "battery": (112, 11, 76, 10),
    "batnum":  (64, 8, 3 * 11 + 12, 16),
    "time":    ((W - (4 * T_W + T_C)) // 2, 95, 4 * T_W + T_C, T_H),
    "week":    (40, 170, 44, 18),
    "day":     (101, 168, 28, 22),
    "month":   (146, 170, 44, 18),
    "hr":      (40, 47, 3 * 16, 26),
    "bpm":     (90, 56, 26, 16),
    "cal":     (152, 47, 4 * 16, 26),
    "step":    (40, 207, 5 * 13, 22),
    "dist":    (152, 207, 4 * 13 + 6, 22),
    "km":      (206, 216, 22, 16),
}
D_W = {"hr": 17, "cal": 17, "step": 15, "dist": 15}

def frame_bg():
    S = 4; im = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 255)); d = ImageDraw.Draw(im)
    def poly(pts, **k): d.polygon([(x * S, y * S) for x, y in pts], **k)
    def line(pts, w, col): d.line([(x * S, y * S) for x, y in pts], fill=col + (255,), width=w * S, joint="curve")
    # outer angled frame (screen corners are rounded, keep it inset)
    line([(26, 4), (214, 4), (236, 26), (236, 258), (214, 280), (26, 280), (4, 258), (4, 26), (26, 4)], 2, YEL)
    # top tab for battery
    line([(38, 4), (46, 28), (194, 28), (202, 4)], 2, YEL)
    # panels: top-left HR, top-right kcal, bottom-left steps, bottom-right distance
    def panel(x0, y0, x1, y1, notch="tl"):
        pts = [(x0 + 8, y0), (x1, y0), (x1, y1 - 8), (x1 - 8, y1), (x0, y1), (x0, y0 + 8)]
        poly(pts, fill=PANEL + (255,)); line(pts + [pts[0]], 1, YEL_D)
        # bright corner brackets
        line([(x0, y0 + 16), (x0, y0 + 8), (x0 + 8, y0), (x0 + 22, y0)], 2, YEL)
        line([(x1 - 22, y1), (x1 - 8, y1), (x1, y1 - 8), (x1, y1 - 16)], 2, YEL)
    panel(10, 36, 118, 82); panel(122, 36, 230, 82)
    panel(10, 198, 118, 244); panel(122, 198, 230, 244)
    # time zone: glitch lines
    line([(10, 88), (70, 88)], 1, YEL_D); line([(170, 88), (230, 88)], 1, YEL_D)
    line([(10, 160), (90, 160)], 1, YEL_D); line([(150, 160), (230, 160)], 1, YEL_D)
    line([(96, 160), (144, 160)], 2, CYAN)
    # bottom deco bars
    for i in range(12):
        x = 30 + i * 15; poly([(x, 256), (x + 10, 256), (x + 7, 264), (x - 3, 264)], fill=(YEL if i < 8 else YEL_D) + (255,))
    im = im.resize((W, H), Image.LANCZOS)
    # labels + icons
    def put(img, x, y): im.alpha_composite(img, (int(x), int(y)))
    put(icon("bolt", 14, YEL), 48, 9)
    put(icon("heart", 20, RED), 16, 50)
    put(icon("flame", 20, YEL), 128, 50)
    put(icon("steps", 20, CYAN), 16, 212)
    put(icon("pin", 20, CYAN), 128, 212)
    put(text_img("KCAL", 10, YEL_D, glow=False), 196, 66)
    put(text_img("STEPS", 10, YEL_D, glow=False), 80, 228)
    put(text_img("NIGHT CITY // NET WATCH", 10, YEL_D, glow=False), 58, 268)
    return im

def build(out_dir, name="w901"):
    os.makedirs(out_dir, exist_ok=True)
    res = []  # (name, bytes)
    fonts = []
    def addfont(fname, glyphs):
        fonts.append({"name": fname, "bpp": 16, "format": "png"})
        for gname, img in glyphs: res.append((gname, enc_raw(img)))
    digits = "0123456789"
    # time: g13_0..9 + g13_10 colon
    tg = [(f"g13_{i}", seg_digit(c, T_W, T_H, YEL, thick=6)) for i, c in enumerate(digits)] + [("g13_10", colon(T_C, T_H, YEL))]
    months = ["jan", "feb", "mar", "apr", "may", "june", "july", "aug", "sept", "oct", "nov", "dec"]
    mg = [(f"month_en_{m}", text_img(m[:3].upper(), 16, CYAN, *L["month"][2:], anchor="lm")) for m in months]
    dg = [(f"g35_{i}", seg_digit(c, 14, 22, YEL, thick=2)) for i, c in enumerate(digits)]
    weeks = ["mon", "tue", "wed", "thur", "fri", "sat", "sun"]
    wg = [(f"week_en_{d}", text_img(d[:3].upper(), 16, CYAN, *L["week"][2:], anchor="rm")) for d in weeks]
    sg = [(f"g53_{i}", seg_digit(c, 13, 22, YEL, thick=3)) for i, c in enumerate(digits)] + [("g53_10", colon(6, 22, YEL, dot=True))]
    xg = []
    ug = [("units_unit_bpm", text_img("BPM", 13, RED, *L["bpm"][2:], glow=False)),
          ("units_unit_km", text_img("KM", 13, CYAN, *L["km"][2:], glow=False)),
          ("units_unit_mi", text_img("MI", 13, CYAN, *L["km"][2:], glow=False))]
    hg = [(f"g67_{i}", seg_digit(c, 16, 26, RED, thick=3)) for i, c in enumerate(digits)] + [("g67_10", seg_digit("-", 16, 26, RED, thick=3))]
    cg = [(f"g71_{i}", seg_digit(c, 16, 26, YEL, thick=3)) for i, c in enumerate(digits)]
    ng = [(f"g95_{i}", seg_digit(c, 11, 16, YEL, thick=2, glow=False)) for i, c in enumerate(digits)] + [("g95_10", text_img("%", 12, YEL, 12, 16, glow=False))]
    bg_ = [(f"g83_{i}", battery_level(i, *L["battery"][2:])) for i in range(11)]
    bg = frame_bg()

    def wdg(t, key, font, fontnum, **extra):
        x, y, w, h = L[key]
        d = {"widget": "custom", "type": t, "isShowAddwh": True, "x": x, "y": y, "w": w, "h": h,
             "fgcolor": "0xFFFFFFFF", "fgrender": "0xFFFFFFFF", "align": "left", "font": font, "fontnum": fontnum}
        d.update(extra); return d
    items = [
        wdg("time", "time", "g13", 11),
        wdg("month", "month", "month", 12, style=0),
        wdg("day", "day", "g35", 10),
        wdg("week", "week", "week", 7, style=0),
        wdg("step", "step", "g53", 10),
        wdg("calorie", "cal", "g71", 10),
        wdg("distance", "dist", "g53", 11, metricinch=1),
        wdg("units", "km", "units", 3, follow=0, style=2, target=4, numwidth=12),
        wdg("heartrate", "hr", "g67", 11),
        wdg("battery", "batnum", "g95", 11),
        wdg("units", "bpm", "units", 3, follow=0, style=2, target=7, numwidth=19),
        {"widget": "custom", "x": L["battery"][0], "y": L["battery"][1], "w": L["battery"][2], "h": L["battery"][3],
         "bgcolor": "0x00000000", "bgrender": "0x00000000", "type": "gradient", "content": "battery", "font": "g83", "fontnum": 11},
    ]
    face = {"version": 1, "clouddialversion": 3, "preview": "preview.png", "name": name, "author": "alex",
            "description": "IDW13", "deviceId": "IDW13", "bluetooth": False, "disturb": False, "battery": False,
            "compress": "LZ4", "item": items, "bkground": "files83.png"}

    # mock render for preview (sample values)
    mock = bg.copy()
    def put(img, x, y): mock.alpha_composite(img, (x, y))
    def row(glyphs, x, y):
        for g in glyphs: put(g, x, y); x += g.width
        return x
    G = dict(tg + mg + dg + wg + sg + xg + ug + hg + cg + bg_ + ng)
    row([G["g13_1"], G["g13_0"], G["g13_10"], G["g13_2"], G["g13_4"]], L["time"][0], L["time"][1])
    put(G["week_en_sat"], *L["week"][:2]); row([G["g35_1"], G["g35_3"]], *L["day"][:2]); put(G["month_en_dec"], *L["month"][:2])
    row([G["g67_7"], G["g67_2"]], *L["hr"][:2]); put(G["units_unit_bpm"], *L["bpm"][:2])
    row([G["g71_4"], G["g71_1"], G["g71_2"]], *L["cal"][:2])
    row([G[f"g53_{c}"] for c in "8640"], *L["step"][:2])
    row([G["g53_5"], G["g53_10"], G["g53_2"], G["g53_4"]], *L["dist"][:2]); put(G["units_unit_km"], *L["km"][:2])
    put(G["g83_8"], *L["battery"][:2]); row([G["g95_8"], G["g95_0"], G["g95_10"]], *L["batnum"][:2])
    mock.save(os.path.join(out_dir, "mock.png"))
    preview = mock.convert("RGB").resize((174, 196), Image.LANCZOS)

    fonts_order = [("g13", tg), ("month", mg), ("g35", dg), ("week", wg), ("g53", sg), ("units", ug), ("g67", hg), ("g71", cg), ("g83", bg_), ("g95", ng)]
    fonts = []
    blobs = [("iwf.json", json.dumps(face, separators=(",", ":")).encode())]
    fj = {"item": [{"name": n, "bpp": 16, "format": "png"} for n, _ in fonts_order]}
    blobs.append(("font.json", json.dumps(fj, separators=(",", ":")).encode()))
    blobs.append(("files83.png", enc_raw(bg, alpha=False)))
    blobs.append(("preview.png", enc_raw(preview, alpha=False)))
    for _, gl in fonts_order:
        for n, img in gl: blobs.append((n, enc_raw(img)))
    return pack(blobs, out_dir, name)

def pack(blobs, out_dir, name, dedupe=False):
    """blobs: [(resource_name, bytes)] in order -> writes <name>.iwf and <name>.iwf.lz; returns unpacked size.
    dedupe: identical blobs share one copy (several TOC entries point at the same data)."""
    os.makedirs(out_dir, exist_ok=True)
    n = len(blobs); off = 8 + 40 * n; toc = b""; data = b""; seen = {}
    for nm, b in blobs:
        if dedupe and b in seen:
            toc += nm.encode().ljust(32, b"\0") + struct.pack("<II", seen[b], len(b)); continue
        seen[b] = off + len(data)
        toc += nm.encode().ljust(32, b"\0") + struct.pack("<II", off + len(data), len(b)); data += b
    iwf = b"iwf\0" + struct.pack("<HH", 1, n) + toc + data
    open(os.path.join(out_dir, name + ".iwf"), "wb").write(iwf)
    # compress in 4096-byte chunks
    out = b""
    for i in range(0, len(iwf), 4096):
        chunk = iwf[i:i + 4096]; c = fastlz.compress(chunk)
        assert fastlz.decompress(c) == chunk, "compressor round-trip failed"
        out += struct.pack(">I", len(c)) + c
    open(os.path.join(out_dir, name + ".iwf.lz"), "wb").write(out)
    print(f"{name}: resources={n} iwf={len(iwf)} lz={len(out)}")
    return len(iwf)

if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "w901")
