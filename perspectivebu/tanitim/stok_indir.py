"""Tanıtım videosu için Pexels'ten dikey stok video arar ve indirir.

Kullanım:
  PEXELS_API_KEY=... python3 stok_indir.py           # anahtar ortam değişkeninden
  python3 stok_indir.py                              # anahtar ortamın "Network secrets" ayarındaysa

Her çekim için birkaç aday indirilir (stok/<çekim>/), seçim kurguda yapılır.
Kaynak, yazar ve bağlantı bilgileri stok/kaynaklar.csv dosyasına yazılır.

Pexels lisansı: ticari kullanım serbest, kaynak gösterme zorunlu değil (yine de
kaynaklar.csv saklanır). Tanınabilir kişilerin veya markaların göründüğü
görüntüler, kişiyi/markayı olumsuz ya da onaylıyormuş gibi gösterecek şekilde
kullanılmamalıdır.
"""
import csv
import json
import os
import sys
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "stok")
API = "https://api.pexels.com/videos/search"
KEY = os.environ.get("PEXELS_API_KEY", "proxy-injects-key")  # Network secrets kullanılıyorsa proxy değiştirir
PER_SHOT = 3

# çekim adı -> arama sorgusu (İngilizce sorgular Pexels'te daha iyi sonuç veriyor)
SHOTS = {
    "s1_dunya_bulut": "earth from space clouds aerial",
    "s2_kapadokya": "cappadocia hot air balloons",
    "s2_istanbul": "istanbul bosphorus mosque aerial",
    "s2_karadeniz": "black sea turkey highlands fog green mountains",
    "s2_pamukkale": "pamukkale travertines",
    "s2_mardin": "mardin old city stone street",
    "s3_japonya": "japan traditional street lanterns",
    "s3_italya": "italy historic city rooftops aerial",
    "s3_isvicre": "swiss alps lake mountains",
    "s3_afrika": "african savanna wildlife",
    "s3_guney_amerika": "machu picchu andes",
    "s4_festival": "lantern festival night",
    "s4_harita": "old map compass travel",
    "s4_ufuk": "traveler looking at horizon sunset road",
}


def get(url):
    req = urllib.request.Request(url, headers={"Authorization": KEY, "User-Agent": "stok-indir/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def best_file(video):
    """Dikey, en az 1080 genişlikte, mümkün olan en yakın 1080x1920 dosyayı seçer."""
    files = [f for f in video.get("video_files", []) if f.get("file_type") == "video/mp4" and f.get("width")]
    portrait = [f for f in files if f["height"] > f["width"]] or files
    good = [f for f in portrait if min(f["width"], f["height"]) >= 1080] or portrait
    return min(good, key=lambda f: abs(min(f["width"], f["height"]) - 1080)) if good else None


def main():
    os.makedirs(OUT, exist_ok=True)
    rows = []
    for shot, query in SHOTS.items():
        q = urllib.parse.urlencode({"query": query, "orientation": "portrait", "size": "medium", "per_page": 10})
        try:
            data = json.loads(get(f"{API}?{q}"))
        except Exception as e:  # noqa: BLE001
            print(f"[{shot}] arama başarısız: {e}", file=sys.stderr)
            continue
        vids = [v for v in data.get("videos", []) if 4 <= v.get("duration", 0) <= 40][:PER_SHOT]
        os.makedirs(os.path.join(OUT, shot), exist_ok=True)
        for i, v in enumerate(vids, 1):
            f = best_file(v)
            if not f:
                continue
            path = os.path.join(OUT, shot, f"{shot}_{i}_{v['id']}.mp4")
            if not os.path.exists(path):
                with open(path, "wb") as fh:
                    fh.write(get(f["link"]))
            rows.append([shot, path.replace(HERE + os.sep, ""), v["id"], v.get("url"), v.get("user", {}).get("name"),
                         f"{f['width']}x{f['height']}", v.get("duration")])
            print(f"[{shot}] {i}/{len(vids)} indirildi: {f['width']}x{f['height']}, {v.get('duration')} sn")
    with open(os.path.join(OUT, "kaynaklar.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["cekim", "dosya", "pexels_id", "pexels_sayfasi", "yazar", "cozunurluk", "sure_sn"])
        w.writerows(rows)
    print(f"Toplam {len(rows)} video, kaynaklar: stok/kaynaklar.csv")


if __name__ == "__main__":
    main()
