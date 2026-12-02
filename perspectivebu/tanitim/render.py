"""PerspectivEbu kanal tanıtım videosu — animatik ve grafik paket üretici.

Çıktılar (out/ altında):
  animatik_tanitim_9x16.mp4  : 57 sn, 1080x1920, altyazılı ön kurgu (zamanlama referansı)
  grafik_81il_harita.mp4     : Türkiye haritası + rota + "81 GÜNDE 81 İL" (temiz, altyazısız)
  grafik_dunya_rota.mp4      : Türkiye'den dünyaya geçiş + rota yayları
  grafik_final.mp4           : Marka finali (logo alanı boş bırakılır, orijinal logo kurguda eklenir)
  kelime_*.png               : ÜLKELER / KÜLTÜRLER / TARİH / COĞRAFYA / KEŞİF şeffaf yazı katmanları
  altyazi_tr.srt             : Türkçe altyazı

Kullanım: python3 render.py <karakter_video.mp4> <geo_klasoru>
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
BG = (13, 18, 28)          # koyu lacivert-antrasit
BG2 = (22, 30, 46)
LAND = (34, 45, 66)
LAND_EDGE = (70, 88, 118)
TR_FILL = (44, 58, 84)
ACCENT = (232, 163, 61)    # sıcak amber (karakterin ışığıyla uyumlu)
TEXT = (242, 237, 228)
MUTED = (150, 160, 178)

FD = "/usr/share/fonts/opentype/inter/"


def font(name, size):
    return ImageFont.truetype(FD + name, size)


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


BG_IMG = gradient_bg()
BG_IMG_SS = gradient_bg(W * SS, H * SS)


def text_center(draw, cx, y, s, f, fill, spacing=0):
    if spacing:
        widths = [draw.textlength(ch, font=f) for ch in s]
        total = sum(widths) + spacing * (len(s) - 1)
        x = cx - total / 2
        for ch, wd in zip(s, widths):
            draw.text((x, y), ch, font=f, fill=fill)
            x += wd + spacing
    else:
        wd = draw.textlength(s, font=f)
        draw.text((cx - wd / 2, y), s, font=f, fill=fill)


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
F_TITLE = font("InterDisplay-Black.otf", 104 * SS)
F_SUB = font("InterDisplay-Medium.otf", 40 * SS)
F_CITY = font("Inter-Medium.otf", 24 * SS)
F_COUNT = font("InterDisplay-SemiBold.otf", 30 * SS)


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
    text_center(d, W * SS / 2, int(H * 0.22 * SS + 140 * SS), "Türkiye'yi yeniden keşfetmeye hazır mısın?", F_SUB, with_alpha(ACCENT, a_s))
    return im.resize((W, H), Image.LANCZOS)


# ---- Grafik 2: Türkiye'den dünyaya --------------------------------------
F_DEST = font("Inter-SemiBold.otf", 26 * SS)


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
            lab = name.upper()
            tw = d.textlength(lab, font=F_DEST)
            off = {"R": (12, 4), "L": (-12 - tw / SS, 4), "BR": (10, 10), "TL": (-12 - tw / SS, -36)}[anc]
            d.text((b[0] + off[0] * SS, b[1] + off[1] * SS), lab, font=F_DEST, fill=with_alpha(TEXT, a_l))
    r = 8 * SS
    d.ellipse([a0[0] - r, a0[1] - r, a0[0] + r, a0[1] + r], fill=with_alpha(ACCENT, 1))
    return im.resize((W, H), Image.LANCZOS)


# ---- Kelime katmanları --------------------------------------------------
KEYWORDS = ["ÜLKELER", "KÜLTÜRLER", "TARİH", "COĞRAFYA", "KEŞİF"]
ASCII = {"ÜLKELER": "ulkeler", "KÜLTÜRLER": "kulturler", "TARİH": "tarih", "COĞRAFYA": "cografya", "KEŞİF": "kesif"}
F_KEY = font("InterDisplay-Black.otf", 132)


def keyword_layer(word, a=1.0, dy=0):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # okunurluk için yumuşak gölge
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ds = ImageDraw.Draw(sh)
    text_center(ds, W / 2, H * 0.40 + dy + 4, word, F_KEY, (0, 0, 0, int(150 * a)), spacing=6)
    sh = sh.filter(ImageFilter.GaussianBlur(14))
    im.alpha_composite(sh)
    text_center(d, W / 2, H * 0.40 + dy, word, F_KEY, (*TEXT, int(255 * a)), spacing=6)
    bw = 90
    d.rectangle([W / 2 - bw / 2, H * 0.40 + dy + 172, W / 2 + bw / 2, H * 0.40 + dy + 178], fill=(*ACCENT, int(255 * a)))
    return im


# ---- Grafik 3: Final ----------------------------------------------------
F_SLOGAN = font("InterDisplay-SemiBold.otf", 50)
F_BRAND = font("InterDisplay-Bold.otf", 64)
F_CTA = font("InterDisplay-Medium.otf", 40)
F_FOLLOW = font("Inter-Medium.otf", 30)
F_PH = font("Inter-Medium.otf", 26)


def frame_final(t, placeholder=True):
    im = BG_IMG.copy().convert("RGBA")
    d = ImageDraw.Draw(im, "RGBA")
    # yumuşak amber ışık halkası
    a_glow = ease(seg(t, 0, 1.2))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dg = ImageDraw.Draw(glow)
    rr = 330 + 20 * ease(seg(t, 0, 6))
    dg.ellipse([W / 2 - rr, H * 0.36 - rr, W / 2 + rr, H * 0.36 + rr], fill=(*ACCENT, int(40 * a_glow)))
    glow = glow.filter(ImageFilter.GaussianBlur(90))
    im.alpha_composite(glow)
    d = ImageDraw.Draw(im, "RGBA")

    # logo alanı (orijinal logo kurguda bu alana yerleşir)
    a_l = ease_out(seg(t, 0.3, 1.3))
    if placeholder and a_l > 0:
        s = 420
        x0, y0 = W / 2 - s / 2, H * 0.36 - s / 2
        d.rounded_rectangle([x0, y0, x0 + s, y0 + s], radius=24, outline=with_alpha(MUTED, 0.6 * a_l), width=3)
        text_center(d, W / 2, H * 0.36 - 34, "ORİJİNAL LOGO", F_PH, with_alpha(MUTED, a_l))
        text_center(d, W / 2, H * 0.36 + 6, "bu alana yerleşir", F_PH, with_alpha(MUTED, 0.7 * a_l))

    a_s = ease_out(seg(t, 1.4, 2.2))
    text_center(d, W / 2, H * 0.36 + 290 + (1 - a_s) * 24, "DÜNYAYA BAŞKA BİR AÇIDAN BAK.", F_SLOGAN, with_alpha(TEXT, a_s), spacing=2)
    a_b = ease_out(seg(t, 2.4, 3.2))
    text_center(d, W / 2, H * 0.36 + 380 + (1 - a_b) * 24, "PerspectivEbu", F_BRAND, with_alpha(ACCENT, a_b))
    a_c = ease_out(seg(t, 3.4, 4.2))
    text_center(d, W / 2, H * 0.36 + 480 + (1 - a_c) * 24, "Bu yolculukta sen de bizimle ol!", F_CTA, with_alpha(TEXT, 0.92 * a_c))
    a_f = ease_out(seg(t, 4.6, 5.4))
    text_center(d, W / 2, H * 0.36 + 590, "Instagram  ·  YouTube  —  Takip et", F_FOLLOW, with_alpha(MUTED, a_f), spacing=1)
    # sona doğru siyaha yumuşak kararma
    fade = ease(seg(t, 9.2, 10.0))
    if fade > 0:
        d.rectangle([0, 0, W, H], fill=(0, 0, 0, int(255 * fade)))
    return im.convert("RGB")


# ---- Karakter klibi -----------------------------------------------------
def load_character_frames():
    """Karakter videosunu 9:16'ya kırpıp karelerini belleğe alır (8 sn, 30 fps)."""
    cw = 1080 * 9 // 16  # 607
    cmd = ["ffmpeg", "-v", "error", "-i", CHAR_VIDEO, "-vf",
           f"fps={FPS},crop={cw}:1080:880-{cw}/2:0,scale={W}:{H}:flags=lanczos",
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
F_PH_T = font("InterDisplay-SemiBold.otf", 46)
F_PH_S = font("Inter-Regular.otf", 30)
F_TAG = font("Inter-SemiBold.otf", 24)


def placeholder(title, sub, tag, t, tone=(30, 40, 58)):
    top = tuple(min(255, c + 14) for c in tone)
    im = gradient_bg(W, H, top, BG).convert("RGBA")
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


# ---- Altyazı ------------------------------------------------------------
# Konuşma metni değiştirilmeden, doğal Türkçe tempoya (~2,3 kelime/sn) göre zamanlandı.
SUBS = [
    (0.6, 2.0, "Merhaba!"),
    (2.0, 5.6, "Hiç düşündün mü, şu kocaman dünyada\nhenüz keşfetmediğimiz ne kadar çok yer,"),
    (5.6, 7.8, "tanımadığımız ne kadar çok kültür"),
    (7.8, 10.3, "ve anlatılmayı bekleyen\nne kadar çok hikâye var?"),
    (10.5, 12.8, "İşte biz, tam da bunların peşine düşüyoruz!"),
    (13.0, 17.0, "PerspectivEbu'da önce Türkiye'nin 81 ilini,\n81 günde birlikte keşfedeceğiz."),
    (17.3, 19.6, "Sonra rotamızı dünyaya çevireceğiz."),
    (19.8, 22.4, "Her gün yeni bir ülkeye konuk olacak;"),
    (22.4, 25.4, "o ülkenin şehirlerini, tarihini, kültürünü,"),
    (25.4, 28.2, "geleneklerini ve görülmeye değer\ngüzelliklerini tanıyacağız."),
    (28.6, 30.6, "Bazen şaşıracağız,"),
    (30.6, 32.3, "bazen yeni şeyler öğreneceğiz,"),
    (32.3, 34.8, "bazen de kendimizi hiç bilmediğimiz\nbir yerde hayal edeceğiz."),
    (35.2, 37.7, "Üstelik bütün bunları yaparken\nyalnızca nereleri göreceğimizi değil,"),
    (37.7, 40.2, "oraları özel kılan hikâyeleri de keşfedeceğiz."),
    (40.6, 42.4, "Hazırsan çantamızı hazırlayalım."),
    (42.4, 44.8, "Çünkü önümüzde kocaman bir dünya var!"),
    (45.2, 47.2, "Benimle bu yolculuğa sen de katıl."),
    (47.6, 48.8, "PerspectivEbu."),
    (48.8, 51.0, "Dünyaya başka bir açıdan bak!"),
]
F_SUBT = font("Inter-SemiBold.otf", 42)


def write_srt(path):
    def ts(x):
        ms = int(round(x * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    with open(path, "w", encoding="utf-8") as fh:
        for i, (a, b, s) in enumerate(SUBS, 1):
            fh.write(f"{i}\n{ts(a)} --> {ts(b)}\n{s}\n\n")


def draw_subtitle(im, t):
    cur = [s for a, b, s in SUBS if a <= t < b]
    if not cur:
        return im
    im = im.convert("RGBA")
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    lines = cur[0].split("\n")
    lh = 56
    # Reels/Shorts arayüzünün altında kalmaması için güvenli alan: y ~ 1300-1450
    y0 = 1330 - (len(lines) - 1) * lh / 2
    for i, line in enumerate(lines):
        wd = d.textlength(line, font=F_SUBT)
        x, y = W / 2 - wd / 2, y0 + i * lh
        d.rounded_rectangle([x - 18, y - 6, x + wd + 18, y + 52], radius=10, fill=(0, 0, 0, 150))
        d.text((x, y), line, font=F_SUBT, fill=(*TEXT, 255))
    im.alpha_composite(lay)
    return im.convert("RGB")


def draw_scene_tag(im, label):
    im = im.convert("RGBA")
    d = ImageDraw.Draw(im, "RGBA")
    d.text((60, 110), label, font=F_TAG, fill=(*MUTED, 200))
    return im.convert("RGB")


# ---- Encoder ------------------------------------------------------------
class Enc:
    def __init__(self, path):
        self.p = subprocess.Popen(
            ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
             "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
             "-movflags", "+faststart", path], stdin=subprocess.PIPE)

    def put(self, im):
        self.p.stdin.write(im.convert("RGB").tobytes())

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


def build_animatic():
    enc = Enc(os.path.join(OUT, "animatik_tanitim_9x16.mp4"))
    total = 57.0
    n = int(total * FPS)
    kw_imgs = {}
    for i in range(n):
        t = i / FPS
        tag = ""
        if t < 4.0:  # S1a — uzay / bulutlar
            im = placeholder("Uzaydan Dünya → bulutların üstü", ["Yavaş dönen Dünya, ardından bulutların", "içinden dalış; farklı coğrafyalar"], "SAHNE 1 · AÇILIŞ", t, (24, 34, 56))
            tag = "S1 · 0:00"
            if t > 3.4:
                im = crossfade(im, frame_char(0, 0, 1.0, 1.0, 1), seg(t, 3.4, 4.0))
        elif t < 10.5:  # S1b — karakter girişi, kamera yavaşça yaklaşır
            im = frame_char(t - 4.0, 0, 1.0, 1.08, 6.5)
            tag = "S1 · SUNUCU"
        elif t < 13.0:  # S2a — Türkiye hızlı montaj (her biri 0,5 sn)
            k = min(4, int((t - 10.5) / 0.5))
            ttl, sub = TR_SHOTS[k]
            im = placeholder(ttl, sub, "SAHNE 2 · TÜRKİYE", t, (40, 36, 30))
            tag = "S2 · 0:10"
        elif t < 17.3:  # S2b — 81 GÜNDE 81 İL haritası
            im = frame_map81(t - 13.0)
            tag = "S2 · HARİTA"
        elif t < 20.6:  # S3a — Türkiye'den dünyaya
            im = frame_world(t - 17.3)
            tag = "S3 · 0:17"
        elif t < 28.4:  # S3b — dünya montajı + anahtar kelimeler
            k = min(4, int((t - 20.6) / 1.56))
            ttl, sub = WORLD_SHOTS[k]
            im = placeholder(ttl, sub, "SAHNE 3 · DÜNYA", t, (30, 44, 52))
            lt = (t - 20.6) - k * 1.56
            a = ease_out(seg(lt, 0.0, 0.35)) * (1 - ease(seg(lt, 1.3, 1.56)))
            key = (k, round(a, 2))
            if key not in kw_imgs:
                kw_imgs[key] = keyword_layer(KEYWORDS[k], a, (1 - a) * 30)
            im = im.convert("RGBA")
            im.alpha_composite(kw_imgs[key])
            im = im.convert("RGB")
            tag = "S3 · ANAHTAR KELİMELER"
        elif t < 35.0:  # S4a — duygusal montaj (şaşıracağız / öğreneceğiz / hayal edeceğiz)
            k = 0 if t < 30.6 else 1 if t < 32.3 else 2
            ttl, sub = MOOD_SHOTS[k]
            im = placeholder(ttl, sub, "SAHNE 4 · HİKÂYELER", t, (44, 34, 44))
            tag = "S4 · 0:28"
        elif t < 40.4:  # S4b — sunucu yeniden kadrajda
            im = frame_char(t - 35.0, 1.0, 1.0, 1.08, 5.4)
            tag = "S4 · SUNUCU"
        elif t < 47.4:  # S5 — izleyiciyle bağ, kamera daha da yaklaşır
            im = frame_char(t - 40.4, 3.0, 1.08, 1.2, 7.0, cy=0.44)
            tag = "S5 · 0:40 · DAVET"
        else:  # S6 — marka finali
            ft = t - 47.4
            im = frame_final(ft)
            if ft < 0.6:
                im = crossfade(frame_char(7.0, 3.0, 1.2, 1.2, 1, cy=0.44), im, ft / 0.6)
            tag = "S6 · 0:47 · FİNAL"
        im = draw_subtitle(im, t)
        im = draw_scene_tag(im, tag + "   ·   ANİMATİK")
        enc.put(im)
        if i % 150 == 0:
            print(f"animatik {t:5.1f}s", flush=True)
    enc.close()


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
        keyword_layer(w).save(os.path.join(OUT, f"kelime_{i + 1}_{ASCII[w]}.png"))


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
    build_clean_graphics()
    build_animatic()
    print("bitti")
