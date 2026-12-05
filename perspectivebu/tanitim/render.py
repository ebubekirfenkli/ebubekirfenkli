"""PerspectivEbu kanal tanıtım videosu — animatik ve grafik paket üretici.

Çıktılar (out/ altında):
  animatik_tanitim_9x16.mp4  : 57 sn, 1080x1920, altyazılı ön kurgu (zamanlama referansı)
  grafik_81il_harita.mp4     : Türkiye haritası + rota + "81 GÜNDE 81 İL" (temiz, altyazısız)
  grafik_dunya_rota.mp4      : Türkiye'den dünyaya geçiş + rota yayları
  grafik_final.mp4           : Marka finali (logo alanı boş bırakılır, orijinal logo kurguda eklenir)
  kelime_*.png               : ÜLKELER / KÜLTÜRLER / TARİH / COĞRAFYA / KEŞİF şeffaf yazı katmanları
  altyazi_tr.srt             : Türkçe altyazı

Kullanım: python3 render.py marka/karakter_referans.mp4 geo
geo klasörü: turkey.json ve world.json (Natural Earth / world-atlas verisinden).
"""
import json
import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
SS = 2  # süpersampling (kenar yumuşatma)
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
os.makedirs(OUT, exist_ok=True)

CHAR_VIDEO = sys.argv[1]
GEO = sys.argv[2]

# ---- Marka paleti -------------------------------------------------------
# Referans: elektrik mavisi poster estetiği. Derin lacivertten çivit-mavisine geçiş,
# camgöbeği ve mor ışık lekeleri, pembe vurgu, buz beyazı yazı. Logo renkleriyle
# (camgöbeği-pembe-mor) aynı aileden.
NAVY = (0x06, 0x0A, 0x2B)      # #060A2B  zemin
MIDNIGHT = (0x0E, 0x1F, 0x7A)  # #0E1F7A  zemin geçişi
ROYAL = (0x24, 0x48, 0xE8)     # #2448E8  elektrik mavisi
CYAN = (0x3F, 0xCB, 0xF5)      # #3FCBF5  camgöbeği
VIOLET = (0x7B, 0x5C, 0xF2)    # #7B5CF2  mor
PINK = (0xFF, 0x8E, 0xD3)      # #FF8ED3  pembe vurgu
ICE = (0xE2, 0xEB, 0xFF)       # #E2EBFF  buz beyazı (yazı)


