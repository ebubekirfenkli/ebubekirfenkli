"""PerspectivEbu ortak görsel dil: palet, yazı tipleri, poster zemini, başlık ve altyazı stili,
fotoğraf/video kadrajlama ve kodlayıcı. Seri videoları (il günleri) bu modülü kullanır.

Not: Tanıtım videosu (tanitim/render.py) aynı kuralların ilk uygulamasıdır; değerler oradan alındı.
"""
import os
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(HERE, "..", "tanitim", "fonts")

# ---- Palet (elektrik mavisi poster) --------------------------------------
NAVY = (0x06, 0x0A, 0x2B)
MIDNIGHT = (0x0E, 0x1F, 0x7A)
ROYAL = (0x24, 0x48, 0xE8)
CYAN = (0x3F, 0xCB, 0xF5)
VIOLET = (0x7B, 0x5C, 0xF2)
PINK = (0xFF, 0x8E, 0xD3)
ICE = (0xE2, 0xEB, 0xFF)


def mix(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


TEXT = ICE
MUTED = mix(VIOLET, ICE, 0.5)


def with_alpha(color, a):
    return tuple(int(c) for c in color) + (int(255 * max(0, min(1, a))),)


# ---- Yazı tipi: Gotham varsa o, yoksa Montserrat (SIL OFL) ------------------
FONT_ROLES = {
    "black": ["Gotham-Black.otf", "Montserrat_900Black.ttf"],
    "bold": ["Gotham-Bold.otf", "Montserrat_700Bold.ttf"],
    "semibold": ["Gotham-Medium.otf", "Montserrat_600SemiBold.ttf"],
    "medium": ["Gotham-Book.otf", "Montserrat_500Medium.ttf"],
}


def font(role, size):
    for name in FONT_ROLES[role]:
        p = os.path.join(FONT_DIR, name)
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    raise FileNotFoundError(role)


def tr_upper(s):
    return s.replace("i", "İ").replace("ı", "I").upper()


# ---- Zamanlama yardımcıları ------------------------------------------------
def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def seg(t, a, b):
    return 0.0 if t <= a else 1.0 if t >= b else (t - a) / (b - a)


def crossfade(a, b, f):
    return Image.blend(a, b, ease(f)) if 0 < f < 1 else (b if f >= 1 else a)


# ---- Zemin ----------------------------------------------------------------
def gradient_bg(w=W, h=H, top=MIDNIGHT, bottom=NAVY):
    y = np.linspace(0, 1, h)[:, None]
    arr = (np.array(top)[None, None, :] * (1 - y[..., None]) + np.array(bottom)[None, None, :] * y[..., None])
    return Image.fromarray(np.repeat(arr, w, axis=1).astype(np.uint8), "RGB")


def poster_bg(w=W, h=H, top=MIDNIGHT, bottom=NAVY):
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


# ---- Metin yerleşimi --------------------------------------------------------
def ink_width(draw, s, f, spacing=0):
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
    """Satırı görünen harf kenarlarına göre tam ortalar."""
    w, left = ink_width(draw, s, f, spacing)
    x = cx - w / 2 - left
    if spacing:
        for ch in s:
            draw.text((x, y), ch, font=f, fill=fill)
            x += draw.textlength(ch, font=f) + spacing
    else:
        draw.text((x, y), s, font=f, fill=fill)


_MEASURE = ImageDraw.Draw(Image.new("RGB", (8, 8)))
SAFE_W = W - 2 * 110


def fit_font(role, size, text, max_w, spacing=0):
    while size > 10:
        f = font(role, size)
        if ink_width(_MEASURE, text, f, spacing)[0] <= max_w:
            return f
        size -= 2
    return font(role, size)


def draw_hud(d, top=150, bottom=H - 150, length=200, color=None, a=1.0):
    """İnce çizgi + halka öğesi; yatayda tam ortada, üstte ve altta simetrik."""
    col = with_alpha(color or MUTED, 0.55 * a)
    r = 11
    for y, sgn in ((top, 1), (bottom, -1)):
        d.ellipse([W / 2 - r, y - r, W / 2 + r, y + r], outline=col, width=2)
        d.line([(W / 2, y + sgn * r), (W / 2, y + sgn * length)], fill=col, width=2)
        d.line([(W / 2 - 70, y), (W / 2 - r - 10, y)], fill=col, width=2)
        d.line([(W / 2 + r + 10, y), (W / 2 + 70, y)], fill=col, width=2)


# ---- Başlık stili: kalın, geniş aralıklı, altı çizgisiz; aralık yavaşça açılır ----
TRACK0, TRACK1 = 8, 20


def track(u):
    return TRACK0 + (TRACK1 - TRACK0) * ease(max(0.0, min(1.0, u)))


def word_layer(items, shadow=True):
    """items: [(metin, y, alfa, harf_aralığı, renk, font)]"""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if shadow:
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ds = ImageDraw.Draw(sh)
        for txt, y, a, sp, _, f in items:
            text_center(ds, W / 2, y + 3, txt, f, (*NAVY, int(150 * a)), spacing=sp)
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(16)))
    d = ImageDraw.Draw(im)
    for txt, y, a, sp, col, f in items:
        text_center(d, W / 2, y, txt, f, (*col, int(255 * a)), spacing=sp)
    return im


