# PerspectivEbu — Kanal Tanıtım Videosu · Üretim Planı

9:16 · 57 sn · Instagram Reels + YouTube Shorts + TikTok · Türkçe

## Paket içeriği (`out/`)

| Dosya | Ne işe yarar |
|---|---|
| `animatik_tanitim_9x16.mp4` | 57 sn ön kurgu. Zamanlama, sahne sırası ve altyazı yerleşimi için referans. Henüz çekilmemiş görüntülerin yerinde açıklamalı kartlar var. |
| `grafik_81il_harita.mp4` | Türkiye haritası, batıdan doğuya rota, 01→81 sayacı, "81 GÜNDE 81 İL" başlığı. Final kurguda doğrudan kullanılır. |
| `grafik_dunya_rota.mp4` | Türkiye'den dünya haritasına geçiş; Japonya, İtalya, İsviçre, Kenya ve Peru'ya rota yayları. |
| `grafik_final.mp4` | Marka finali: orijinal logo (netleşerek belirir), slogan, çağrı, @perspectivebu takip daveti. |
| `kelime_1..5_*.png` | ÜLKELER / KÜLTÜRLER / TARİH / COĞRAFYA / KEŞİF, şeffaf zeminli yazı katmanları. |
| `altyazi_tr.srt` | Türkçe altyazı. Konuşma metni kelimesi kelimesine korunmuştur. |

## Görsel kimlik

**Renk paleti.** Elektrik mavisi poster estetiği: derin lacivertten çivit-mavisine geçen zemin, üzerinde yumuşak camgöbeği ve mor ışık lekeleri, hafif film greni, pembe vurgu ve buz beyazı yazı. Bu aile logonun camgöbeği-pembe-mor renkleriyle doğal olarak uyumlu.

| Renk | Kod | Kullanım |
|---|---|---|
| Lacivert | `#060A2B` | Ana zemin, altyazı kutusu |
| Gece mavisi | `#0E1F7A` | Zemin geçişi |
| Elektrik mavisi | `#2448E8` | Türkiye dolgusu, ışık lekesi, logo arkası ışık |
| Camgöbeği | `#3FCBF5` | Işık lekesi, çağrı satırı |
| Mor | `#7B5CF2` | Işık lekesi, ikincil yazının tonu |
| Pembe | `#FF8ED3` | Rota, vurgu çizgileri, sahne etiketleri |
| Buz beyazı | `#E2EBFF` | Başlıklar ve altyazı |

Finalde posterlerdeki ince çizgi + halka öğesi var; ekranın üstünde ve altında simetrik olarak yer alıyor.

**Renk düzenlemesi.** Karakterin mevcut videosu sıcak amber ışıkta çekilmiş. Animatikte karakter çekimlerine soğuk bir düzenleme uygulandı: gölgeler çivite, orta tonlar hafif maviye çekildi. Yüz, saç ve göz rengi korundu; ten tonu parlak alanlarda doğal kalıyor. Yeni karakter çekimleri üretilirken soğuk mavi-mor ışık istenirse bu düzenlemeye gerek kalmaz. Stok görüntülere de aynı yönde bir renk düzenlemesi uygulanmalı.

**Yazı tipi.** Hedef font Gotham. Gönderilen Gotham paketi (freefontsfamily.com kaynaklı) iki nedenle kullanılmadı:

1. **Türkçe karakterleri eksik:** Dosyaların hiçbirinde Ğ, ğ, Ş, ş ve İ yok. Bu karakterler videoda kutucuk olarak çıkardı ("81 GÜNDE 81 İL", "DÜNYAYA BAŞKA BİR AÇIDAN BAK" gibi).
2. **Lisans:** Gotham ücretli bir font (Hoefler&Co / Monotype). Ücretsiz font sitelerindeki kopyalar resmî lisans içermez; markalı ticari bir videoda kullanılması hukuki risk taşır.

Lisanslı ve Türkçe karakterleri eksiksiz bir Gotham alındığında dosyalar `fonts/` klasörüne şu adlarla konur ve `render.py` onları kendiliğinden kullanır: `Gotham-Black.otf`, `Gotham-Bold.otf`, `Gotham-Medium.otf`, `Gotham-Book.otf`. Satın almadan önce Türkçe karakter desteği kontrol edilmeli. O zamana kadar geometrik yapısı Gotham'a en yakın açık lisanslı font olan **Montserrat** (SIL OFL) kullanılıyor; Türkçe karakterlerin tamamını içeriyor.