def mix(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


BG = NAVY
BG2 = MIDNIGHT
LAND = mix(NAVY, MIDNIGHT, 0.85)
LAND_EDGE = mix(MIDNIGHT, CYAN, 0.35)
TR_FILL = ROYAL
ACCENT = PINK
TEXT = ICE
MUTED = mix(VIOLET, ICE, 0.5)

# ---- Yazı tipi ------------------------------------------------------------
# Gotham lisanslı bir fonttur. Lisanslı .otf dosyaları fonts/ klasörüne konursa
# otomatik kullanılır; yoksa geometrik yapısı en yakın açık lisanslı muadili
# Montserrat (SIL OFL) devreye girer.
FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
FONT_ROLES = {
    "black": ["Gotham-Black.otf", "Montserrat_900Black.ttf"],
    "bold": ["Gotham-Bold.otf", "Montserrat_700Bold.ttf"],
    "semibold": ["Gotham-Medium.otf", "Montserrat_600SemiBold.ttf"],
    "medium": ["Gotham-Book.otf", "Montserrat_500Medium.ttf"],
}


def font(role, size):
    for name in FONT_ROLES[role]:
        path = os.path.join(FONT_DIR, name)
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    raise FileNotFoundError(role)


USING_GOTHAM = os.path.exists(os.path.join(FONT_DIR, "Gotham-Black.otf"))


# ---- Yardımcılar -------------------------------------------------------
def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def seg(t, a, b):
    return 0.0 if t <= a else 1.0 if t >= b else (t - a) / (b - a)


def gradient_bg(w=W, h=H, top=BG2, bottom=BG):
    y = np.linspace(0, 1, h)[:, None]
    arr = (np.array(top)[None, None, :] * (1 - y[..., None]) + np.array(bottom)[None, None, :] * y[..., None])
    arr = np.repeat(arr, w, axis=1).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


def poster_bg(w=W, h=H, top=BG2, bottom=BG):
    """Dikey geçiş + yumuşak camgöbeği / mor / mavi ışık lekeleri (poster dokusu)."""
    base = np.array(gradient_bg(w, h, top, bottom)).astype(np.float32)
    sw, sh = max(8, w // 8), max(8, h // 8)
    orbs = [((0.80, 0.16), 0.42, CYAN, 0.30), ((0.18, 0.80), 0.50, VIOLET, 0.34), ((0.50, 0.48), 0.38, ROYAL, 0.22)]
    for (cx, cy), r, col, a in orbs:
        m = Image.new("L", (sw, sh), 0)
        ImageDraw.Draw(m).ellipse([(cx - r) * sw, cy * sh - r * sw, (cx + r) * sw, cy * sh + r * sw], fill=255)
        m = m.filter(ImageFilter.GaussianBlur(sw * 0.16)).resize((w, h), Image.BICUBIC)
        k = (np.array(m).astype(np.float32) / 255.0 * a)[..., None]
        base = base * (1 - k) + np.array(col, np.float32) * k
    return Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB")


BG_IMG = poster_bg()
BG_IMG_SS = poster_bg(W * SS, H * SS)
_BG_CACHE = {}


def cached_bg(top, bottom):
    key = (top, bottom)
    if key not in _BG_CACHE:
        _BG_CACHE[key] = poster_bg(W, H, top, bottom)
    return _BG_CACHE[key]


def tr_upper(s):
    """Türkçe büyük harf: i→İ, ı→I (Python'un upper() işlevi i'yi I yapar)."""
    return s.replace("i", "İ").replace("ı", "I").upper()


def draw_hud(d, top=150, bottom=H - 150, length=200, color=None, a=1.0):
    """Posterlerdeki ince çizgi + halka öğesi; yatayda tam ortada, üstte ve altta simetrik."""
    col = with_alpha(color or MUTED, 0.55 * a)
    r = 11
    for y, sgn in ((top, 1), (bottom, -1)):
        d.ellipse([W / 2 - r, y - r, W / 2 + r, y + r], outline=col, width=2)
        d.line([(W / 2, y + sgn * r), (W / 2, y + sgn * length)], fill=col, width=2)
        d.line([(W / 2 - 70, y), (W / 2 - r - 10, y)], fill=col, width=2)
        d.line([(W / 2 + r + 10, y), (W / 2 + 70, y)], fill=col, width=2)


def ink_width(draw, s, f, spacing=0):
    """Satırın mürekkep (görünen) genişliği ve sol kayması."""
    if not spacing:
        b = draw.textbbox((0, 0), s, font=f)
        return b[2] - b[0], b[0]
    x, left, right = 0.0, None, 0.0
    for ch in s:
        b = draw.textbbox((x, 0), ch, font=f)
        if ch != " ":
            left = b[0] if left is None else left
            right = b[2]
        x += draw.textlength(ch, font=f) + spacing
    return right - (left or 0), left or 0


def text_center(draw, cx, y, s, f, fill, spacing=0):
    """Satırı görünen harf kenarlarına göre tam ortalar (yan boşluk farkı simetriyi bozmaz)."""
    w, left = ink_width(draw, s, f, spacing)
    x = cx - w / 2 - left
    if spacing:
        for ch in s:
            draw.text((x, y), ch, font=f, fill=fill)
            x += draw.textlength(ch, font=f) + spacing
    else:
        draw.text((x, y), s, font=f, fill=fill)


_MEASURE = ImageDraw.Draw(Image.new("RGB", (8, 8)))


def fit_font(role, size, text, max_w, spacing=0):
    """Metin max_w'ye sığana kadar puntoyu küçültür (yan boşluklar eşit kalır)."""
    while size > 10:
        f = font(role, size)
        if ink_width(_MEASURE, text, f, spacing)[0] <= max_w:
            return f
        size -= 2
    return font(role, size)


def with_alpha(color, a):
    return tuple(int(c) for c in color) + (int(255 * max(0, min(1, a))),)


# ---- Coğrafya ----------------------------------------------------------
with open(os.path.join(GEO, "turkey.json")) as fh:
    TRJ = json.load(fh)
with open(os.path.join(GEO, "world.json")) as fh:
    WORLD = json.load(fh)

C39 = math.cos(math.radians(39))


def polys(geom):
    if geom["type"] == "Polygon":
        return [geom["coordinates"][0]]
    return [p[0] for p in geom["coordinates"]]


TR_POLYS = polys(TRJ["tr"]["geometry"])
NEAR_POLYS = [p for f in TRJ["near"] for p in polys(f["geometry"])]
def fix_antimeridian(ring):
    """180. meridyeni kesen halkaları (Rusya, Fiji) tek parçaya çevirir."""
    if any(abs(ring[i][0] - ring[i + 1][0]) > 180 for i in range(len(ring) - 1)):
        return [[lon + 360 if lon < 0 else lon, lat] for lon, lat in ring]
    return ring


WORLD_POLYS = [(f["properties"]["name"], fix_antimeridian(p)) for f in WORLD["features"]
               if f["properties"]["name"] != "Antarctica" for p in polys(f["geometry"])]

# Rota: batıdan doğuya, senaryodaki temalarla eşleşen şehirler (lon, lat)
CITIES = [
    ("Edirne", 26.56, 41.68), ("İstanbul", 28.98, 41.01), ("Bursa", 29.06, 40.19),
    ("İzmir", 27.14, 38.42), ("Denizli", 29.09, 37.78), ("Antalya", 30.71, 36.89),
    ("Konya", 32.49, 37.87), ("Ankara", 32.85, 39.93), ("Nevşehir", 34.71, 38.62),
    ("Adana", 35.32, 37.00), ("Mardin", 40.74, 37.31), ("Van", 43.38, 38.49),
    ("Erzurum", 41.27, 39.90), ("Trabzon", 39.72, 41.00), ("Samsun", 36.33, 41.29),
]
LABELED = {"İstanbul", "İzmir", "Ankara", "Nevşehir", "Adana", "Mardin", "Trabzon", "Van"}

# Dünya rotası hedefleri (sahne 2 / 4 ile eşleşir)
WORLD_DEST = [
    ("Japonya", 139.69, 35.69, "L"), ("İtalya", 12.50, 41.90, "BR"), ("İsviçre", 8.23, 46.82, "TL"),
    ("Kenya", 36.82, -1.29, "R"), ("Peru", -71.97, -13.53, "R"),
]
ANKARA = (32.85, 39.93)


class Cam:
    def __init__(self, lon0, lat0, k, cy=H * 0.46):
        self.lon0, self.lat0, self.k, self.cy = lon0, lat0, k, cy

    def p(self, lon, lat, ss=SS):
        x = W / 2 + (lon - self.lon0) * self.k * C39
        y = self.cy - (lat - self.lat0) * self.k
        return (x * ss, y * ss)


def draw_poly(d, cam, ring, fill, outline, width):
    pts = [cam.p(lon, lat) for lon, lat in ring]
    if len(pts) > 2:
        d.polygon(pts, fill=fill)
        if outline:
            d.line(pts + [pts[0]], fill=outline, width=width, joint="curve")


def route_points(cam, ss=SS):
    return [cam.p(lon, lat, ss) for _, lon, lat in CITIES]


def partial_polyline(pts, frac):
    """Polyline'ın baştan 'frac' oranındaki kısmı."""
    lens = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    total = sum(lens)
    target = total * frac
    out = [pts[0]]
    acc = 0
    for i, L in enumerate(lens):
        if acc + L >= target:
            r = (target - acc) / L if L else 0
            out.append((pts[i][0] + (pts[i + 1][0] - pts[i][0]) * r, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * r))
            return out, i
        out.append(pts[i + 1])
        acc += L
    return out, len(pts) - 1


def smooth(pts, n=8):
    """Catmull-Rom ile yumuşatılmış rota."""
    if len(pts) < 3:
        return pts
    P = [pts[0]] + pts + [pts[-1]]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for s in range(n):
            t = s / n
            t2, t3 = t * t, t * t * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            out.append((x, y))
    out.append(pts[-1])
    return out


# ---- Grafik 1: 81 GÜNDE 81 İL ------------------------------------------
SAFE_W = W - 2 * 80   # iki yanda eşit 80 px kenar boşluğu
F_TITLE = fit_font("black", 104 * SS, "81 GÜNDE 81 İL", SAFE_W * SS)
F_SUB = fit_font("medium", 40 * SS, "Türkiye'yi yeniden keşfetmeye hazır mısın?", SAFE_W * SS)
F_CITY = font("medium", 24 * SS)
F_COUNT = font("semibold", 30 * SS)


def frame_map81(t, dur=4.5):
    cam = Cam(35.2, 39.0, 54, cy=H * 0.47)
    # hafif yaklaşma
    cam.k *= 1.0 + 0.05 * ease(t / dur)
    im = BG_IMG_SS.copy()
    d = ImageDraw.Draw(im, "RGBA")
    a_map = ease(seg(t, 0, 0.6))
    for ring in NEAR_POLYS:
        draw_poly(d, cam, ring, with_alpha(LAND, 0.55 * a_map), with_alpha(LAND_EDGE, 0.35 * a_map), 1 * SS)
    for ring in TR_POLYS:
        draw_poly(d, cam, ring, with_alpha(TR_FILL, a_map), with_alpha(ACCENT, 0.55 * a_map), 2 * SS)

    # rota
    fr = ease(seg(t, 0.5, 3.4))
    pts = smooth(route_points(cam))
    if fr > 0:
        part, _ = partial_polyline(pts, fr)
        d.line(part, fill=with_alpha(ACCENT, 0.95), width=4 * SS, joint="curve")
        head = part[-1]
        r = 9 * SS
        d.ellipse([head[0] - r, head[1] - r, head[0] + r, head[1] + r], fill=with_alpha(ACCENT, 1))
    # şehir noktaları: rota geçtikçe yanar
    raw = route_points(cam)
    cum = [0]
    for i in range(len(raw) - 1):
        cum.append(cum[-1] + math.dist(raw[i], raw[i + 1]))
    for i, (name, lon, lat) in enumerate(CITIES):
        x, y = raw[i]
        lit = fr * cum[-1] >= cum[i] - 1
        r = (7 if lit else 4) * SS
        col = with_alpha(ACCENT if lit else MUTED, (1 if lit else 0.5) * a_map)
        d.ellipse([x - r, y - r, x + r, y + r], fill=col)
        if lit and name in LABELED:
            d.text((x + 12 * SS, y - 30 * SS), name, font=F_CITY, fill=with_alpha(TEXT, 0.9))

    # sayaç 01 → 81
    n = max(1, round(1 + 80 * fr))
    a_c = ease(seg(t, 0.5, 0.9))
    text_center(d, W * SS / 2, int(H * 0.61 * SS), f"İL {n:02d} / 81", F_COUNT, with_alpha(MUTED, a_c), spacing=4 * SS)

    # başlık
    a_t = ease_out(seg(t, 1.0, 1.7))
    dy = (1 - a_t) * 40 * SS
    text_center(d, W * SS / 2, int(H * 0.22 * SS + dy), "81 GÜNDE 81 İL", F_TITLE, with_alpha(TEXT, a_t))
    a_s = ease_out(seg(t, 1.5, 2.2))
    text_center(d, W * SS / 2, int(H * 0.22 * SS + 150 * SS), "Türkiye'yi yeniden keşfetmeye hazır mısın?", F_SUB, with_alpha(ACCENT, a_s))
    return im.resize((W, H), Image.LANCZOS)


# ---- Grafik 2: Türkiye'den dünyaya --------------------------------------
F_DEST = font("semibold", 26 * SS)


def frame_world(t, dur=3.5):
    z = ease(seg(t, 0.0, 1.8))
    k = math.exp(math.log(54) * (1 - z) + math.log(3.9) * z)
    lon0 = 35.2 * (1 - z) + 34.0 * z
    lat0 = 39.0 * (1 - z) + 18.0 * z
    cam = Cam(lon0, lat0, k, cy=H * 0.47)
    im = BG_IMG_SS.copy()
    d = ImageDraw.Draw(im, "RGBA")
    xmin, xmax = -W * 0.2 * SS, W * 1.2 * SS
    for name, ring in WORLD_POLYS:
        is_tr = name == "Turkey"
        # görünmeyen poligonları atla
        lons = [c[0] for c in ring]
        x1 = cam.p(min(lons), 0)[0]
        x2 = cam.p(max(lons), 0)[0]
        if x2 < xmin or x1 > xmax:
            continue
        draw_poly(d, cam, ring, TR_FILL if is_tr else LAND,
                  with_alpha(ACCENT, 0.7) if is_tr else with_alpha(LAND_EDGE, 0.5), (2 if is_tr else 1) * SS)
    # yaylar
    a0 = cam.p(*ANKARA)
    for i, (name, lon, lat, anc) in enumerate(WORLD_DEST):
        st = 1.4 + i * 0.22
        f = ease(seg(t, st, st + 1.0))
        if f <= 0:
            continue
        b = cam.p(lon, lat)
        mx, my = (a0[0] + b[0]) / 2, (a0[1] + b[1]) / 2
        lift = math.dist(a0, b) * 0.28
        ctrl = (mx, my - lift)
        n = 48
        m = max(2, int(n * f))
        pts = []
        for j in range(m + 1):
            u = j / n
            x = (1 - u) ** 2 * a0[0] + 2 * (1 - u) * u * ctrl[0] + u * u * b[0]
            y = (1 - u) ** 2 * a0[1] + 2 * (1 - u) * u * ctrl[1] + u * u * b[1]
            pts.append((x, y))
        d.line(pts, fill=with_alpha(ACCENT, 0.9), width=3 * SS, joint="curve")
        if f >= 1:
            r = 7 * SS
            d.ellipse([b[0] - r, b[1] - r, b[0] + r, b[1] + r], fill=with_alpha(ACCENT, 1))
            a_l = ease(seg(t, st + 1.0, st + 1.4))
            lab = tr_upper(name)
            tw = d.textlength(lab, font=F_DEST)
            off = {"R": (12, 4), "L": (-12 - tw / SS, 4), "BR": (10, 10), "TL": (-12 - tw / SS, -36)}[anc]
            d.text((b[0] + off[0] * SS, b[1] + off[1] * SS), lab, font=F_DEST, fill=with_alpha(TEXT, a_l))
    r = 8 * SS
    d.ellipse([a0[0] - r, a0[1] - r, a0[0] + r, a0[1] + r], fill=with_alpha(ACCENT, 1))
    return im.resize((W, H), Image.LANCZOS)


# ---- Kelime katmanları --------------------------------------------------
# Konuşmadaki sözcüklerin birebir karşılığı; her biri o sözcüğün söylendiği anda belirir.
# "o ülkenin şehirlerini, tarihini, kültürünü, geleneklerini ve görülmeye değer güzelliklerini"
# Zamanlar seslendirmenin enerji eğrisindeki hece boşluklarından ölçüldü.
KEYWORDS = ["ŞEHİRLER", "TARİH", "KÜLTÜR", "GELENEKLER", "GÜZELLİKLER"]
KW_ON = [24.70, 25.54, 26.30, 27.05, 28.95]      # sözcüğün belirdiği an
KW_CUTS = [23.9, 25.54, 26.30, 27.05, 28.95, 30.5]  # fotoğraf geçişleri (sözcükle aynı anda)
ASCII = {"ŞEHİRLER": "sehirler", "TARİH": "tarih", "KÜLTÜR": "kultur", "GELENEKLER": "gelenekler", "GÜZELLİKLER": "guzellikler"}
# Bütün başlıklar aynı puntoda: en uzun sözcük (GÜZELLİKLER) güvenli genişliğe göre belirler.


TRACK0, TRACK1 = 8, 20   # harf aralığı sahne boyunca yavaşça açılır (sinematik nefes)
F_WORD = fit_font("bold", 104, "GÜZELLİKLER", W - 2 * 110, spacing=TRACK1)


def word_layer(items, shadow=True):
    """Ortak başlık stili: kalın, geniş aralıklı, tam ortalı; altında çizgi yok.
    items: [(metin, y, alfa, harf_aralığı, renk)]"""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if shadow:  # fotoğraf üstünde okunurluk için yumuşak gölge
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ds = ImageDraw.Draw(sh)
        for txt, y, a, sp, _ in items:
            text_center(ds, W / 2, y + 3, txt, F_WORD, (*NAVY, int(150 * a)), spacing=sp)
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(16)))
    d = ImageDraw.Draw(im)
    for txt, y, a, sp, col in items:
        text_center(d, W / 2, y, txt, F_WORD, (*col, int(255 * a)), spacing=sp)
    return im


