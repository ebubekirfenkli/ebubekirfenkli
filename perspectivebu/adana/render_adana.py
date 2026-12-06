"""81 Günde 81 İl · Gün 01 · Adana — dört dikey video (9:16, ~60 sn).

  1/4 Tanıtım · 2/4 Gezilecek yerler · 3/4 Kültür · 4/4 Yemek

Kullanım:
  python3 render_adana.py               # dördü
  python3 render_adana.py tanitim yemek # seçilenler
  PREVIEW=1 python3 render_adana.py     # her sahneden tek kare (out/onizleme_*.png)

Seslendirme henüz yok: sahne süreleri senaryodaki zamanlara, altyazılar cümle uzunluğuna göre
yerleştirildi. Ses dosyası gelince her sahnenin (t0, t1) değerleri sesten ölçülüp güncellenir.
Görseller: Wikimedia Commons (lisans ve yazarlar medya/kaynaklar.csv). Harita: turkey-map-react
(MIT) il sınırları, geo/iller.json.
"""
import json
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ortak"))
from stil import (BG_IMG, CYAN, FPS, H, ICE, MIDNIGHT, MUTED, NAVY, ROYAL, SAFE_W, TEXT, VIOLET, W,  # noqa: E402
                  Enc, crossfade, draw_hud, draw_subtitle, ease, ease_out, fit_font, font, frame_clip,
                  frame_photo, load_clip, mix, seg, text_center, track, with_alpha, word_layer)

HERE = os.path.dirname(os.path.abspath(__file__))
MED = os.path.join(HERE, "medya")
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)
SS = 2

# ---- Yazı tipleri -----------------------------------------------------------
F_TAG = font("semibold", 26)
F_PART = font("medium", 24)
F_KEY_SUB = font("semibold", 34)
F_CARD_S = font("semibold", 34)
F_MAP_LBL = font("semibold", 38 * SS)
F_MAP_BIG = font("bold", 64 * SS)
F_MAP_MID = font("bold", 44 * SS)
# etiket konumu için SVG birimi kaydırması (dar illerde yazı sınır dışına taşmasın)
LBL_OFF = {"osmaniye": (34, 10), "hatay": (2, 8), "kahramanmaras": (0, -6), "nigde": (-6, 0), "mersin": (-4, 4)}


def key_font(text):
    return fit_font("bold", 100, text, SAFE_W, spacing=20)


# ---- Medya yardımcıları -------------------------------------------------------
def P(key):
    for ext in (".jpg", ".png"):
        p = os.path.join(MED, "foto", key + ext)
        if os.path.exists(p):
            return p
    raise FileNotFoundError(key)


def V(name):
    return os.path.join(MED, name)


# ---- Harita -----------------------------------------------------------------
ILLER = {c["id"]: c for c in json.load(open(os.path.join(HERE, "geo", "iller.json"), encoding="utf-8"))}
TR_NAMES = {"mersin": "Mersin", "nigde": "Niğde", "kayseri": "Kayseri", "kahramanmaras": "Kahramanmaraş",
            "osmaniye": "Osmaniye", "hatay": "Hatay"}
LAND = mix(NAVY, MIDNIGHT, 0.85)
EDGE = mix(MIDNIGHT, CYAN, 0.30)
MAP_BG = BG_IMG.resize((W * SS, H * SS))

# kamera: (merkez x, merkez y, ölçek) — SVG birimi başına piksel
CAM_TR = (605, 300, 0.97)
CAM_ADANA = (533, 478, 6.4)
CAM_REGION = (522, 472, 3.5)


def lerp_cam(a, b, u):
    u = ease(u)
    # ölçekte logaritmik geçiş daha doğal görünür
    s = math.exp(math.log(a[2]) + (math.log(b[2]) - math.log(a[2])) * u)
    return (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, s)