# ---- Altyazı ----------------------------------------------------------------
F_SUBT = font("semibold", 40)
SUB_MAX_W = W - 2 * 110


def split_balanced(text):
    """İki satıra, uzunluklar en yakın olacak noktadan böler; '|' elle seçilmiş kırılma."""
    if "|" in text:
        return [p.strip() for p in text.split("|")]
    if ink_width(_MEASURE, text, F_SUBT)[0] <= SUB_MAX_W:
        return [text]
    words = text.split()
    best = None
    for i in range(1, len(words)):
        a, b = " ".join(words[:i]), " ".join(words[i:])
        wa, wb = ink_width(_MEASURE, a, F_SUBT)[0], ink_width(_MEASURE, b, F_SUBT)[0]
        bonus = 160 if a[-1] in ",;:" else 0
        penalty = 400 if words[i - 1].replace("'", "").isdigit() else 0
        score = (max(wa, wb) > SUB_MAX_W, abs(wa - wb) - bonus + penalty)
        if best is None or score < best[0]:
            best = (score, [a, b])
    if not best[0][0]:
        return best[1]
    # İki satıra sığmıyorsa üç satır: en geniş satırı en küçük yapan bölünme.
    wd = lambda ws: ink_width(_MEASURE, " ".join(ws), F_SUBT)[0]
    best3 = None
    for i in range(1, len(words) - 1):
        for j in range(i + 1, len(words)):
            parts = [words[:i], words[i:j], words[j:]]
            ws = [wd(x) for x in parts]
            score = (max(ws) > SUB_MAX_W, max(ws) - min(ws))
            if best3 is None or score < best3[0]:
                best3 = (score, [" ".join(x) for x in parts])
    return best3[1]


def draw_subtitle(im, text, y_center=1350):
    if not text:
        return im
    im = im.convert("RGBA")
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    lines = split_balanced(text)
    asc, desc = F_SUBT.getmetrics()
    lh, px, py = 58, 30, 16
    widest = max(ink_width(d, ln, F_SUBT)[0] for ln in lines)
    block_h = (len(lines) - 1) * lh + asc + desc
    top = y_center - block_h / 2
    d.rounded_rectangle([W / 2 - widest / 2 - px, top - py, W / 2 + widest / 2 + px, top + block_h + py],
                        radius=14, fill=(*NAVY, 185))
    for i, ln in enumerate(lines):
        text_center(d, W / 2, top + i * lh, ln, F_SUBT, (*TEXT, 255))
    im.alpha_composite(lay)
    return im.convert("RGB")


# ---- Fotoğraf: paletle buluşturma + Ken Burns --------------------------------
def grade(im):
    a = np.asarray(im.convert("RGB")).astype(np.float32) / 255.0
    lum = (a * np.array([0.299, 0.587, 0.114], np.float32)).sum(axis=2, keepdims=True)
    a = lum + (a - lum) * 0.9
    sh = (1 - lum) ** 2 * 0.22
    hi = lum ** 3 * 0.08
    a = a * (1 - sh - hi) + np.array(MIDNIGHT, np.float32) / 255 * sh + np.array(ICE, np.float32) / 255 * hi
    return Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8), "RGB")


HEADROOM = 1.25
_PHOTO = {}