def track(u):
    return TRACK0 + (TRACK1 - TRACK0) * ease(max(0.0, min(1.0, u)))


def keyword_layer(word, a, lt, dur):
    return word_layer([(word, H * 0.40, a, track(lt / dur), TEXT)])


# ---- Grafik 3: Final ----------------------------------------------------
LOGO = Image.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "marka", "logo_seffaf.png")).convert("RGBA")
LOGO_W = W - 2 * 90   # iki yanda eşit boşluk
LOGO_IMG = LOGO.resize((LOGO_W, round(LOGO.height * LOGO_W / LOGO.width)), Image.LANCZOS)
FINAL_LINES = [
    ("DÜNYAYA BAŞKA BİR AÇIDAN BAK.", "semibold", 46, 3, "TEXT"),
    ("Bu yolculukta sen de bizimle ol!", "medium", 38, 0, "CYAN"),
    ("@perspectivebu", "semibold", 40, 1, "TEXT"),
    ("Instagram  ·  YouTube  ·  TikTok", "medium", 28, 3, "MUTED"),
]
FINAL_FONTS = [fit_font(r, sz, txt, SAFE_W, sp) for txt, r, sz, sp, _ in FINAL_LINES]
FINAL_GAPS = [110, 44, 96, 22]   # logo→slogan, slogan→çağrı, çağrı→kullanıcı adı, ad→platformlar