def frame_map(cam, adana_a=1.0, lit=None, label_a=0.0, cy_screen=0.44, region=False):
    """lit: {il_id: 0–1} komşu vurguları."""
    lit = lit or {}
    cx, cy, s = cam
    im = MAP_BG.copy().convert("RGBA")
    d = ImageDraw.Draw(im, "RGBA")
    ox, oy = W * SS / 2 - cx * s * SS, H * SS * cy_screen - cy * s * SS

    def pts(ring):
        return [(ox + x * s * SS, oy + y * s * SS) for x, y in ring]

    for cid, c in ILLER.items():
        if cid == "adana":
            continue
        a = lit.get(cid, 0.0)
        fill = mix(LAND, mix(VIOLET, ROYAL, 0.45), 0.85 * a)
        for r in c["rings"]:
            d.polygon(pts(r), fill=(*fill, 255), outline=with_alpha(EDGE, 0.55 + 0.45 * a), width=max(1, int(1.2 * SS)))
    ad = ILLER["adana"]
    fill = mix(LAND, ROYAL, adana_a)
    for r in ad["rings"]:
        d.polygon(pts(r), fill=(*fill, 255), outline=with_alpha(mix(EDGE, CYAN, adana_a), 1), width=int(2.5 * SS))
    # komşu adları
    for cid, a in lit.items():
        if a <= 0:
            continue
        x, y = ILLER[cid]["centroid"]
        dx, dy = LBL_OFF.get(cid, (0, 0))
        text_center(d, ox + (x + dx) * s * SS, oy + (y + dy) * s * SS - 22 * SS, TR_NAMES[cid], F_MAP_LBL, with_alpha(TEXT, a))
    if label_a > 0:
        if region:  # komşu görünümünde Adana adı ilin güney gövdesine, daha küçük
            text_center(d, ox + 522 * s * SS, oy + 503 * s * SS - 26 * SS, "ADANA", F_MAP_MID, with_alpha(TEXT, label_a), spacing=4 * SS)
        else:
            x, y = ad["centroid"]
            text_center(d, ox + x * s * SS, oy + y * s * SS - 36 * SS, "ADANA", F_MAP_BIG, with_alpha(TEXT, label_a), spacing=6 * SS)
    return im.convert("RGB").resize((W, H), Image.LANCZOS)


# ---- Sahne türleri ----------------------------------------------------------
# Her video: sahne listesi. Sahne: t0, t1, ses (seslendirme metni), medya, başlık (ana, alt)
# medya öğeleri: ("foto", anahtar, odak(x0,y0,x1,y1), zoom(z0,z1)) | ("video", dosya, başlangıç, fx)
#                | ("harita", tür) | ("kart", üst, ana, alt)


def M_foto(key, focal=(0.5, 0.5, 0.5, 0.5), zoom=(1.0, 1.1)):
    return ("foto", key, focal, zoom)


def M_video(name, start=0.0, fx=0.5, speed=1.0):
    return ("video", name, start, fx, speed)


