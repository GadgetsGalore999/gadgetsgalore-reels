#!/usr/bin/env python3
"""Gadgets Galore 12s 1080x1920 Reel.
Every word on screen comes from the post data (product name, price) plus the shop's own
name, strapline and web address, the post's own first line (e.g. "Trending now") and "Tap the link in the comments or our bio". Nothing else: no claims about delivery, stock, discounts or quality.
Usage: render.py post.json photo out.mp4 [theme]
"""
import json, sys, re, os, subprocess, tempfile, math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
from scipy import ndimage

W, H, FPS, SECS = 1080, 1920, 30, 12
RED = (215, 25, 32); RED2 = (255, 70, 70); DARKRED = (120, 8, 14); WHITE = (255, 255, 255); BLACK = (12, 12, 13); INK = (20, 18, 19)
HERE = os.path.dirname(os.path.abspath(__file__))
F = os.path.join(HERE, 'fonts', 'Inter-%s.otf')
def font(w, s): return ImageFont.truetype(F % w, s)
def ease(x): x = max(0.0, min(1.0, x)); return 1 - (1 - x) ** 3
def back(x):
    x = max(0.0, min(1.0, x)); c = 1.7; return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2

STRAP = 'The original Gadgets Showroom, since 1995'
SITE = 'gadgets-galore.co.uk'
CTA_TEXT = 'Shop now at ' + SITE

post = json.load(open(sys.argv[1])); out = sys.argv[3]
def clean(t): return re.sub(r'\s+', ' ', re.sub(r'[^\x20-\x7E£€’‘“”–—]', '', t)).strip()
title = clean(post['title'])
price = clean(post.get('price') or '')
if not price:
    m = re.search(r'£\d[\d,]*(?:\.\d\d)?', post.get('message', '')); price = m.group(0) if m else ''

THEMES = ['maker', 'repair', 'audio', 'power', 'smarthome', 'tech']
def pick_theme(p):
    t = (p.get('title', '') + ' ' + p.get('link', '')).lower()
    if re.search(r'esp32|esp8266|arduino|raspberry|breadboard|sensor module|\bmodule\b|microscope|hak5|programmer|\bdiy\b|maker', t): return 'maker'
    if re.search(r'repair|screwdriver|solder|spudger|\bpry\b|tweezer|opening tool|\btools?\b|\blcd\b|screen assembly|flex|ribbon|earpiece|charging port|back glass|digitizer', t): return 'repair'
    if re.search(r'earbud|earphone|headphone|headset|speaker|\baudio\b|\bjack\b|microphone|\bmic\b|fm transmitter|\bradio\b|stereo|mp3', t): return 'audio'
    if re.search(r'power ?bank|charger|charging|\bcable\b|\blead\b|\busb\b|mah\b|adapter|\bplug\b|power station|solar|\bpd\b|gan\b|\bwatt|\d+ ?w\b', t): return 'power'
    if re.search(r'smart|wi-?fi|alexa|google home|home assistant|\bbulb\b|doorbell|\bcamera\b|tracker|find my|airtag|smart ?tag|faraday|signal blocker|key shield|rfid', t): return 'smarthome'
    return 'tech'
theme = sys.argv[4] if len(sys.argv) > 4 else pick_theme(post)
VARIANT = post.get('_variant', 'classic')   # 'hook' = price and the post's first line from the very start
HOOK = clean(post.get('_hook', ''))
EXTRAS = [x for x in post.get('_extras', []) if os.path.exists(x)]
rng = random.Random(11)