def final_layout():
    """Logo ve dört satır tek blok hâlinde dikeyde ortalanır; satırlar yatayda tam ortalı."""
    hs = [LOGO_IMG.height] + [f.getmetrics()[0] for f in FINAL_FONTS]
    total = sum(hs) + sum(FINAL_GAPS)
    y = H * 0.46 - total / 2
    ys = []
    for i, h in enumerate(hs):
        ys.append(y)
        y += h + (FINAL_GAPS[i] if i < len(FINAL_GAPS) else 0)
    return ys


FINAL_YS = final_layout()


def frame_final(t, placeholder=True, dur=10.0):
    colors = {"TEXT": TEXT, "CYAN": CYAN, "MUTED": MUTED}
    im = BG_IMG.copy().convert("RGBA")
    # logonun arkasında çivit-lavanta yumuşak ışık
    a_glow = ease(seg(t, 0, 1.4))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dg = ImageDraw.Draw(glow)
    cy = FINAL_YS[0] + LOGO_IMG.height / 2
    rr = 360 + 24 * ease(seg(t, 0, 6))
    dg.ellipse([W / 2 - rr, cy - rr * 0.7, W / 2 + rr, cy + rr * 0.7], fill=(*ROYAL, int(70 * a_glow)))
    glow = glow.filter(ImageFilter.GaussianBlur(110))
    im.alpha_composite(glow)
    draw_hud(ImageDraw.Draw(im, "RGBA"), a=a_glow)

    # logo: netleşerek ve hafifçe büyüyerek belirir (renk ve biçim değişmez)
    a_l = ease_out(seg(t, 0.2, 1.4))
    if a_l > 0:
        sc = 0.95 + 0.05 * a_l
        lw, lh = round(LOGO_IMG.width * sc), round(LOGO_IMG.height * sc)
        lg = LOGO_IMG.resize((lw, lh), Image.LANCZOS)
        blur = 6 * (1 - a_l)
        if blur > 0.3:
            lg = lg.filter(ImageFilter.GaussianBlur(blur))
        if a_l < 1:
            al = lg.getchannel("A").point(lambda v: int(v * a_l))
            lg.putalpha(al)
        im.alpha_composite(lg, (round(W / 2 - lw / 2), round(cy - lh / 2)))

    d = ImageDraw.Draw(im, "RGBA")
    starts = [1.5, 2.6, 3.6, 3.9]
    for i, ((txt, _, _, sp, col), f) in enumerate(zip(FINAL_LINES, FINAL_FONTS)):
        a = ease_out(seg(t, starts[i], starts[i] + 0.8))
        if a > 0:
            text_center(d, W / 2, FINAL_YS[i + 1] + (1 - a) * 20, txt, f, with_alpha(colors[col], a), spacing=sp)
    fade = ease(seg(t, dur - 0.8, dur))
    if fade > 0:
        d.rectangle([0, 0, W, H], fill=(*NAVY, int(255 * fade)))
    return im.convert("RGB")