VIDEOS = {
    "tanitim": dict(part="1/4 · TANITIM", scenes=[
        dict(t0=0.0, t1=4.0, ses="Haritada Adana'yı bulmanın en kolay yolu: iki nehrin arasına bakmak.",
             media=[("harita", "giris")]),
        dict(t0=4.0, t1=13.0, ses="Batıda Seyhan, doğuda Ceyhan. Kuzeyinde Toros Dağları, güneyinde Akdeniz.",
             media=[M_foto("t_toros1", (0.5, 0.5, 0.56, 0.48)),
                    M_foto("t_deniz2", (0.5, 0.55, 0.45, 0.55))],
             key=("SEYHAN · CEYHAN", "TOROSLAR · AKDENİZ")),
        dict(t0=13.0, t1=24.0, ses="Bu nehirlerin yüzyıllardır taşıdığı toprak Çukurova'yı oluşturdu: "
                                   "Türkiye'nin en bereketli ovalarından biri.",
             media=[M_foto("t_pamuk", (0.4, 0.55, 0.6, 0.55), (1.0, 1.12)), M_foto("g_kanyon3", (0.4, 0.6, 0.55, 0.6))],
             key=("ÇUKUROVA", None)),
        dict(t0=24.0, t1=37.0, ses="Bugün yaklaşık 2,3 milyon kişiyle Türkiye'nin en kalabalık yedinci ili. "
                                   "13 bin 844 kilometrekarelik topraklarında 15 ilçe var.",
             media=[M_foto("t_sehir1", (0.35, 0.5, 0.6, 0.5), (1.0, 1.06)), M_foto("t_sehir2", (0.5, 0.5, 0.55, 0.5))],
             key=("2,3 MİLYON", "TÜRKİYE'DE 7. SIRA · 15 İLÇE")),
        dict(t0=37.0, t1=47.0, ses="Komşuları Mersin, Niğde, Kayseri, Kahramanmaraş, Osmaniye ve Hatay.",
             media=[("harita", "komsular")], key=("6 KOMŞU", None), key_y=0.16),
        dict(t0=47.0, t1=56.0, ses="Şehrin kalbinden ise Seyhan geçiyor; Adana'nın hikâyesi bu nehrin iki yakasında yazılıyor.",
             media=[M_foto("t_seyhan", (0.5, 0.5, 0.6, 0.5)), M_video("v_seyhan_balikcil.webm", 20.0, 0.5)],
             key=("SEYHAN NEHRİ", None)),
        dict(t0=56.0, t1=60.0, ses="Sırada, Adana'da mutlaka görmen gereken beş yer.",
             media=[("kart", "SIRADA", "GEZİLECEK YERLER", "2/4")]),
    ]),
    "gezilecek": dict(part="2/4 · GEZİLECEK YERLER", scenes=[
        dict(t0=0.0, t1=3.0, ses="Adana'da tek günün varsa, bu beş yeri kaçırma.",
             media=[M_foto("g_taskopru1", (0.5, 0.5, 0.55, 0.5), (1.06, 1.0))], key=("5 YER", "TEK GÜNDE ADANA")),
        dict(t0=3.0, t1=13.0, ses="Bir: Taşköprü. Roma döneminden kalma ve dünyada hâlâ kullanılan en eski köprülerden biri. "
                                  "2000'lerin ortasına kadar üzerinden arabalar geçiyordu.",
             media=[M_foto("g_taskopru3", (0.4, 0.5, 0.55, 0.5)), M_foto("g_taskopru1", (0.35, 0.55, 0.55, 0.55))],
             key=("TAŞKÖPRÜ", "01")),
        dict(t0=13.0, t1=23.0, ses="İki: Sabancı Merkez Camii. Seyhan kıyısında, 99 metrelik altı minaresiyle "
                                   "Türkiye'nin en büyük camilerinden biri.",
             media=[M_foto("g_sabanci1", (0.5, 0.5, 0.5, 0.45)), M_foto("g_sabanci3", (0.5, 0.45, 0.5, 0.5))],
             key=("SABANCI MERKEZ CAMİİ", "02")),
        dict(t0=23.0, t1=32.0, ses="Üç: Büyük Saat. 1882'de tamamlanan 32 metrelik kule, Türkiye'nin en yüksek saat kulesi.",
             media=[M_foto("g_saat1", (0.5, 0.45, 0.5, 0.35), (1.0, 1.12)), M_foto("g_saat2", (0.5, 0.5, 0.5, 0.45))],
             key=("BÜYÜK SAAT", "03 · 1882")),
        dict(t0=32.0, t1=44.0, ses="Dört: Varda Köprüsü. 1912'de açılan bu demiryolu köprüsü neredeyse 100 metre yükseklikte; "
                                   "James Bond filmi Skyfall'un açılış sahnesi burada çekildi.",
             media=[M_foto("g_varda1", (0.5, 0.5, 0.5, 0.45)), M_foto("g_varda2", (0.4, 0.5, 0.6, 0.5)),
                    M_foto("g_varda3", (0.5, 0.5, 0.6, 0.5))],
             key=("VARDA KÖPRÜSÜ", "04 · 1912")),
        dict(t0=44.0, t1=54.0, ses="Beş: Kapıkaya Kanyonu. Varda'nın hemen yakınında, 7 kilometrelik yürüyüş parkuruyla "
                                   "doğanın içinde bir gün.",
             media=[M_foto("g_kanyon1", (0.5, 0.55, 0.5, 0.45)), M_foto("g_kanyon2", (0.5, 0.5, 0.5, 0.45))],
             key=("KAPIKAYA KANYONU", "05")),
        dict(t0=54.0, t1=60.0, ses="Sen ilk hangisine gidersin? Sırada Adana'nın kültürü.",
             media=[("kart", "SIRADA", "KÜLTÜR", "3/4")]),
    ]),
    "kultur": dict(part="3/4 · KÜLTÜR", scenes=[
        dict(t0=0.0, t1=4.0, ses="Adana'yı yalnızca kebapla tanıyorsan, hikâyenin yarısını kaçırıyorsun.",
             media=[M_foto("t_sehir1", (0.45, 0.5, 0.6, 0.5), (1.15, 1.0))]),
        dict(t0=4.0, t1=15.0, ses="1969'dan beri şehrin bir film festivali var: Altın Koza. "
                                  "İlk yılın ödüllerinde Metin Erksan, Fatma Girik ve Yılmaz Güney vardı.",
             media=[M_foto("k_koza", (0.5, 0.5, 0.5, 0.5), (1.0, 1.08)), M_foto("k_muze1", (0.5, 0.5, 0.5, 0.42))],
             key=("ALTIN KOZA", "1969")),
        dict(t0=15.0, t1=23.0, ses="Yeşilçam'ın hatıraları ise 2011'de açılan Adana Sinema Müzesi'nde saklanıyor.",
             media=[M_foto("k_muze2", (0.5, 0.42, 0.5, 0.5), (1.0, 1.1))], key=("SİNEMA MÜZESİ", "2011")),
        dict(t0=23.0, t1=33.0, ses="Her baharda şehir portakal çiçeği kokar. Adana 2013'ten beri bunu bir karnavalla kutluyor: "
                                   "Portakal Çiçeği Karnavalı.",
             media=[M_foto("k_karnaval2", (0.3, 0.5, 0.7, 0.5), (1.0, 1.15))],
             key=("PORTAKAL ÇİÇEĞİ|KARNAVALI", "2013'TEN BERİ")),
        dict(t0=33.0, t1=44.0, ses="Çukurova, Yaşar Kemal'in İnce Memed'iyle dünya edebiyatına girdi. "
                                   "Roman kırktan fazla dile çevrildi.",
             media=[M_foto("t_toros3", (0.45, 0.5, 0.55, 0.5)), M_foto("t_pamuk", (0.6, 0.5, 0.45, 0.55))],
             key=("İNCE MEMED", "YAŞAR KEMAL · 1955")),
        dict(t0=44.0, t1=53.0, ses="Eski çarşıda ise kalaycılar, bakırı hâlâ ustalıkla parlatıyor.",
             media=[M_video("v_kalayci.webm", 0.0, 0.5, speed=0.75), M_foto("k_carsi", (0.5, 0.5, 0.5, 0.45))],
             key=("KALAYCILIK", None)),
        dict(t0=53.0, t1=60.0, ses="Kültür bu kadar değil elbette; ama sırada Adana sofrası.",
             media=[("kart", "SIRADA", "YEMEK", "4/4")]),
    ]),
    "yemek": dict(part="4/4 · YEMEK", scenes=[
        dict(t0=0.0, t1=4.0, ses="Adana sofrası, tescilli lezzetlerle dolu.",
             media=[M_video("v_sis_kebap.webm", 0.0, 0.5, speed=0.8)]),
        dict(t0=4.0, t1=16.0, ses="Başrolde Adana kebabı. Tescilli tarifine göre kıymanın yüzde 15'i kuyruk yağıdır; "
                                  "bir porsiyon 120 gram et.",
             media=[M_foto("y_kebap1", (0.5, 0.5, 0.5, 0.45)), M_foto("y_kebap2", (0.4, 0.5, 0.6, 0.5)),
                    M_foto("y_kebap3", (0.5, 0.5, 0.5, 0.5))],
             key=("ADANA KEBABI", "COĞRAFİ İŞARET")),
        dict(t0=16.0, t1=24.0, ses="Yanında şalgam olmazsa olmaz: 2026'da Avrupa Birliği'nden coğrafi işaret aldı.",
             media=[M_foto("y_salgam1", (0.5, 0.5, 0.5, 0.45), (1.0, 1.15))],
             key=("ŞALGAM", "AB TESCİLİ · 2026")),
        dict(t0=24.0, t1=36.0, ses="Tescilliler bununla bitmiyor: şırdan, içli köfte ve analı kızlı. "
                                   "Analı kızlıda büyük köftelere 'ana', küçüklerine 'kız' denir.",
             media=[M_foto("y_sirdan", (0.5, 0.5, 0.5, 0.5)), M_foto("y_anali", (0.5, 0.5, 0.5, 0.5), (1.0, 1.12))],
             key=("ŞIRDAN · ANALI KIZLI", "COĞRAFİ İŞARETLİ")),
        dict(t0=36.0, t1=46.0, ses="Yaz sıcağında ise bici bici: buz, pişmiş nişasta, pudra şekeri ve şerbet.",
             media=[M_foto("y_bici", (0.5, 0.5, 0.5, 0.45), (1.0, 1.14))], key=("BİCİ BİCİ", None)),
        dict(t0=46.0, t1=53.0, ses="Adanalılar bunu kısaca söyler: bici yerik, şalgam içerik.",
             media=[M_foto("y_kebap3", (0.5, 0.4, 0.5, 0.6), (1.0, 1.15))], key=("BİCİ YERİK,|ŞALGAM İÇERİK", None)),
        dict(t0=53.0, t1=60.0, ses="Adana'nın dört yüzü tamam. Yarın sıfır iki: Adıyaman.",
             media=[("kart", "YARIN", "ADIYAMAN", "GÜN 02/81")]),
    ]),
}


