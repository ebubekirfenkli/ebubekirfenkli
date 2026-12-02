"""Orijinal logoyu koyu lacivert zeminden ayırır; logonun piksel renklerine dokunmaz.

Zemin rengi (1, 2, 27) üzerine bindirilmiş kabul edilen her piksel için
alfa = zeminden en fazla açılan kanalın oranı; renk = zemin + fark / alfa.
Sonuç aynı zemine geri bindirildiğinde orijinal görüntüyü verir.
"""
import os
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
src = Image.open(os.path.join(HERE, "logo_orijinal.webp")).convert("RGB")
im = np.array(src).astype(np.float64)
bg = np.array([1, 2, 27.0])
diff = im - bg
alpha = np.clip((np.maximum(diff, 0) / (255 - bg)).max(axis=2), 0, 1)
alpha = np.where(alpha < 0.05, 0, alpha)  # zemin gürültüsü
M = alpha > 0.25
rows = np.where(M.sum(1) > 4)[0]
cols = np.where(M.sum(0) > 4)[0]
y0, y1, x0, x1 = rows.min() - 16, rows.max() + 16, cols.min() - 16, cols.max() + 16
safe = np.maximum(alpha, 1e-6)[..., None]
rgb = np.clip(bg + diff / safe, 0, 255)
out = Image.fromarray(np.dstack([rgb, alpha * 255]).astype(np.uint8), "RGBA").crop((x0, y0, x1, y1))
out.save(os.path.join(HERE, "logo_seffaf.png"))

back = Image.new("RGBA", out.size, (1, 2, 27, 255))
back.alpha_composite(out)
d = np.abs(np.array(back.convert("RGB")).astype(int) - np.array(src.crop((x0, y0, x1, y1))).astype(int))
print("kırpma", (x0, y0, x1, y1), "boyut", out.size, "orijinalle maks fark", d.max(), "ortalama", round(d.mean(), 3))