# ---- Karakter klibi -----------------------------------------------------
# Karakterin yüzüne, saçına ve göz rengine dokunmadan sıcak amber ışığı paletle
# uyumlu soğuk tona çeker: gölgeler çivite, orta tonlar hafif maviye; ten tonu
# parlak alanlarda doğal kalır.
CHAR_GRADE = ("colorbalance=rs=-0.16:gs=-0.05:bs=0.22:rm=-0.07:gm=-0.02:bm=0.08:rh=-0.02:bh=0.03,"
              "eq=saturation=0.9:gamma=0.97")


def load_character_frames():
    """Karakter videosunu 9:16'ya kırpıp karelerini belleğe alır (8 sn, 30 fps)."""
    cw = 1080 * 9 // 16  # 607
    cmd = ["ffmpeg", "-v", "error", "-i", CHAR_VIDEO, "-vf",
           f"fps={FPS},crop={cw}:1080:880-{cw}/2:0,{CHAR_GRADE},scale={W}:{H}:flags=lanczos",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    n = len(raw) // (W * H * 3)
    return [Image.frombuffer("RGB", (W, H), raw[i * W * H * 3:(i + 1) * W * H * 3]) for i in range(n)]


CHAR = load_character_frames()


def frame_char(t, src_start, zoom0, zoom1, dur, cy=0.42):
    idx = min(len(CHAR) - 1, int((src_start + t) * FPS) % len(CHAR))
    im = CHAR[idx]
    z = zoom0 + (zoom1 - zoom0) * ease(t / dur)
    if z > 1.001:
        cw, ch = W / z, H / z
        cx, cyy = W / 2, H * cy
        box = (cx - cw / 2, max(0, cyy - ch / 2), cx + cw / 2, max(0, cyy - ch / 2) + ch)
        im = im.crop(tuple(int(v) for v in box)).resize((W, H), Image.LANCZOS)
    return im


# ---- Görüntü yer tutucuları (animatik) ----------------------------------
F_PH_T = font("semibold", 46)
F_PH_S = font("medium", 30)
F_TAG = font("semibold", 24)


def placeholder(title, sub, tag, t, tone=None):
    tone = tone or mix(NAVY, ROYAL, 0.3)
    top = mix(tone, VIOLET, 0.18)
    im = cached_bg(top, BG).convert("RGBA")
    d = ImageDraw.Draw(im, "RGBA")
    # ince çerçeve ve köşe işaretleri
    m, L = 60, 50
    for (x, y, sx, sy) in [(m, m, 1, 1), (W - m, m, -1, 1), (m, H - m, 1, -1), (W - m, H - m, -1, -1)]:
        d.line([(x, y), (x + L * sx, y)], fill=with_alpha(MUTED, 0.6), width=3)
        d.line([(x, y), (x, y + L * sy)], fill=with_alpha(MUTED, 0.6), width=3)
    text_center(d, W / 2, H * 0.15, tag, F_TAG, with_alpha(ACCENT, 1), spacing=3)
    text_center(d, W / 2, H * 0.15 + 50, title, F_PH_T, with_alpha(TEXT, 1))
    y = H * 0.15 + 120
    for line in sub:
        text_center(d, W / 2, y, line, F_PH_S, with_alpha(MUTED, 1))
        y += 44
    return im.convert("RGB")


# ---- Fotoğraf çekimleri (Ken Burns) -------------------------------------
GORSEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gorsel")
# ad: (odak x0, odak y0, odak x1, odak y1, zoom başlangıç, zoom bitiş)  — odak, kadraj merkezinin
# fotoğraftaki yeri (0–1). Yatay fotoğraflarda dikey kesit konunun üstüne oturtuldu.
PHOTOS = {
    "s1_dunya": (0.50, 0.55, 0.50, 0.52, 1.00, 1.22),
    "s2_kapadokya": (0.50, 0.55, 0.52, 0.52, 1.00, 1.08),
    "s2_istanbul": (0.36, 0.50, 0.40, 0.50, 1.04, 1.00),
    "s2_karadeniz": (0.72, 0.50, 0.76, 0.48, 1.00, 1.07),
    "s2_pamukkale": (0.50, 0.55, 0.50, 0.50, 1.06, 1.00),
    "s2_mardin": (0.50, 0.45, 0.50, 0.42, 1.08, 1.14),
    "s3_japonya": (0.55, 0.45, 0.58, 0.42, 1.00, 1.08),
    "s3_italya": (0.45, 0.45, 0.48, 0.45, 1.00, 1.06),
    "s3_isvicre": (0.62, 0.50, 0.58, 0.50, 1.00, 1.06),
    "s3_afrika": (0.52, 0.55, 0.48, 0.55, 1.06, 1.00),
    "s3_guney_amerika": (0.45, 0.60, 0.48, 0.56, 1.00, 1.08),
    "s4_fenerler": (0.50, 0.40, 0.52, 0.36, 1.00, 1.08),
    "s4_harita": (0.48, 0.50, 0.50, 0.48, 1.08, 1.00),
    "s4_ufuk": (0.55, 0.45, 0.52, 0.45, 1.00, 1.07),
}
HEADROOM = 1.25
_PHOTO_CACHE = {}


def grade_photo(im):
    """Fotoğrafı paletle buluşturan hafif renk düzenlemesi: gölgeler gece mavisine, parlak
    alanlar buz beyazına çok az kayar; doygunluk biraz düşer. Doğal renkler korunur."""
    a = np.asarray(im.convert("RGB")).astype(np.float32) / 255.0
    lum = (a * np.array([0.299, 0.587, 0.114], np.float32)).sum(axis=2, keepdims=True)
    a = lum + (a - lum) * 0.9
    sh = (1 - lum) ** 2 * 0.22
    hi = lum ** 3 * 0.08
    a = a * (1 - sh - hi) + np.array(MIDNIGHT, np.float32) / 255 * sh + np.array(ICE, np.float32) / 255 * hi
    return Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8), "RGB")


def photo_base(name):
    if name not in _PHOTO_CACHE:
        im = Image.open(os.path.join(GORSEL, name + ".jpg")).convert("RGB")
        sc = max(W / im.width, H / im.height) * HEADROOM
        im = im.resize((round(im.width * sc), round(im.height * sc)), Image.LANCZOS)
        _PHOTO_CACHE[name] = grade_photo(im)
    return _PHOTO_CACHE[name]