# ---- Katmanlar --------------------------------------------------------------
def top_tag(im, part, a=1.0):
    """Üstte simetrik seri etiketi: GÜN 01/81 · ADANA ve bölüm."""
    im = im.convert("RGBA")
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    text_center(d, W / 2, 140, "GÜN 01/81 · ADANA", F_TAG, (*TEXT, int(235 * a)), spacing=5)
    text_center(d, W / 2, 182, part, F_PART, (*ICE, int(200 * a)), spacing=4)
    sh = Image.new("RGBA", (W, H), (*MIDNIGHT, 0))
    sh.putalpha(lay.getchannel("A").filter(ImageFilter.GaussianBlur(6)).point(lambda v: min(255, v * 2)))
    im.alpha_composite(sh)
    im.alpha_composite(lay)
    return im.convert("RGB")


def key_layer(title, sub, lt, dur, y_rel=0.36):
    a = ease_out(seg(lt, 0.15, 0.55)) * (1 - ease(seg(lt, dur - 0.35, dur - 0.05)))
    if a <= 0:
        return None
    lines = title.split("|")
    f = key_font(max(lines, key=len))
    asc = f.getmetrics()[0]
    gap = asc + 26
    y0 = H * y_rel + (1 - a) * 20
    items = [(ln, y0 + i * gap, a, track(lt / dur), TEXT, f) for i, ln in enumerate(lines)]
    if sub:
        items.append((sub, y0 + len(lines) * gap + 10, a, 6, CYAN, F_KEY_SUB))
    return word_layer(items)