def photo_base(path):
    if path not in _PHOTO:
        im = Image.open(path).convert("RGB")
        sc = max(W / im.width, H / im.height) * HEADROOM
        im = im.resize((round(im.width * sc), round(im.height * sc)), Image.LANCZOS)
        _PHOTO[path] = grade(im)
    return _PHOTO[path]


def frame_photo(path, u, focal=(0.5, 0.5, 0.5, 0.5), zoom=(1.0, 1.08), darken=0.0):
    """u: çekim içindeki ilerleme (0–1). focal: (x0, y0, x1, y1) kadraj merkezi, zoom: (z0, z1)."""
    fx0, fy0, fx1, fy1 = focal
    u = ease(max(0.0, min(1.0, u))) * 0.6 + max(0.0, min(1.0, u)) * 0.4
    fx, fy = fx0 + (fx1 - fx0) * u, fy0 + (fy1 - fy0) * u
    z = zoom[0] + (zoom[1] - zoom[0]) * u
    base = photo_base(path)
    cw, ch = W * HEADROOM / z, H * HEADROOM / z
    cx = min(max(fx * base.width, cw / 2), base.width - cw / 2)
    cy = min(max(fy * base.height, ch / 2), base.height - ch / 2)
    im = base.resize((W, H), Image.BICUBIC, box=(cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2))
    if darken > 0:
        im = Image.blend(im, Image.new("RGB", (W, H), NAVY), darken)
    return im


# ---- Video klip: 9:16'ya kırp, renk düzenle, karelere aç -----------------------
CLIP_GRADE = ("colorbalance=rs=-0.06:bs=0.08:rm=-0.03:bm=0.04,eq=saturation=0.92:gamma=0.98")
_CLIPS = {}


def load_clip(path, start=0.0, dur=None, fx=0.5, speed=1.0):
    """Klibi kapla (cover) biçiminde 1080x1920'ye kırpar. fx: yatay kadraj merkezi (0–1)."""
    key = (path, start, dur, fx, speed)
    if key in _CLIPS:
        return _CLIPS[key]
    pr = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height",
                         "-of", "csv=p=0", path], capture_output=True, text=True, check=True).stdout.strip().split(",")
    sw, sh = int(pr[0]), int(pr[1])
    sc = max(W / sw, H / sh) * 1.04
    nw, nh = int(sw * sc) // 2 * 2, int(sh * sc) // 2 * 2
    x = int(min(max(fx * nw - W / 2, 0), nw - W))
    y = (nh - H) // 2
    vf = f"setpts=PTS/{speed},fps={FPS},scale={nw}:{nh}:flags=lanczos,crop={W}:{H}:{x}:{y},{CLIP_GRADE}"
    cmd = ["ffmpeg", "-v", "error", "-ss", str(start)] + (["-t", str(dur * speed)] if dur else []) + \
          ["-i", path, "-vf", vf, "-an", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    n = len(raw) // (W * H * 3)
    frames = [Image.frombuffer("RGB", (W, H), raw[i * W * H * 3:(i + 1) * W * H * 3]) for i in range(n)]
    _CLIPS[key] = frames
    return frames


def frame_clip(frames, lt, darken=0.0):
    im = frames[min(len(frames) - 1, int(lt * FPS))]
    if darken > 0:
        im = Image.blend(im, Image.new("RGB", (W, H), NAVY), darken)
    return im


# ---- Kodlayıcı (film greni ile) --------------------------------------------
_rng = np.random.default_rng(7)
GRAIN = [(_rng.normal(0, 6, (H, W, 1))).astype(np.int16) for _ in range(6)]


class Enc:
    n = 0

    def __init__(self, path):
        self.p = subprocess.Popen(
            ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
             "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-maxrate", "8M", "-bufsize", "16M",
             "-pix_fmt", "yuv420p", "-movflags", "+faststart", path], stdin=subprocess.PIPE)

    def put(self, im):
        arr = np.asarray(im.convert("RGB"))
        g = GRAIN[Enc.n % len(GRAIN)]
        Enc.n += 1
        self.p.stdin.write(np.clip(arr.astype(np.int16) + g, 0, 255).astype(np.uint8).tobytes())

    def close(self):
        self.p.stdin.close()
        self.p.wait()