def frame_photo(name, lt, dur, darken=0.0):
    fx0, fy0, fx1, fy1, z0, z1 = PHOTOS[name]
    u = max(0.0, min(1.0, lt / dur))
    fx, fy, z = fx0 + (fx1 - fx0) * u, fy0 + (fy1 - fy0) * u, z0 + (z1 - z0) * u
    base = photo_base(name)
    cw, ch = W * HEADROOM / z, H * HEADROOM / z
    cx = min(max(fx * base.width, cw / 2), base.width - cw / 2)
    cy = min(max(fy * base.height, ch / 2), base.height - ch / 2)
    im = base.resize((W, H), Image.BICUBIC, box=(cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2))
    if darken > 0:  # üstüne büyük yazı gelen sahnelerde okunurluk için lacivert perde
        im = Image.blend(im, Image.new("RGB", (W, H), NAVY), darken)
    return im


# ---- Altyazı ------------------------------------------------------------
# Konuşma metni değiştirilmeden, doğal Türkçe tempoya (~2,3 kelime/sn) göre zamanlandı.
# Zamanlar seslendirme dosyasındaki (ses/seslendirme.mp3) duraklamalardan ölçüldü
# (ffmpeg silencedetect, -38 dB, 0,18 sn). Metin konuşmayla birebir aynıdır.
_SUB_RAW = [
    (0.05, 0.77, "Merhaba!"),
    (1.11, 5.81, "Hiç düşündün mü, şu kocaman dünyada | henüz keşfetmediğimiz ne kadar çok yer,"),
    (6.07, 7.95, "tanımadığımız ne kadar çok kültür"),
    (7.95, 10.60, "ve anlatılmayı bekleyen | ne kadar çok hikâye var?"),
    (10.92, 13.68, "İşte biz, tam da bunların | peşine düşüyoruz!"),
    (14.00, 19.20, "PerspectivEbu'da önce Türkiye'nin 81 ilini, | 81 günde birlikte keşfedeceğiz."),
    (19.45, 21.62, "Sonra rotamızı dünyaya çevireceğiz."),
    (21.86, 23.78, "Her gün yeni bir ülkeye konuk olacak;"),
    (24.01, 27.84, "o ülkenin şehirlerini, tarihini, | kültürünü, geleneklerini"),
    (28.03, 30.33, "ve görülmeye değer | güzelliklerini tanıyacağız."),
    (30.61, 31.81, "Bazen şaşıracağız,"),
    (31.99, 33.62, "bazen yeni şeyler öğreneceğiz,"),
    (33.86, 37.39, "bazen de kendimizi hiç bilmediğimiz | bir yerde hayal edeceğiz."),
    (37.70, 41.35, "Üstelik bütün bunları yaparken | yalnızca nereleri göreceğimizi değil,"),
    (41.64, 44.25, "oraları özel kılan | hikâyeleri de keşfedeceğiz."),
    (44.55, 46.22, "Hazırsan çantamızı hazırlayalım."),
    (46.48, 48.85, "Çünkü önümüzde | kocaman bir dünya var!"),
    (49.14, 50.78, "Benimle bu yolculuğa sen de katıl."),
    (51.06, 51.98, "PerspectivEbu."),
    (52.27, 54.10, "Dünyaya başka bir açıdan bak!"),
]
# Altyazı, konuşma bittikten sonra bir sonraki cümleye kadar (en fazla 0,3 sn) ekranda kalır.
SUBS = [(a, min(b + 0.3, _SUB_RAW[i + 1][0] - 0.04) if i + 1 < len(_SUB_RAW) else b + 0.6, s)
        for i, (a, b, s) in enumerate(_SUB_RAW)]
F_SUBT = font("semibold", 40)
SUB_MAX_W = W - 2 * 110


def split_balanced(text):
    """Uzun altyazıyı iki satıra, satır uzunlukları birbirine en yakın olacak noktadan böler.
    Metinde '|' varsa satır oradan kırılır (anlamı bölmemek için elle seçilmiş nokta)."""
    if "|" in text:
        return [p.strip() for p in text.split("|")]
    if ink_width(_MEASURE, text, F_SUBT)[0] <= SUB_MAX_W:
        return [text]
    words = text.split()
    best = None
    for i in range(1, len(words)):
        a, b = " ".join(words[:i]), " ".join(words[i:])
        wa, wb = ink_width(_MEASURE, a, F_SUBT)[0], ink_width(_MEASURE, b, F_SUBT)[0]
        # Simetri + anlam: noktalama sonrası bölmeyi tercih et, sayıyı sözcüğünden ayırma.
        bonus = 160 if a[-1] in ",;:" else 0
        penalty = 400 if words[i - 1].isdigit() else 0
        score = (max(wa, wb) > SUB_MAX_W, abs(wa - wb) - bonus + penalty)
        if best is None or score < best[0]:
            best = (score, [a, b])
    return best[1]


