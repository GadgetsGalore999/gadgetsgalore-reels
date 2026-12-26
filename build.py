#!/usr/bin/env python3
"""Nightly: build the daily Gadgets Galore Reel for today and tomorrow (UK time)
from gadgets-galore.co.uk/shop/daily-post.json.

Every word on screen and in the voiceover comes from that post's own data (product name and price)
plus the shop's name, strapline and web address. Only in-stock products get a video (every day features
a product, Sundays and repair days included); if there's no video, the normal picture is posted.
Output: site/reels/<date>.mp4 and site/reels/<date>.json
"""
import json, os, re, subprocess, sys, hashlib, html, urllib.request, datetime, tempfile
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(HERE, 'site', 'reels'); os.makedirs(SITE, exist_ok=True)
BASE = os.environ.get('PAGES_URL', 'https://gadgetsgalore999.github.io/gadgetsgalore-reels')
FEED = os.environ.get('FEED_URL', 'https://gadgets-galore.co.uk/shop/daily-post.json')
MODEL = os.environ.get('KOKORO_DIR', os.path.join(HERE, 'model'))
VOICE = 'bf_emma:0.5,af_heart:0.5'
SIG_TAG = 'gg-reel1'   # the shop's worker uses the same tag when it checks a video matches the day's post
PREVIEW = '--force' in sys.argv
# Bump when the video's look changes, so today's and tomorrow's videos are rebuilt in the new style.
STYLE = '2'
UA = {'User-Agent': 'Mozilla/5.0 (compatible; GadgetsGaloreReels/1.0; +https://gadgets-galore.co.uk)', 'Accept': 'image/jpeg,image/*,application/json;q=0.9,*/*;q=0.5'}

def get(url, tries=6):
    import time, urllib.error
    for n in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r: return r.read()
        except urllib.error.HTTPError as e:
            print('  fetch', e.code, url.split('?')[0], '| server', e.headers.get('server'), '| cf-mitigated', e.headers.get('cf-mitigated'),
                  '| retry-after', e.headers.get('retry-after'), '|', e.read(300)[:300])
            if e.code not in (429, 500, 502, 503, 504) or n == tries - 1: raise
            time.sleep(int(e.headers.get('retry-after') or 0) or 15 * (n + 1))

def clean(t): return re.sub(r'\s+', ' ', re.sub(r'[^\x20-\x7E£€’‘“”–—]', '', t)).strip()

def say_price(p):
    m = re.search(r'£(\d+)(?:\.(\d\d))?', p)
    if not m: return ''
    pounds, pence = int(m.group(1)), int(m.group(2) or 0)
    return f"{pounds} pound{'s' if pounds != 1 else ''}" + (f" {pence}" if pence else '')

def speakable(t):
    t = re.sub(r'(\d+)\s?mAh\b', r'\1 milliamp hour', t, flags=re.I)
    t = re.sub(r'(\d+(?:\.\d+)?)\s?W\b', r'\1 watt', t)
    t = re.sub(r'(\d+)\s?mm\b', r'\1 millimetre', t); t = re.sub(r'(\d+)\s?cm\b', r'\1 centimetre', t)
    t = re.sub(r'(\d+)\s?m\b', r'\1 metre', t)
    t = re.sub(r'\bUSB[- ]?([AC])\b', r'U S B \1', t, flags=re.I); t = re.sub(r'\bUSB\b', 'U S B', t, flags=re.I)
    t = re.sub(r'\b(\d+)-in-(\d+)\b', r'\1 in \2', t, flags=re.I)
    t = re.sub(r'\bPD\b', 'P D', t); t = re.sub(r'\bLED\b', 'L E D', t); t = re.sub(r'\bRF\b', 'R F', t)
    t = re.sub(r'\bFM\b', 'F M', t); t = re.sub(r'\bGaN\b', 'gan', t)
    t = re.sub(r'\bQC\s?(\d)(?:\.0)?\b', r'Q C \1', t); t = t.replace('+', ' plus ')
    t = t.replace('&', ' and ').replace('–', ',').replace('/', ' ')
    return re.sub(r'\s+', ' ', t).strip()

def voiceover(post, out):
    import numpy as np, soundfile as sf
    from kokoro_onnx import Kokoro
    k = Kokoro(os.path.join(MODEL, 'kokoro.onnx'), os.path.join(MODEL, 'voices-v1.0.bin'))
    v = None
    for part in VOICE.split(','):
        n, w = part.split(':'); s = k.get_voice_style(n) * float(w); v = s if v is None else v + s
    name = speakable(clean(post['title']))
    short = ' '.join(name.split()[:8])
    cta = 'Shop now at gadgets galore dot co dot U K!'
    price = say_price(post.get('price', ''))
    tail = ([price + '.'] if price else []) + [cta]
    a = sr = None
    for speed, use in ((1.15, [name + '.'] + tail), (1.25, [name + '.'] + tail), (1.2, [short + '.'] + tail), (1.3, [short + '.'] + tail)):
        chunks = []
        for ln in use:
            a, sr = k.create(ln, voice=v, speed=speed, lang='en-gb')
            nz = np.nonzero(np.abs(a) > 0.003)[0]
            a = a[nz[0]:nz[-1] + 1] if len(nz) else a
            chunks += [a, np.zeros(int(sr * 0.14))]
        a = np.concatenate(chunks)
        if len(a) / sr <= 10.6: break
    a = a / (np.abs(a).max() + 1e-6) * 0.9
    sf.write(out, a, sr)
    return ' '.join(use)