**Satır simetrisi.**
- Her satır görünen harf kenarlarına göre ortalanır; harflerin yan boşlukları ortalamayı kaydırmaz.
- İki yanda eşit kenar boşluğu bırakılır.
- Altyazılar tek bir kutu içinde, iki satır uzunluğu birbirine yakın olacak şekilde bölünür. Anlamı bölecek kırılmalar elle sabitlenmiştir.
- Final bloğu (logo + üç satır) tek parça hâlinde dikeyde ortalanır.

**Logo.** `marka/logo_seffaf.png`, orijinal logodan (`marka/logo_orijinal.webp`) yalnızca koyu lacivert zemin ayrılarak elde edildi; harf, sembol ve renklere dokunulmadı. Kontrol için aynı zemine geri bindirilip orijinalle karşılaştırıldı (`marka/logo_ayir.py`). Logonun kendisi "PerspectivEbu" yazısını içerdiği için finalde ayrıca isim satırı yok; isim iki kez tekrar etmiyor.

Grafikleri yeniden üretmek için: `python3 render.py <karakter_videosu.mp4> <geo_klasoru>`.
Harita verisi: Natural Earth (world-atlas 2.0.2), kamu malı.

## Brifteki zamanlamada düzeltme

Brifteki sahne saniyeleri konuşma metniyle örtüşmüyor. Seslendirme doğal tempoda (~2,3 kelime/sn) okunduğunda:

- "81 ilini 81 günde" cümlesi 13–17. saniyeye düşüyor (brifte harita 20–29 arası),
- dünya cümleleri 17–28'e düşüyor (brifte 29–42).

Görüntü ile söz kaymasın diye sahneler sese göre yeniden zamanlandı. Metin değişmedi:

| Sahne | Süre | Konuşma | Görüntü |
|---|---|---|---|
| 1 · Açılış | 0:00–0:10 | "Merhaba! … hikâye var?" | 0–4 uzaydan Dünya + bulut geçişi, 4–10 sunucu kadraja girer, kamera yavaşça yaklaşır |
| 2 · Türkiye | 0:10–0:17 | "İşte biz … 81 günde birlikte keşfedeceğiz." | 10–13 Kapadokya, İstanbul, Karadeniz, Pamukkale, Mardin (0,5'er sn), 13–17 harita grafiği |
| 3 · Dünya | 0:17–0:28 | "Sonra rotamızı … güzelliklerini tanıyacağız." | 17–20,5 dünya rota grafiği, 20,5–28 Japonya, İtalya, İsviçre, Afrika, Güney Amerika + 5 anahtar kelime |
| 4 · Hikâyeler | 0:28–0:40 | "Bazen şaşıracağız … hikâyeleri de keşfedeceğiz." | 28–35 festival / eski harita / ufka bakış, 35–40 sunucu yeniden kadrajda |
| 5 · Davet | 0:40–0:47 | "Hazırsan çantamızı … sen de katıl." | Sunucu yakın plan, "çantamızı hazırlayalım"da küçük el hareketi |
| 6 · Final | 0:47–0:57 | "PerspectivEbu. Dünyaya başka bir açıdan bak!" | Marka finali |

Sunucunun konuştuğu toplam süre yaklaşık 19 sn (S1, S4 sonu, S5). Geri kalan kısımda karakterin sesi görüntülerin üzerinden devam eder.

## Üretim sırası

### 1. Karakter sabitleme (en kritik adım)

Elimizdeki referans yalnızca yüz yakın planı: 16:9, 8 sn, kıyafet görünmüyor. 9:16 bel planı için karakterin kıyafeti henüz tanımlı değil. Kıyafet bir kez seçilip **karakter kartı** olarak sabitlenmezse her sahnede farklı üretilir.

Karakter referanslı bir görsel modeliyle (ör. Flux Kontext, Midjourney karakter referansı, Gemini görsel düzenleme) referans kareden 3 görsel üret: yakın plan, göğüs planı, bel planı. Hepsi 9:16, aynı kıyafet ve aynı ışıkla.

Önerilen kıyafet ve ortam (gezgin kimliği, mavi paletle uyumlu):

> Same woman as reference image, identical face, honey-blonde layered hair with curtain bangs, amber-brown eyes. Wearing a deep navy lightweight utility jacket over a plain white t-shirt, thin leather backpack strap on one shoulder. Cool blue-violet rim light with soft cyan fill, softly blurred background of an old stone street at blue hour. Vertical 9:16, medium shot, looking directly into the camera, natural skin texture, cinematic, photorealistic.

### 2. Seslendirme

Videoda kullanılacak bütün ses bu adımda üretilir. Ses tek parça kaydedilir ve `altyazi_tr.srt` ile hizalanır.

- **Araç:** ElevenLabs (Multilingual model, Türkçe) ya da gerçek bir seslendirme sanatçısı. Sanatçı en doğal sonucu verir.
- **Ton:** sıcak, 25–30 yaş kadın sesi, orta tempo.
- **Duraklamalar:** "Merhaba!" sonrasında, "İşte biz," sonrasında ve "PerspectivEbu." sonrasında kısa duraklama.
- **Telaffuz:** "PerspectivEbu" okunuşu "Perspektiv-Ebu" olarak sabitlenmeli. Önce bu kelime tek başına test edilmeli.

### 3. Konuşan sunucu çekimleri

Karakter kartı görseli ile ilgili ses parçası bir dudak senkronu aracına verilir (ör. HeyGen Avatar IV, Hedra, Kling dudak senkronu). Her araç farklı sonuç verdiği için önce 5 sn'lik bir test yapılmalı.

| Çekim | Ses aralığı | Kamera |
|---|---|---|
| S1 | 0:04–0:10,5 | Göğüs planı, yavaş itme (push-in) |
| S4 | 0:35–0:40,4 | Göğüs planı, sabit |
| S5 | 0:40,4–0:47,4 | Yakın plan, hafif itme, "çantamızı hazırlayalım"da omuzdaki askıyı tutma hareketi |

### 4. Ara görüntüler (B-roll)

Brif "gerçek coğrafi ve kültürel görüntüler" istiyor. Bu yüzden gerçek mekânlar için yapay zekâ yerine **lisanslı stok görüntü** öneriyorum. Yapay zekâ ünlü mekânları yanlış çizebilir (yanlış minare sayısı, olmayan bina gibi), bu da kanalın doğruluk iddiasını zedeler.

- **Ücretsiz:** Pexels, Pixabay (ticari kullanıma uygun).
- **Ücretli, daha sinematik:** Artgrid, Storyblocks.
- Her biri 4K, dikey kırpmaya uygun, drone veya yavaş kamera hareketli olmalı.

Yapay zekâ ile üretilecek tek çekim açılış, çünkü gerçek bir mekân değil (Veo / Kling / Runway):

> Cinematic shot from space slowly approaching planet Earth at sunrise, then diving down through soft golden clouds, revealing mountains and a coastline below. Smooth continuous camera move, photorealistic, natural colors, no text, vertical 9:16, 4 seconds.

### 5. Müzik

- **Kaynak:** YouTube Ses Kitaplığı (ücretsiz), Artlist ya da Epidemic Sound (abonelik). Abonelikte lisans belgesi saklanmalı.
- **Yapı:** 0–10 merak uyandıran sade giriş, 10–28 yükselen ritim, 28–47 sıcak ve geniş bir doruk, 47–57 kapanış vuruşu ve kuyruk.
- **Ses dengesi:** müzik, konuşmanın altında −18 / −20 dB kalmalı.

### 6. Kurgu

Animatik zaman çizelgesi birebir kullanılır. Yer tutucular gerçek görüntülerle değiştirilir; harita, dünya, kelime ve final grafikleri olduğu gibi konur. Final alanına orijinal logo eklenir. Altyazı SRT'den alınır, ekran yerleşimi animatikteki güvenli alanda (y ≈ 1300–1450) kalır.

## Dikkat edilmesi gerekenler

- **Yapay zekâ etiketi:** Sunucu gerçekçi bir yapay zekâ karakteri. YouTube, gerçekçi sentetik içerik için yükleme sırasında "değiştirilmiş veya sentetik içerik" beyanı istiyor; Meta bu tür içerikleri "AI info" etiketiyle işaretliyor; TikTok da gerçekçi yapay zekâ içeriği için "AI-generated" etiketini zorunlu tutuyor. Beyanın yapılması hem kural gereği hem de izleyici güveni için doğru olur.
- **Logo:** Elimizdeki dosya 1536×1024 piksel. 4K kurgu ya da büyük ekran için vektörel (SVG/AI) sürümü gerekir.
- **Takip daveti:** Final kartında kullanıcı adı @perspectivebu, altında Instagram · YouTube · TikTok.