def write_srt(path):
    def ts(x):
        ms = int(round(x * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    with open(path, "w", encoding="utf-8") as fh:
        for i, (a, b, s) in enumerate(SUBS, 1):  # noqa: B007
            fh.write(f"{i}\n{ts(a)} --> {ts(b)}\n" + "\n".join(split_balanced(s)) + "\n\n")


def draw_subtitle(im, t):
    cur = [s for a, b, s in SUBS if a <= t < b]
    if not cur:
        return im
    im = im.convert("RGBA")
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    lines = split_balanced(cur[0])
    asc, desc = F_SUBT.getmetrics()
    lh, px, py = 58, 30, 16
    widest = max(ink_width(d, ln, F_SUBT)[0] for ln in lines)
    block_h = (len(lines) - 1) * lh + asc + desc
    # Reels/Shorts arayüzünün altında kalmaması için güvenli alan; blok y=1350 çevresinde ortalanır
    top = 1350 - block_h / 2
    d.rounded_rectangle([W / 2 - widest / 2 - px, top - py, W / 2 + widest / 2 + px, top + block_h + py],
                        radius=14, fill=(*NAVY, 185))
    for i, ln in enumerate(lines):
        text_center(d, W / 2, top + i * lh, ln, F_SUBT, (*TEXT, 255))
    im.alpha_composite(lay)
    return im.convert("RGB")


def draw_scene_tag(im, label):
    im = im.convert("RGBA")
    d = ImageDraw.Draw(im, "RGBA")
    d.text((60, 110), label, font=F_TAG, fill=(*MUTED, 200))
    return im.convert("RGB")


# ---- Encoder ------------------------------------------------------------
_rng = np.random.default_rng(7)
GRAIN = [_rng.normal(0, 6, (H, W, 1)).astype(np.int16) for _ in range(6)]


class Enc:
    n = 0

    def __init__(self, path):
        self.p = subprocess.Popen(
            ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
             "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-maxrate", "9M", "-bufsize", "18M", "-pix_fmt", "yuv420p",
             "-movflags", "+faststart", path], stdin=subprocess.PIPE)

    def put(self, im, grain=True):
        arr = np.asarray(im.convert("RGB"))
        if grain:
            g = GRAIN[Enc.n % len(GRAIN)]
            Enc.n += 1
            arr = np.clip(arr.astype(np.int16) + g, 0, 255).astype(np.uint8)
        self.p.stdin.write(arr.tobytes())

    def close(self):
        self.p.stdin.close()
        self.p.wait()


def crossfade(a, b, f):
    return Image.blend(a, b, ease(f)) if 0 < f < 1 else (b if f >= 1 else a)


# ---- Animatik zaman çizelgesi ------------------------------------------
TR_SHOTS = [
    ("Kapadokya", ["Sıcak hava balonları, gün doğumu", "drone, yavaş yükselme"]),
    ("İstanbul Boğazı", ["Tarihi yarımada siluetiyle", "altın saat, kıyıdan geniş açı"]),
    ("Karadeniz yaylaları", ["Sis içinde yeşil yamaçlar", "drone, ileri hareket"]),
    ("Pamukkale", ["Travertenler, mavi havuzlar", "alçak drone geçişi"]),
    ("Mardin", ["Taş sokaklar, Mezopotamya'ya bakış", "el kamerası, yürüyüş"]),
]
WORLD_SHOTS = [
    ("Japonya", ["Geleneksel sokak, fenerler", "akşam, yavaş kaydırma"]),
    ("İtalya", ["Tarihi şehir, kubbeler ve çatılar", "gün batımı, drone"]),
    ("İsviçre", ["Alp manzarası, göl ve dağ", "geniş açı, yavaş pan"]),
    ("Afrika", ["Savanda doğal yaşam", "teleobjektif, sıcak ışık"]),
    ("Güney Amerika", ["And Dağları / Machu Picchu", "drone, bulut üstü"]),
]
MOOD_SHOTS = [
    ("Şaşkınlık", ["Festival renkleri / fener şenliği", "yakın plan, yavaş çekim"]),
    ("Öğrenmek", ["Eski harita, pusula, kütüphane", "detay çekimi"]),
    ("Hayal", ["Bilinmeyen bir yolda ufka bakış", "arkadan, gün batımı"]),
]


TR_PHOTOS = ["s2_kapadokya", "s2_istanbul", "s2_karadeniz", "s2_pamukkale", "s2_mardin"]
# Fotoğraf, üstündeki sözcükle anlamca eşleşir: şehirler→İtalya, tarih→Machu Picchu,
# kültür→Japonya sokağı, gelenekler→fener festivali, güzellikler→İsviçre Alpleri.
WORLD_PHOTOS = ["s3_italya", "s3_guney_amerika", "s3_japonya", "s4_fenerler", "s3_isvicre"]
MOOD_PHOTOS = ["s3_afrika", "s4_harita", "s4_ufuk"]   # şaşıracağız / öğreneceğiz / hayal edeceğiz
VOICE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ses", "seslendirme.mp3")

# Sahne sınırları seslendirmeye göre (saniye). Her geçiş bir cümle sınırına denk gelir.
T_S1B = 4.0     # (kullanılmıyor) sunucu artık yalnızca davet bölümünde
T_S2A = 10.9    # "İşte biz" — Türkiye montajı
T_S2B = 14.0    # "PerspectivEbu'da önce Türkiye'nin 81 ilini" — harita
T_S3A = 19.4    # "Sonra rotamızı dünyaya çevireceğiz" — dünya rotası
T_S3B = 23.9    # "o ülkenin şehirlerini…" — dünya montajı + anahtar kelimeler
T_S4A = 30.5    # "Bazen şaşıracağız" — duygu montajı
T_S4B = 37.55   # "Üstelik…" — sunucu
T_S5 = 44.4     # "Hazırsan çantamızı hazırlayalım" — davet
T_S6 = 51.0     # "PerspectivEbu." — marka finali
FINAL_DUR = 9.0
TOTAL = T_S6 + FINAL_DUR   # 60 sn


# ---- S1: "yer / kültür / hikâye" — konuşmayla eşzamanlı alt alta açılan sözcükler ----
S1_WORDS = [("YER", 5.0), ("KÜLTÜR", 7.0), ("HİKÂYE", 9.2)]
S1_GAP = 160


def s1_words_layer(t):
    y0 = H * 0.40 - S1_GAP
    items = []
    for i, (w, ts) in enumerate(S1_WORDS):
        a = ease_out(seg(t, ts, ts + 0.4))
        if a > 0:
            items.append((w, y0 + i * S1_GAP + (1 - a) * 20, a, track((t - ts) / 3.0), TEXT))
    return word_layer(items)


# ---- S4b: "nereleri değil, hikâyeleri" — tipografik geçiş ----
def frame_stories(lt):
    t = T_S4B + lt
    im = BG_IMG.copy().convert("RGBA")
    draw_hud(ImageDraw.Draw(im), a=ease(seg(lt, 0, 0.5)))
    items = []
    a1 = ease_out(seg(t, 37.75, 38.2))
    dim = ease(seg(t, 40.9, 41.6))           # "değil" söylenirken geri çekilir
    if a1 > 0:
        col = tuple(int(TEXT[k] + (MUTED[k] - TEXT[k]) * dim) for k in range(3))
        items.append(("NERELER", H * 0.34 + (1 - a1) * 20, a1 * (1 - 0.5 * dim), track((t - 37.75) / 6.5), col))
    a2 = ease_out(seg(t, 41.7, 42.15))
    if a2 > 0:
        items.append(("HİKÂYELER", H * 0.34 + 170 + (1 - a2) * 20, a2, track((t - 41.7) / 2.7), TEXT))
    im.alpha_composite(word_layer(items, shadow=False))
    return im.convert("RGB")


def build_animatic():
    path = os.path.join(OUT, "tanitim_taslak_9x16.mp4")
    silent = path.replace(".mp4", "_sessiz.mp4")
    enc = Enc(silent)
    n = int(TOTAL * FPS)
    tr_step = (T_S2B - T_S2A) / len(TR_PHOTOS)
    for i in range(n):
        t = i / FPS
        if t < T_S2A:  # S1 — uzaydan Dünya; "yer / kültür / hikâye" sözcükleri
            im = frame_photo("s1_dunya", t, T_S2A, darken=0.34 * ease(seg(t, 4.4, 5.0)))
            if t >= S1_WORDS[0][1]:
                im = im.convert("RGBA")
                im.alpha_composite(s1_words_layer(t))
                im = im.convert("RGB")
            tag = "S1"
        elif t < T_S2B:  # S2a — Türkiye hızlı montajı
            k = min(len(TR_PHOTOS) - 1, int((t - T_S2A) / tr_step))
            im = frame_photo(TR_PHOTOS[k], (t - T_S2A) - k * tr_step, tr_step)
            tag = "S2 · 0:11"
        elif t < T_S3A:  # S2b — 81 GÜNDE 81 İL haritası
            im = frame_map81(t - T_S2B)
            tag = "S2 · HARİTA"
        elif t < T_S3B:  # S3a — Türkiye'den dünyaya
            im = frame_world(t - T_S3A)
            tag = "S3 · 0:19"
        elif t < T_S4A:  # S3b — dünya montajı + anahtar kelimeler
            k = max(i for i in range(len(KEYWORDS)) if t >= KW_CUTS[i])
            lt, dur = t - KW_CUTS[k], KW_CUTS[k + 1] - KW_CUTS[k]
            im = frame_photo(WORLD_PHOTOS[k], lt, dur, darken=0.32)
            on = KW_ON[k] - KW_CUTS[k]
            a = ease_out(seg(lt, on, on + 0.2)) * (1 - ease(seg(lt, dur - 0.12, dur)))
            im = im.convert("RGBA")
            im.alpha_composite(keyword_layer(KEYWORDS[k], a, lt - on, dur - on))
            im = im.convert("RGB")
            tag = "S3 · ANAHTAR KELİMELER"
        elif t < T_S4B:  # S4a — şaşıracağız / öğreneceğiz / hayal edeceğiz
            bounds = [T_S4A, 31.9, 33.75, T_S4B]
            k = 0 if t < bounds[1] else 1 if t < bounds[2] else 2
            im = frame_photo(MOOD_PHOTOS[k], t - bounds[k], bounds[k + 1] - bounds[k])
            if k > 0 and t - bounds[k] < 0.25:  # yumuşak geçiş
                prev = frame_photo(MOOD_PHOTOS[k - 1], bounds[k] - bounds[k - 1], bounds[k] - bounds[k - 1])
                im = crossfade(prev, im, (t - bounds[k]) / 0.25)
            tag = "S4 · 0:30"
        elif t < T_S5:  # S4b — "nereleri değil, hikâyeleri" tipografisi
            im = frame_stories(t - T_S4B)
            tag = "S4 · HİKÂYELER"
        elif t < T_S6:  # S5 — davet; sunucu klibi videoda yalnızca burada, bir kez oynar
            im = frame_char(t - T_S5, 0.0, 1.0, 1.1, T_S6 - T_S5, cy=0.44)
            tag = "S5 · DAVET"
        else:  # S6 — marka finali
            ft = t - T_S6
            im = frame_final(ft, dur=FINAL_DUR)
            if ft < 0.6:
                im = crossfade(frame_char(T_S6 - T_S5, 0.0, 1.1, 1.1, 1, cy=0.44), im, ft / 0.6)
            tag = "S6 · 0:51 · FİNAL"
        if t < T_S6:  # finalde marka adı ve slogan zaten ekranda yazılı; altyazı tekrar etmez
            im = draw_subtitle(im, t)
        enc.put(im)
        if i % 300 == 0:
            print(f"animatik {t:5.1f}s", flush=True)
    enc.close()
    # seslendirmeyi ekle (müzik henüz yok)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", silent, "-i", VOICE, "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-af", "apad", "-t", str(TOTAL),
                    "-movflags", "+faststart", path], check=True)
    os.remove(silent)