# ---------- cut the product out of its white background ----------
src = Image.open(sys.argv[2]).convert('RGB')
if max(src.size) > 1400: src.thumbnail((1400, 1400), Image.LANCZOS)
a = np.asarray(src).astype(np.int16)
white = (a.min(axis=2) > 232) & ((a.max(axis=2) - a.min(axis=2)) < 18)
lab, _ = ndimage.label(white)
edge = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
bgmask = np.isin(lab, list(edge))
alpha = Image.fromarray(((~bgmask) * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.6))
def eats_product(bg):
    # Products with white parts touching their own edge (e.g. a Union Jack towel): the cut-out would bite the white
    # stripes away. Spot it as "background" that has the product on all four sides (left, right, above and below).
    fg = ~bg[::2, ::2]
    if fg.sum() < 500: return False
    l = np.maximum.accumulate(fg, axis=1); r = np.maximum.accumulate(fg[:, ::-1], axis=1)[:, ::-1]
    u = np.maximum.accumulate(fg, axis=0); d = np.maximum.accumulate(fg[::-1], axis=0)[::-1]
    trapped = ~fg & l & r & u & d
    return trapped.sum() / fg.sum() > 0.03
if bgmask.mean() < 0.08 or eats_product(bgmask):   # not a clean white studio shot: show it on a white rounded card instead
    ys, xs = np.nonzero(~bgmask); c = src.copy()
    if len(ys):   # trim the empty white margins so the product fills the card
        m = int(max(ys.max() - ys.min(), xs.max() - xs.min()) * 0.06)
        c = c.crop((max(0, xs.min() - m), max(0, ys.min() - m), min(src.width, xs.max() + m), min(src.height, ys.max() + m)))
    c = c.resize((int(c.width * min(900 / c.width, 1100 / c.height)), int(c.height * min(900 / c.width, 1100 / c.height))), Image.LANCZOS); pad = 40
    card = Image.new('RGBA', (c.width + pad * 2, c.height + pad * 2), (0, 0, 0, 0))
    mk = Image.new('L', card.size, 0); ImageDraw.Draw(mk).rounded_rectangle((0, 0, card.width, card.height), 40, fill=255)
    base = Image.new('RGB', card.size, WHITE); base.paste(c, (pad, pad)); card.paste(base, (0, 0), mk)
    src = card.convert('RGB'); alpha = mk
print('  photo:', 'white card' if alpha is not None and src.mode == 'RGB' and getattr(alpha, 'size', None) == src.size and bgmask.mean() < 0.08 or eats_product(bgmask) else 'cut-out')
prod = src.convert('RGBA'); prod.putalpha(alpha)
prod = prod.crop(prod.getbbox())

# ---------- backgrounds (red, black and white), themed by product type ----------
def radial(size, cx, cy, r, color, strength):
    layer = Image.new('RGBA', size, (0, 0, 0, 0)); m_ = Image.new('L', size, 0)
    ImageDraw.Draw(m_).ellipse((cx - r, cy - r, cx + r, cy + r), fill=int(255 * strength))
    m_ = m_.filter(ImageFilter.GaussianBlur(r * 0.45))
    layer.paste(Image.new('RGBA', size, color + (255,)), (0, 0), m_); return layer

def vgrad(size, top, bot):
    g = np.linspace(0, 1, size[1])[:, None, None]
    arr = (np.array(top)[None, None, :] * (1 - g) + np.array(bot)[None, None, :] * g)
    return Image.fromarray(np.repeat(arr, size[0], axis=1).astype(np.uint8), 'RGB').convert('RGBA')

BW, BH = int(W * 1.2), int(H * 1.2)
def bokeh(img, n, cols, rmin, rmax, blur, amin=50, amax=150):
    layer = Image.new('RGBA', img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
    for _ in range(n):
        x = rng.randint(0, img.size[0]); y = rng.randint(0, img.size[1]); r = rng.randint(rmin, rmax)
        d.ellipse((x - r, y - r, x + r, y + r), fill=rng.choice(cols) + (rng.randint(amin, amax),))
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(blur)))