# The ?src=... tracking tag on the post's link is left out, so tagging links never forces a new video (the worker does the same).
def sig_of(post): return hashlib.md5((re.sub(r'\?src=[a-z0-9-]+', '', post['message']) + '|' + post['photo'] + '|' + SIG_TAG).encode()).hexdigest()

def build(date, force=False):
    # A one-off video for a chosen product (preview runs only): the post comes from the CUSTOM_POST setting, not the feed.
    post = json.loads(os.environ['CUSTOM_POST']) if date.startswith('custom') else json.loads(get(f'{FEED}?date={date}'))
    if PREVIEW and not post.get('photo') and 'cdn.shopify.com' in post.get('image', ''):
        # Preview only, before the shop sends the new fields: the daily post only ever picks in-stock products.
        m = re.search(r', (£\d[\d,]*\.\d\d)\.', post.get('message', ''))
        if m: post.update(photo=post['image'], price=m.group(1), in_stock=True)
    if not post.get('photo') or post.get('in_stock') is not True or not post.get('price'):
        print(date, 'skip (no in-stock product today, the picture post is used)'); return
    sig = sig_of(post)
    meta_path = os.path.join(SITE, f'{date}.json'); mp4 = os.path.join(SITE, f'{date}.mp4')
    if not force and os.path.exists(meta_path) and json.load(open(meta_path)).get('sig') == sig and json.load(open(meta_path)).get('style') == STYLE and os.path.exists(mp4):
        print(date, 'unchanged'); return
    tmp = tempfile.mkdtemp()
    photo = os.path.join(tmp, 'photo.jpg'); open(photo, 'wb').write(get(post['photo']))
    # Extra photos: the product's own gallery on its shop page (data-big="..."), up to 2 besides the main photo.
    extras = []
    try:
        page = get(post['link'].split('?')[0]).decode('utf-8', 'replace')
        seen = {post['photo'].split('?')[0]}
        for u in re.findall(r'data-big="([^"]+)"', page):
            u = html.unescape(u)
            if u.split('?')[0] in seen or not u.startswith('https://'): continue
            seen.add(u.split('?')[0]); f = os.path.join(tmp, f'extra{len(extras) + 1}.jpg'); open(f, 'wb').write(get(u)); extras.append(f)
            if len(extras) == 2: break
    except Exception as e: print('  no extra photos:', type(e).__name__, e)
    # Test two openings on alternate days: 'hook' (price + the post's own first line straight away) or 'classic' (logo first).
    variant = 'hook' if date.startswith('custom') or datetime.date.fromisoformat(date).toordinal() % 2 == 0 else 'classic'
    first = clean(re.sub(r'^Ad \|\s*', '', post.get('message', '').split('\n')[0]))
    post2 = dict(post, _extras=extras, _variant=variant, _hook=first if 3 <= len(first) <= 40 else '')
    json.dump(post2, open(os.path.join(tmp, 'post.json'), 'w'))
    silent = os.path.join(tmp, 'v.mp4'); vo = os.path.join(tmp, 'vo.wav'); bed = os.path.join(tmp, 'bed.wav')
    subprocess.run([sys.executable, os.path.join(HERE, 'render.py'), os.path.join(tmp, 'post.json'), photo, silent], check=True)
    said = voiceover(post, vo)
    subprocess.run([sys.executable, os.path.join(HERE, 'music.py'), bed, '12'], check=True)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', silent, '-i', bed, '-i', vo, '-filter_complex',
        '[2:a]aresample=44100,adelay=600|600,volume=1.5,asplit=2[v1][v2];[1:a]volume=0.55[m];'
        '[m][v1]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=300[md];'
        '[md][v2]amix=inputs=2:normalize=0,alimiter=limit=0.95[a]',
        '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-t', '12', '-movflags', '+faststart', mp4], check=True)
    meta = {'date': date, 'sig': sig, 'video': f'{BASE}/reels/{date}.mp4', 'title': post.get('title', ''),
            'price': post.get('price', ''), 'link': post.get('link', ''), 'voiceover': said, 'style': STYLE, 'variant': variant, 'photos': 1 + len(extras),
            'built': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')}
    json.dump(meta, open(meta_path, 'w'), ensure_ascii=False, indent=1)
    print(date, 'built', post['title'], '|', os.path.getsize(mp4) // 1024, 'KB')
    return True

if __name__ == '__main__':
    today = datetime.datetime.now(ZoneInfo('Europe/London')).date()
    dates = [a for a in sys.argv[1:] if a[:2] == '20' or a.startswith('custom')] or [str(today), str(today + datetime.timedelta(days=1))]
    failed, changed = [], False
    for d in dates:
        try: changed = bool(build(d, force='--force' in sys.argv)) or changed
        except Exception as e:   # one bad day never stops the others; that day simply posts the picture
            print(d, 'FAILED', type(e).__name__, e); failed.append(d)
    if failed and len(failed) == len(dates): sys.exit(1)
    keep = {str(today + datetime.timedelta(days=x)) for x in range(-3, 8)}
    for f in os.listdir(SITE):
        if f[:10] not in keep and not f.startswith('custom'): os.remove(os.path.join(SITE, f)); changed = True
    # Tell the workflow whether there's anything new to publish (no new video = no Pages deploy).
    if os.environ.get('GITHUB_OUTPUT'):
        open(os.environ['GITHUB_OUTPUT'], 'a').write(f"changed={'true' if changed else 'false'}\n")
    print('changed' if changed else 'nothing new to publish')