def build_clean_graphics():
    enc = Enc(os.path.join(OUT, "grafik_81il_harita.mp4"))
    for i in range(int(4.5 * FPS)):
        enc.put(frame_map81(i / FPS))
    for _ in range(int(0.5 * FPS)):  # kurgu payı
        enc.put(frame_map81(4.5))
    enc.close()
    enc = Enc(os.path.join(OUT, "grafik_dunya_rota.mp4"))
    for i in range(int(4.0 * FPS)):
        enc.put(frame_world(i / FPS))
    enc.close()
    enc = Enc(os.path.join(OUT, "grafik_final.mp4"))
    for i in range(int(10.0 * FPS)):
        enc.put(frame_final(i / FPS, placeholder=True))
    enc.close()
    for i, w in enumerate(KEYWORDS):
        keyword_layer(w, 1.0, 1.0, 1.0).save(os.path.join(OUT, f"kelime_{i + 1}_{ASCII[w]}.png"))


if __name__ == "__main__":
    write_srt(os.path.join(OUT, "altyazi_tr.srt"))
    # hızlı önizleme kareleri
    if os.environ.get("PREVIEW"):
        frame_map81(4.0).save(os.path.join(OUT, "pv_map.png"))
        frame_world(3.4).save(os.path.join(OUT, "pv_world.png"))
        frame_final(6.0).save(os.path.join(OUT, "pv_final.png"))
        im = placeholder(*WORLD_SHOTS[1], "SAHNE 3 · DÜNYA", 0).convert("RGBA")
        im.alpha_composite(keyword_layer("KÜLTÜRLER"))
        draw_subtitle(im.convert("RGB"), 23.0).save(os.path.join(OUT, "pv_kw.png"))
        draw_subtitle(frame_char(2, 0, 1.18, 1.18, 1), 6.0).save(os.path.join(OUT, "pv_char.png"))
        sys.exit(0)
    if not os.environ.get("ONLY_ANIMATIC"):
        build_clean_graphics()
    build_animatic()
    print("bitti")