def frame_card(lt, dur, top, main, small):
    im = BG_IMG.copy().convert("RGBA")
    d = ImageDraw.Draw(im)
    draw_hud(d, a=ease(seg(lt, 0, 0.5)))
    a1 = ease_out(seg(lt, 0.1, 0.5))
    a2 = ease_out(seg(lt, 0.35, 0.8))
    fade = 1 - ease(seg(lt, dur - 0.5, dur))
    f = key_font(main)
    y = H * 0.40
    items = [(top, y - 90, a1 * fade, 12, MUTED, F_CARD_S),
             (main, y, a2 * fade, track(lt / dur), TEXT, f),
             (small, y + f.getmetrics()[0] + 40, a2 * fade, 8, CYAN, F_CARD_S)]
    im.alpha_composite(word_layer(items, shadow=False))
    return im.convert("RGB")


def render_media(m, lt, dur, darken):
    kind = m[0]
    if kind == "foto":
        return frame_photo(P(m[1]), lt / dur, m[2], m[3], darken=darken)
    if kind == "video":
        frames = load_clip(V(m[1]), start=m[2], dur=dur + 0.5, fx=m[3], speed=m[4])
        return frame_clip(frames, lt, darken=darken)
    raise ValueError(kind)


def frame_harita(kind, lt, dur):
    if kind == "giris":
        cam = lerp_cam(CAM_TR, CAM_ADANA, seg(lt, 0.3, dur - 0.4))
        return frame_map(cam, adana_a=ease(seg(lt, 0.6, 1.6)), label_a=ease_out(seg(lt, 1.6, 2.2)))
    if kind == "komsular":
        cam = lerp_cam(CAM_ADANA, CAM_REGION, seg(lt, 0.0, 1.4))
        order = ["mersin", "nigde", "kayseri", "kahramanmaras", "osmaniye", "hatay"]
        # sayım seslendirmeyle eşzamanlı: ~0,9 sn arayla
        lit = {cid: ease_out(seg(lt, 1.2 + i * 0.95, 1.6 + i * 0.95)) for i, cid in enumerate(order)}
        return frame_map(cam, adana_a=1.0, lit=lit, label_a=1.0, cy_screen=0.52, region=True)
    raise ValueError(kind)