def lines_layer(draw_fn, blur=0, glow=None):
    l = Image.new('RGBA', (BW, BH), (0, 0, 0, 0)); draw_fn(ImageDraw.Draw(l))
    out_ = Image.new('RGBA', (BW, BH), (0, 0, 0, 0))
    if glow: out_.alpha_composite(l.filter(ImageFilter.GaussianBlur(glow)))
    out_.alpha_composite(l.filter(ImageFilter.GaussianBlur(blur)) if blur else l); return out_

def circuit(d, col, n=60, w=4):   # PCB-style traces with pads
    for _ in range(n):
        x, y = rng.randint(0, BW), rng.randint(0, BH); pts = [(x, y)]
        for _ in range(rng.randint(2, 5)):
            L = rng.randint(80, 260); dirn = rng.choice([(1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (1, -1)])
            x += dirn[0] * L; y += dirn[1] * L; pts.append((x, y))
        d.line(pts, fill=col, width=w, joint='curve')
        for p in (pts[0], pts[-1]):
            d.ellipse((p[0] - 9, p[1] - 9, p[0] + 9, p[1] + 9), outline=col, width=4)

def make_bg(th):
    bg = vgrad((BW, BH), (22, 6, 8), (4, 4, 5))
    if th == 'repair':
        bg.alpha_composite(lines_layer(lambda d: circuit(d, (215, 25, 32, 110), 70), glow=8))
        def screws(d):
            for _ in range(26):
                x, y, r = rng.randint(0, BW), rng.randint(0, BH), rng.randint(10, 22)
                d.ellipse((x - r, y - r, x + r, y + r), fill=(60, 60, 64, 160), outline=(150, 150, 155, 120), width=2)
                d.line((x - r * .6, y, x + r * .6, y), fill=(25, 25, 28, 200), width=3); d.line((x, y - r * .6, x, y + r * .6), fill=(25, 25, 28, 200), width=3)
        bg.alpha_composite(lines_layer(screws, blur=2))
    elif th == 'power':
        def bolts(d):
            for _ in range(9):
                x, y = rng.randint(0, BW), rng.randint(0, BH); pts = [(x, y)]
                for _ in range(7): x += rng.randint(-60, 60); y += rng.randint(50, 110); pts.append((x, y))
                d.line(pts, fill=(255, 90, 90, 150), width=5)
        bg.alpha_composite(lines_layer(bolts, glow=14))
        for k in range(6):
            r = 260 + k * 150
            bg.alpha_composite(lines_layer(lambda d, r=r: d.ellipse((BW / 2 - r, BH * .45 - r, BW / 2 + r, BH * .45 + r), outline=(215, 25, 32, 60), width=6), glow=10))
    elif th == 'smarthome':
        def home(d):
            cx, cy = BW / 2, BH * .44
            for k in range(1, 7):
                r = 140 * k; d.arc((cx - r, cy - r, cx + r, cy + r), 215, 325, fill=(255, 255, 255, 46), width=10)
            for _ in range(14):
                x, y, s = rng.randint(0, BW), rng.randint(0, BH), rng.randint(40, 90)
                d.line([(x - s, y), (x, y - s * .8), (x + s, y)], fill=(215, 25, 32, 120), width=5)
                d.rectangle((x - s * .7, y, x + s * .7, y + s * .9), outline=(215, 25, 32, 120), width=5)
        bg.alpha_composite(lines_layer(home, glow=10))
        bokeh(bg, 120, [(255, 255, 255), (215, 25, 32)], 4, 14, 6)
    elif th == 'audio':
        def waves(d):
            for k in range(7):
                yb = BH * (.2 + k * .1); pts = [(x, yb + 60 * math.sin(x / 90 + k) * math.sin(x / 400)) for x in range(0, BW + 20, 20)]
                d.line(pts, fill=(215, 25, 32, 70) if k % 2 else (255, 255, 255, 40), width=5)
        bg.alpha_composite(lines_layer(waves, glow=10))
    elif th == 'maker':
        def grid(d):
            for x in range(0, BW, 60): d.line((x, 0, x, BH), fill=(255, 255, 255, 16), width=1)
            for y in range(0, BH, 60): d.line((0, y, BW, y), fill=(255, 255, 255, 16), width=1)
            for x in range(0, BW, 240): d.line((x, 0, x, BH), fill=(255, 255, 255, 34), width=2)
            for y in range(0, BH, 240): d.line((0, y, BW, y), fill=(255, 255, 255, 34), width=2)
        bg.alpha_composite(lines_layer(grid))
        def chips(d):
            for _ in range(12):
                x, y, w_, h_ = rng.randint(0, BW), rng.randint(0, BH), rng.randint(90, 180), rng.randint(60, 120)
                d.rounded_rectangle((x, y, x + w_, y + h_), 8, outline=(215, 25, 32, 140), width=4)
                for k in range(6):
                    px = x + 12 + k * (w_ - 24) / 5
                    d.line((px, y - 16, px, y), fill=(215, 25, 32, 140), width=4); d.line((px, y + h_, px, y + h_ + 16), fill=(215, 25, 32, 140), width=4)
            circuit(d, (255, 255, 255, 40), 30, 3)
        bg.alpha_composite(lines_layer(chips, glow=6))
    else:   # general tech
        def streaks(d):
            for k in range(8):
                x = rng.randint(-400, BW); d.polygon([(x, 0), (x + 50, 0), (x + 650, BH), (x + 600, BH)], fill=(215, 25, 32, 30) if k % 2 else (255, 255, 255, 14))
        bg.alpha_composite(lines_layer(streaks, blur=22))
        bokeh(bg, 260, [(215, 25, 32), (255, 255, 255), (255, 90, 90)], 6, 30, 9)
    bg.alpha_composite(radial((BW, BH), BW // 2, int(BH * .46), 720, (215, 25, 32), .38))
    return bg

BG = make_bg(theme)

# ---------- particles ----------
class P: pass
parts = []
for _ in range(150):
    p = P(); p.x = rng.uniform(0, W); p.y = rng.uniform(-H, H); p.v = rng.uniform(-170, -50)
    p.sw = rng.uniform(0, 6.28); p.s = rng.uniform(4, 10); p.c = rng.choice([RED2, WHITE, WHITE, (255, 150, 150)])
    parts.append(p)

def draw_particles(im, t):
    layer = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
    glow = Image.new('RGBA', (W, H), (0, 0, 0, 0)); gd = ImageDraw.Draw(glow)
    for p in parts:
        y = (p.y + p.v * t) % (H + 200) - 100; x = p.x + 30 * math.sin(p.sw + t * 1.5)
        tw = .5 + .5 * math.sin(p.sw * 3 + t * 6); r = p.s * .35
        d.ellipse((x - r, y - r, x + r, y + r), fill=p.c + (int(255 * tw),))
        gd.ellipse((x - r * 4, y - r * 4, x + r * 4, y + r * 4), fill=RED + (int(120 * tw),))
    im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(6))); im.alpha_composite(layer)

def theme_motion(im, t):   # small live touches so the background never sits still
    if theme == 'audio':
        d = ImageDraw.Draw(im); n = 28; bw = W / n
        for k in range(n):
            h_ = 40 + 150 * abs(math.sin(t * 5 + k * .7) * math.sin(t * 1.3 + k * .31))
            d.rounded_rectangle((k * bw + 6, H - 300 - h_, (k + 1) * bw - 6, H - 300), 6, fill=(215, 25, 32, 120) if k % 3 else (255, 255, 255, 70))
    elif theme == 'power':
        pulse = .5 + .5 * math.sin(t * 4)
        im.alpha_composite(radial((W, H), W // 2, int(H * .45), 520, (255, 60, 60), .18 * pulse))

# ---------- text helpers ----------
def text_layer(text, f, fill, stroke=0, sc=(0, 0, 0)):
    tmp = ImageDraw.Draw(Image.new('RGBA', (1, 1)))
    l, t_, r, b = tmp.textbbox((0, 0), text, font=f, stroke_width=stroke)
    img = Image.new('RGBA', (r - l + 20, b - t_ + 20), (0, 0, 0, 0))
    ImageDraw.Draw(img).text((10 - l, 10 - t_), text, font=f, fill=fill, stroke_width=stroke, stroke_fill=sc)
    return img

def wrap(text, f, maxw, maxrows=3):
    d = ImageDraw.Draw(Image.new('RGBA', (1, 1))); rows, cur = [], ''
    for w_ in text.split():
        t_ = (cur + ' ' + w_).strip()
        if d.textlength(t_, font=f) <= maxw: cur = t_
        else: rows.append(cur); cur = w_
    if cur: rows.append(cur)
    if len(rows) > maxrows:
        rows = rows[:maxrows]; r = rows[-1]
        while d.textlength(r + '…', font=f) > maxw and ' ' in r: r = r.rsplit(' ', 1)[0]
        rows[-1] = r.rstrip(',;:–- ') + '…'
    return rows

def paste_a(im, layer, xy, a):
    if a <= 0: return
    if a < 1: layer = layer.copy(); layer.putalpha(layer.split()[3].point(lambda v: int(v * a)))
    im.alpha_composite(layer, (int(xy[0]), int(xy[1])))

# logo on a white card (the logo's black lettering needs a light background), strapline underneath
lg = Image.open(os.path.join(HERE, 'logo.png')).convert('RGBA'); lw = 560
lg = lg.resize((lw, int(lg.height * lw / lg.width)), Image.LANCZOS)
LOGO = Image.new('RGBA', (lw + 70, lg.height + 44), (0, 0, 0, 0))
ImageDraw.Draw(LOGO).rounded_rectangle((0, 0, LOGO.width - 1, LOGO.height - 1), 28, fill=WHITE + (255,))
LOGO.alpha_composite(lg, (35, 22))
STRAPL = text_layer(STRAP, font('SemiBold', 36), WHITE)
AD = Image.new('RGBA', (92, 52), (0, 0, 0, 0)); ImageDraw.Draw(AD).rounded_rectangle((0, 0, 91, 51), 12, fill=(0, 0, 0, 170), outline=WHITE + (200,), width=2)
ImageDraw.Draw(AD).text((46, 26), 'Ad', font=font('Bold', 30), fill=WHITE, anchor='mm')

fTitle = font('Bold', 50 if len(title) < 60 else 44)
title_rows = [text_layer(r, fTitle, WHITE) for r in wrap(title, fTitle, W - 170)]

def badge(txt):
    S = 300; b = Image.new('RGBA', (S + 40, S + 40), (0, 0, 0, 0)); d = ImageDraw.Draw(b)
    d.ellipse((20, 20, S + 20, S + 20), fill=RED + (255,), outline=WHITE, width=10)
    d.ellipse((40, 40, S, S), outline=(255, 255, 255, 120), width=2)
    f = font('Black', 92 if len(txt) <= 5 else 78 if len(txt) <= 6 else 64)
    d.text(((S + 40) / 2, (S + 40) / 2 + 4), txt, font=f, fill=WHITE, anchor='mm', stroke_width=2, stroke_fill=DARKRED)
    sh = Image.new('RGBA', b.size, (0, 0, 0, 0)); sh.putalpha(b.split()[3].filter(ImageFilter.GaussianBlur(14)).point(lambda v: int(v * .6)))
    o = Image.new('RGBA', (b.width + 20, b.height + 20), (0, 0, 0, 0)); o.alpha_composite(sh, (14, 16)); o.alpha_composite(b, (0, 0)); return o
BADGE = badge(price) if price else None

def cta_bar():
    bw, bh = 980, 124; b = vgrad((bw, bh), (235, 40, 46), (170, 14, 20))
    m_ = Image.new('L', (bw, bh), 0); ImageDraw.Draw(m_).rounded_rectangle((0, 0, bw, bh), 26, fill=255); b.putalpha(m_)
    d = ImageDraw.Draw(b); d.rounded_rectangle((0, 0, bw - 1, bh - 1), 26, outline=WHITE, width=4)
    f = font('Black', 44)
    while d.textlength(CTA_TEXT, font=f) > bw - 60: f = font('Black', f.size - 2)
    d.text((bw / 2, bh / 2), CTA_TEXT, font=f, fill=WHITE, anchor='mm')
    return b
CTA = cta_bar()

def chip(txt):   # the post's own first line ("Trending now", "Sunday pick"...) as a white pill
    f = font('Black', 52); d0 = ImageDraw.Draw(Image.new('RGBA', (1, 1)))
    while d0.textlength(txt.upper(), font=f) > W - 200: f = font('Black', f.size - 2)
    tw = int(d0.textlength(txt.upper(), font=f)); c = Image.new('RGBA', (tw + 80, 96), (0, 0, 0, 0)); d = ImageDraw.Draw(c)
    d.rounded_rectangle((0, 0, c.width - 1, c.height - 1), 48, fill=WHITE + (255,)); d.text((c.width / 2, 49), txt.upper(), font=f, fill=RED, anchor='mm'); return c
HOOKC = chip(HOOK) if HOOK and VARIANT == 'hook' else None

def card(path):   # an extra gallery photo, shown as it is on a white rounded card
    im_ = Image.open(path).convert('RGB'); im_.thumbnail((860, 980), Image.LANCZOS)
    c = Image.new('RGBA', (im_.width + 60, im_.height + 60), (0, 0, 0, 0)); m_ = Image.new('L', c.size, 0)
    ImageDraw.Draw(m_).rounded_rectangle((0, 0, c.width - 1, c.height - 1), 34, fill=255)
    w_ = Image.new('RGBA', c.size, WHITE + (255,)); w_.putalpha(m_); w_.paste(im_, (30, 30)); return w_
def plain_shot(path):   # only product photos on a plain white background: skips badges, logos and other graphics with words in them
    g = np.asarray(Image.open(path).convert('RGB').resize((200, 200))).astype(np.int16); m = 10
    border = np.concatenate([g[:m].reshape(-1, 3), g[-m:].reshape(-1, 3), g[:, :m].reshape(-1, 3), g[:, -m:].reshape(-1, 3)])
    return ((border.min(axis=1) > 225) & (np.ptp(border, axis=1) < 20)).mean() > 0.6
CARDS = []
for x in EXTRAS:
    try:
        if plain_shot(x): CARDS.append(card(x))
    except Exception: pass
ENDL = text_layer('Tap the link in the comments or our bio', font('SemiBold', 38), WHITE)

# product sizing + reflection + glow
TH = 900
pr = prod.resize((int(prod.width * TH / prod.height), TH), Image.LANCZOS)
if pr.width > 940: pr = prod.resize((940, int(prod.height * 940 / prod.width)), Image.LANCZOS)
refl = pr.transpose(Image.FLIP_TOP_BOTTOM)
ra = np.asarray(refl.split()[3]).astype(np.float32) * np.linspace(.3, 0, refl.height)[:, None]
refl.putalpha(Image.fromarray(ra.astype(np.uint8)))
gm = Image.new('L', (pr.width + 300, pr.height + 300), 0); gm.paste(pr.split()[3], (150, 150))
gm = gm.filter(ImageFilter.GaussianBlur(60)).point(lambda v: int(v * .85))
pglow = Image.new('RGBA', gm.size, (255, 60, 60, 255)); pglow.putalpha(gm)

def sweep(img, pos):
    band = Image.new('L', img.size, 0); d = ImageDraw.Draw(band)
    x = -img.width + pos * img.width * 3
    d.polygon([(x, img.height), (x + 120, img.height), (x + 120 + img.height * .5, 0), (x + img.height * .5, 0)], fill=140)
    band = band.filter(ImageFilter.GaussianBlur(25)); band = ImageChops.multiply(band, img.split()[3])
    hl = Image.new('RGBA', img.size, (255, 255, 255, 0)); hl.putalpha(band); o = img.copy(); o.alpha_composite(hl); return o

frames = tempfile.mkdtemp(); N = FPS * SECS
for i in range(N):
    t = i / FPS
    if t < 9.5:
        z = 1.0 + 0.06 * (t / 9.5); bw_, bh_ = int(W * z), int(H * z)
        bgc = BG.crop(((BW - bw_) // 2, (BH - bh_) // 2 + int(20 * t), (BW + bw_) // 2, (BH + bh_) // 2 + int(20 * t))).resize((W, H))
    else:
        bgc = BG.crop(((BW - W) // 2, (BH - H) // 2, (BW + W) // 2, (BH + H) // 2))
    im = bgc.copy(); im.alpha_composite(Image.new('RGBA', (W, H), (0, 0, 0, 60)))
    theme_motion(im, t)
    if t < 6.5:
        ta = ease(t / .4) if VARIANT == 'hook' else ease((t - .3) / .9); s = .84 + .12 * ease(t / 6.5) + .04 * (1 - ta)
        ps = pr.resize((int(pr.width * s), int(pr.height * s)), Image.LANCZOS)
        if 2.2 < t < 3.6: ps = sweep(ps, (t - 2.2) / 1.4)
        cx = W // 2; py = 470 + int(60 * (1 - ta)) + (TH - pr.height) // 2
        g2 = pglow.resize((int(pglow.width * s), int(pglow.height * s)))
        paste_a(im, g2, (cx - g2.width // 2, py - int(150 * s)), ta * (.6 + .25 * math.sin(t * 2.5)))
        paste_a(im, refl.resize(ps.size), (cx - ps.width // 2, py + ps.height - 4), ta)
        paste_a(im, ps, (cx - ps.width // 2, py), ta)
        draw_particles(im, t)
        paste_a(im, LOGO, ((W - LOGO.width) // 2, 70), ease(t / .5))
        if HOOKC: paste_a(im, HOOKC, ((W - HOOKC.width) // 2, 70 + LOGO.height + 20), ease(t / .3))
        else: paste_a(im, STRAPL, ((W - STRAPL.width) // 2, 70 + LOGO.height + 14), ease((t - .3) / .5))
        paste_a(im, AD, (40, 40), 1)
        if BADGE:
            bs = back((t - (0.15 if VARIANT == 'hook' else 1.6)) / .5)
            if bs > 0:
                b2 = BADGE.resize((max(1, int(BADGE.width * bs)), max(1, int(BADGE.height * bs))))
                paste_a(im, b2, (840 - b2.width // 2, 1220 - b2.height // 2), min(1, bs))
        ty2 = 1470
        for k, r in enumerate(title_rows):
            a_ = ease((t - (0.7 if VARIANT == 'hook' else 2.4) - k * .12) / .5)
            pill = Image.new('RGBA', (r.width + 50, r.height + 6), (0, 0, 0, 0)); ImageDraw.Draw(pill).rounded_rectangle((0, 0, pill.width, pill.height), 18, fill=(0, 0, 0, 165))
            paste_a(im, pill, ((W - pill.width) // 2, ty2 - 3), a_); paste_a(im, r, ((W - r.width) // 2, ty2), a_); ty2 += r.height + 10
        ca = ease((t - (1.4 if VARIANT == 'hook' else 3.2)) / .5); paste_a(im, CTA, ((W - CTA.width) // 2, H - 220 + int(60 * (1 - ca))), ca)
    elif t < 9.5 and CARDS:
        k = min(len(CARDS) - 1, int((t - 6.5) / (3.0 / len(CARDS)))); t0 = 6.5 + k * 3.0 / len(CARDS); u = (t - t0) / (3.0 / len(CARDS))
        c = CARDS[k]; z = .94 + .06 * u; cz = c.resize((int(c.width * z), int(c.height * z)), Image.LANCZOS)
        draw_particles(im, t)
        if k: pc = CARDS[k - 1]; paste_a(im, pc, ((W - pc.width) // 2, 330 + (1100 - pc.height) // 2), 1 - ease((t - t0) / .35))
        paste_a(im, cz, ((W - cz.width) // 2, 330 + (1100 - cz.height) // 2), ease((t - t0) / .35))
        paste_a(im, AD, (40, 40), 1)
        if BADGE: paste_a(im, BADGE, (W - BADGE.width - 30, 60), 1 if k else ease((t - 6.8) / .4))
        paste_a(im, CTA, ((W - CTA.width) // 2, H - 220), 1)
        if t > 9.1: im.alpha_composite(Image.new('RGBA', (W, H), (0, 0, 0, int(255 * ease((t - 9.1) / .4)))))
    elif t < 9.5:
        u = (t - 6.5) / 3.0
        zoom = 1.6 if pr.width < 800 else 1.35; ps = pr.resize((int(pr.width * zoom), int(pr.height * zoom)), Image.LANCZOS)
        if 7.4 < t < 8.6: ps = sweep(ps, (t - 7.4) / 1.2)
        top = int(200 - max(0, ps.height - H + 500) * ease(u)); left = (W - ps.width) // 2 + int(40 * math.sin(u * 3.14))
        paste_a(im, ps, (left, top), ease((t - 6.5) / .4))
        draw_particles(im, t)
        paste_a(im, AD, (40, 40), 1)
        if BADGE: paste_a(im, BADGE, (W - BADGE.width - 30, 60), ease((t - 6.8) / .4))
        paste_a(im, CTA, ((W - CTA.width) // 2, H - 220), 1)
        if t > 9.1: im.alpha_composite(Image.new('RGBA', (W, H), (0, 0, 0, int(255 * ease((t - 9.1) / .4)))))
    else:
        im.alpha_composite(Image.new('RGBA', (W, H), (0, 0, 0, 150)))
        draw_particles(im, t)
        paste_a(im, AD, (40, 40), 1)
        a_ = ease((t - 9.6) / .5)
        paste_a(im, LOGO, ((W - LOGO.width) // 2, 430), a_)
        paste_a(im, STRAPL, ((W - STRAPL.width) // 2, 430 + LOGO.height + 14), a_)
        if BADGE:
            bs = back((t - 9.9) / .5)
            if bs > 0:
                b2 = BADGE.resize((max(1, int(BADGE.width * bs)), max(1, int(BADGE.height * bs)))); paste_a(im, b2, ((W - b2.width) // 2, 950 - b2.height // 2), min(1, bs))
        ty2 = 1160
        for r in title_rows: paste_a(im, r, ((W - r.width) // 2, ty2), ease((t - 10.2) / .5)); ty2 += r.height + 6
        cy = max(ty2 + 40, 1440); paste_a(im, CTA, ((W - CTA.width) // 2, cy), ease((t - 10.5) / .5))
        paste_a(im, ENDL, ((W - ENDL.width) // 2, cy + CTA.height + 30), ease((t - 10.9) / .5))
    im.convert('RGB').save(f'{frames}/f{i:04d}.png', compress_level=1)

subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(FPS), '-i', f'{frames}/f%04d.png',
                '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo', '-shortest', '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
                '-preset', 'medium', '-crf', '23', '-maxrate', '2800k', '-bufsize', '5600k', '-g', '60', '-c:a', 'aac', '-b:a', '64k', '-movflags', '+faststart', out], check=True)
print('ok', theme, VARIANT, len(CARDS), 'extra photos |', title, '|', price)