def scene_frame(sc, lt):
    dur = sc["t1"] - sc["t0"]
    media = sc["media"]
    if media[0][0] == "harita":
        im = frame_harita(media[0][1], lt, dur)
    elif media[0][0] == "kart":
        _, top, main, small = media[0]
        return frame_card(lt, dur, top, main, small)
    else:
        n = len(media)
        step = dur / n
        k = min(n - 1, int(lt / step))
        darken = 0.28 if sc.get("key") else 0.10
        im = render_media(media[k], lt - k * step, step, darken)
        xf = 0.35
        if k > 0 and lt - k * step < xf:
            prev = render_media(media[k - 1], step, step, darken)
            im = crossfade(prev, im, (lt - k * step) / xf)
    if sc.get("key"):
        title, sub = sc["key"]
        lay = key_layer(title, sub, lt, dur, sc.get("key_y", 0.36))
        if lay is not None:
            im = im.convert("RGBA")
            im.alpha_composite(lay)
            im = im.convert("RGB")
    return im


def subtitle_at(sc, lt):
    """Seslendirme metnini cümlelere böler, süreyi karakter sayısına göre paylaştırır."""
    import re
    parts = [p.strip() for p in re.split(r"(?<=[.?!:])\s+", sc["ses"]) if p.strip()]
    dur = sc["t1"] - sc["t0"] - 0.2
    total = sum(len(p) for p in parts)
    t = 0.1
    for p in parts:
        d = dur * len(p) / total
        if t <= lt < t + d:
            return p
        t += d
    return None


def render_video(name, preview=False):
    spec = VIDEOS[name]
    scenes = spec["scenes"]
    total = scenes[-1]["t1"]
    if preview:
        for i, sc in enumerate(scenes):
            lt = min(2.2, (sc["t1"] - sc["t0"]) * 0.6)
            im = scene_frame(sc, lt)
            if sc["media"][0][0] != "kart":
                im = draw_subtitle(im, subtitle_at(sc, lt))
                im = top_tag(im, spec["part"])
            im.resize((W // 2, H // 2)).save(os.path.join(OUT, f"onizleme_{name}_{i}.png"))
        return
    path = os.path.join(OUT, f"adana_{name}_9x16.mp4")
    enc = Enc(path)
    xf = 0.3
    for i in range(int(total * FPS)):
        t = i / FPS
        k = max(j for j, sc in enumerate(scenes) if t >= sc["t0"])
        sc = scenes[k]
        lt = t - sc["t0"]
        im = scene_frame(sc, lt)
        if k > 0 and lt < xf:  # sahneler arası yumuşak geçiş
            p = scenes[k - 1]
            im = crossfade(scene_frame(p, p["t1"] - p["t0"] - 0.01), im, lt / xf)
        if sc["media"][0][0] != "kart":
            im = draw_subtitle(im, subtitle_at(sc, lt))
            im = top_tag(im, spec["part"], a=ease(seg(t, 0.2, 0.8)))
        enc.put(im)
    enc.close()
    print("bitti:", path, flush=True)


if __name__ == "__main__":
    names = sys.argv[1:] or list(VIDEOS)
    for n in names:
        render_video(n, preview=bool(os.environ.get("PREVIEW")))
