# Futbol Olasılık Analiz Motoru (FOAM)

Lig, kupa ve millî maçlar için istatistiksel maç olasılıkları. Maç başına: 1X2, çifte şans, beraberlikte iade,
handikap, olası skorlar ve fark, toplam gol dağılımı, alt/üst, karşılıklı gol, takım golü, tek/çift, gol yememe,
ilk/ikinci yarı ve İY/MS, iki yarıda gol, gol zamanları ve ilk gol, penaltıdan gol, millî maçlarda golcü
beklentisi. Canlı hesap (manuel giriş + tarihsel yeniden oynatma), hesaplayıcı (kulüp/millî), puan durumu ve
kronolojik sınav raporları, tahmin türü ve lig bazında başarı karnesi, otomatik veri denetimi, kupon oluşturucu
(`site/kupon/`) ve ana motordan bağımsız oran örüntüsü analizi (`site/oran/`). Çalışma zamanında hiçbir dil modeline veya ücretli API'ye bağlı değildir.

Site: https://kndlmrdrsn-maker.github.io/mac-olasiliklari-kendal/

- Teknik kararlar, kapsam ve kaynaklar: [docs/KARARLAR.md](docs/KARARLAR.md)
- Sınav raporları: [docs/raporlar/](docs/raporlar/) (her `--evaluate` derlemesinde yeniden üretilir)

## Sınav özeti (10 Aralık 2026 derlemesi)

Son sınav dönemi 2025-07-01 → bugün; her tahmin yalnızca o maçtan önce **bilinen** verilerle (Wikipedia'dan
tamamlanan, tarihi yaklaşık sonuçlar ancak sistemin ilk gördüğü günden ya da sezon sonundan sonra eğitime girer).
Log loss, düşük = iyi. Yayın kapısı: en az 100 sınav maçı ve model < frekans; tazelik kapısı: son sonuç ≤ 14 gün.

| Yarışma | n | Model 1X2 log loss | Frekans 1X2 log loss | Durum |
|---|---|---|---|---|
| Türkiye · Süper Lig | 431 | 0,987 | 1,077 | yayında |
| İngiltere · Premier League | 520 | 1,033 | 1,088 | yayında |
| İngiltere · Championship | 792 | 1,070 | 1,083 | yayında |
| Almanya · Bundesliga | 414 | 0,982 | 1,067 | yayında |
| Almanya · 2. Bundesliga | 432 | 1,046 | 1,062 | yayında |
| İspanya · La Liga | 532 | 0,969 | 1,060 | yayında |
| İspanya · Segunda División | 462 | 1,066 | 1,078 | veri eski |
| İtalya · Serie A | 520 | 0,978 | 1,082 | yayında |
| İtalya · Serie B | 380 | 1,026 | 1,073 | veri eski |
| Fransa · Ligue 1 | 423 | 0,994 | 1,064 | yayında |
| Fransa · Ligue 2 | 305 | 1,087 | 1,103 | veri eski |
| Hollanda · Eredivisie | 440 | 1,002 | 1,084 | yayında |
| Portekiz · Primeira Liga | 423 | 0,925 | 1,080 | yayında |
| Yunanistan · Super League | 270 | 0,913 | 1,068 | yayında |
| İskoçya · Premiership | 105 | 1,040 | 1,109 | veri eski |
| Çekya · 1. Lig | 135 | 0,982 | 1,076 | yayında |
| İsviçre · Super League | 77 | 1,064 | 1,107 | kapı geçilemedi |
| Avusturya · Bundesliga | 282 | 1,055 | 1,073 | yayında |
| Belçika · Pro League | 241 | 1,034 | 1,086 | veri eski |
| Kulüp kupaları (ortak model) | 778 | 0,966 | 1,031 | yayında |
| Dünya · Millî takım maçları | 1535 | 0,848 | 1,048 | yayında |
| Dünya · Kadın millî takım maçları | 974 | 0,795 | 1,000 | yayında |

### Tahmin türlerine göre başarı (bütün yarışmalar, son sınav)

"Doğru" = modelin en olası gördüğü seçenek gerçekleşti. Log loss yanında aynı türde lig frekansı (bilgisiz tahmin);
ECE = verilen olasılık ile gerçekleşme oranı arasındaki ortalama fark (olasılık güvenilirliği). Lig bazında tablo
sitede "Doğrulama" sekmesindedir.

| Tahmin türü | Maç | Doğru | Yanlış | Başarı | Log loss (model / frekans) | ECE |
|---|---|---|---|---|---|---|
| Maç sonucu (1X2) | 10471 | 5578 | 4893 | %53,3 | 0,965 / 1,062 | %4,1 |
| Çifte şans | 10471 | 8236 | 2235 | %78,7 | 0,498 / 0,560 | %2,5 |
| 1,5 Alt/Üst | 10471 | 8096 | 2375 | %77,3 | 0,527 / 0,534 | %2,8 |
| 2,5 Alt/Üst | 10471 | 5877 | 4594 | %56,1 | 0,679 / 0,686 | %2,9 |
| 3,5 Alt/Üst | 10471 | 7131 | 3340 | %68,1 | 0,619 / 0,626 | %3,8 |
| Karşılıklı gol | 10471 | 5838 | 4633 | %55,8 | 0,683 / 0,686 | %2,8 |
| Ev sahibi gol atar | 10471 | 8117 | 2354 | %77,5 | 0,502 / 0,539 | %3,0 |
| Deplasman gol atar | 10471 | 7366 | 3105 | %70,3 | 0,582 / 0,619 | %3,7 |
| Handikap (ev −1,5) | 10471 | 8180 | 2291 | %78,1 | 0,486 / 0,549 | %2,8 |
| Doğru skor | 10471 | 1296 | 9175 | %12,4 | 2,982 / 3,170 | %1,2 |
| İlk yarı sonucu | 6244 | 2732 | 3512 | %43,8 | 1,045 / 1,086 | %4,0 |
| İlk yarı 0,5 Alt/Üst | 6244 | 4544 | 1700 | %72,8 | 0,585 / 0,587 | %4,4 |
| İlk yarı / maç sonucu | 6244 | 2011 | 4233 | %32,2 | 1,871 / 1,958 | %4,0 |

Korner, kart, şut, isabetli şut, faul, ofsayt ve kulüp oyuncu istatistikleri için izinli ücretsiz güncel kaynak
bulunamadığından bu olaylar **hesaplanmaz**; arayüz bunları açıkça "hesaplanmıyor" olarak gösterir.

## Hızlı başlangıç (yerel)

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m engine.build              # günlük güncelleme (veri al, tahmin et, kaydet)
.venv\Scripts\python -m http.server 8765 --directory site
```

Sonra tarayıcıda `http://localhost:8765` adresini açın.

Derleme seçenekleri:

| Komut | Ne yapar | Süre (yaklaşık) |
|---|---|---|
| `python -m engine.build` | Veri alır, dondurulmuş hiperparametrelerle modeli yeniden eğitir, tahminleri kaydeder, `site/data` yazar | < 1 dk |
| `--evaluate` | + kronolojik sınav (kalibrasyon + son sınav + canlı yeniden oynatma) raporlarını yeniler | ~10 dk / lig |
| `--select` | + hiperparametre seçimini yeniden yapar (sezonda bir kez; model davranışını değiştirir) | ~10 dk / lig |
| `--offline` | Ağ kullanmaz, `data/raw` önbelleğiyle çalışır | — |
| `--leagues tr1` | Yalnızca verilen ligler | — |

## Dizin yapısı

```
engine/            Python motoru
  fetch.py         Merkezî, önbellekli veri alımı (OpenFootball, Wikipedia API)
  parse_*.py       Kaynak ayrıştırıcılar
  teams.py         Takım adı normalizasyonu
  data.py          Kaynak birleştirme, çapraz kontrol, veri kalite raporu
  model.py         Poisson + Elo→gol harmanı, yarı yapısı, ortak skor dağılımı, canlı durum
  markets.py       Ortak dağılımdan tüm pazarlar
  baselines.py     Kıyas modelleri (lig frekansı, Elo + sıralı lojit)
  backtest.py      İleri yürüyen sınav, hiperparametre seçimi, canlı yeniden oynatma sınavı
  clubs.py         Ligler arası kulüp güç puanı, kupa fikstürleri (Avrupa + yerel kupalar), kupa sınavı
  intl.py          Millî takım Elo'su, golcü payları, millî maç sınavı
  extras.py        Ek olaylar (gol dağılımı, fark, zamanlama, ilk gol, yarılar, penaltı)
  explain.py       Kurala dayalı Türkçe açıklamalar
  scorecard.py     Tahmin türü bazında başarı karnesi (doğru/yanlış, log loss, ECE, bootstrap aralığı), ileriye dönük puanlama
  openliga.py      OpenLigaDB bağdaştırıcısı (Bundesliga / 2. Bundesliga kesin başlama saatleri + sonuç çapraz kontrolü)
  build.py         Uçtan uca akış, tahmin kaydı, şampiyon/rakip, kesinti koruması, site verisi
veri_motoru/       Futbol Veri Motoru (izinli kaynaklara sınırlı HTTP erişimi, ayrıştırıcılar, sürümlü arşiv; kendi testleri)
site/              Statik arayüz (index.html, app.js, engine.js, style.css, data/*.json)
site/kupon/        Kupon oluşturucu (manuel, yüksek olasılık %60–90, sürpriz %20–40; model olasılığı ve adil oran)
site/oran/         Oran örüntüsü analizi (kullanıcının yerel CSV dosyası; tarayıcıda işlenir)
models/<lig>.json  Dondurulmuş model kartı (seçilen hiperparametreler + seçim tablosu)
data/state/        Ekleme-yalnız tahmin günlüğü ve "ilk görülme" kayıtları (depoya işlenir)
tests/             Ayrıştırıcı, tutarlılık, sızıntı ve JS/Python eşdeğerlik testleri
.github/workflows/update.yml  Günlük otomatik güncelleme + GitHub Pages yayını
```

## Yayındaki sürüm (Claude Artifact)

`https://claude.ai/artifact/GrYKPHVx6chpobDAYsWtKV` (slug `8063d30b-bcbe-4dc3-9ba7-730f444754a4`).
Anthropic barındırır; bilgisayarınızın açık olmasına bağlı değildir. Başlangıçta yalnızca sahibine
görünür; claude.ai'deki sayfadan paylaşılabilir. **9 Aralık 2026 verisinin anlık görüntüsüdür,
kendiliğinden güncellenmez** — sürekli güncelleme için aşağıdaki GitHub Pages kurulumu gerekir.

## İnternette sürekli ve otomatik çalıştırma (GitHub Pages, ücretsiz)

Bir GitHub hesabı gerekir (hesap açma/giriş adımı kullanıcıya aittir). Sıfır maliyet için depo
**herkese açık** olmalıdır: açık depolarda Actions dakikaları ve Pages ücretsizdir.

1. GitHub'da boş ve herkese açık bir depo oluşturun (ör. `mac-olasiliklari`).
2. Bu klasörde:
   ```powershell
   git init -b main
   git add .
   git commit -m "FOAM ilk sürüm"
   git remote add origin https://github.com/<kullanici>/mac-olasiliklari.git
   git push -u origin main
   ```
3. Depo → Settings → Pages → "Build and deployment" → Source: **GitHub Actions**.
4. Depo → Actions → "guncelle-ve-yayinla" → **Run workflow** (ilk yayın). Sonrasında her gün
   kendiliğinden çalışır. Adres: `https://<kullanici>.github.io/mac-olasiliklari/`.

## Sınırlar (özet)

- Güncel sezon sonuçlarının bir kısmı Wikipedia'dan gelir; tarih ve devre skoru içermez. Sınavda bu sonuçlar
  ancak bilindikleri günden sonra kullanılır; eski (iyimser) varsayımla duyarlılık sınavı ayrıca raporlanır.
- Oran örüntüsü analizi için izinli otomatik oran kaynağı yoktur; analiz yalnızca kullanıcının kendi indirdiği
  CSV ile çalışır ve geliştirici tarafından gerçek oran verisiyle sınanamamıştır (yalnızca sentetik testler).
- Kadro, sakatlık, ceza, haber, korner, kart, şut, faul, ofsayt, xG, taktik: izinli ücretsiz güncel kaynak yok;
  bu nedenle kadro açıklandığında tahmin güncelleme de yapılamaz.
- Gerçek canlı akış yok; canlı hesap manuel giriş ve tarihsel yeniden oynatma ile çalışır.
- Korner, kart, şut, faul, ofsayt, kulüp oyuncuları, kadro, xG, oran: izinli tarihçeli veri olmadığı için hesaplanmaz.
- Kapsam dışı ligler ve gerekçeleri sitede "Kapsam ve kaynaklar" sekmesinde listelenir (kaynakta güncel
  sonuç olmayan ligler, sınavı geçemeyen ligler, izinli kaynağı olmayan ülkeler).
- Kupalarda takımlardan birinin son 365 günde kapsanan maçlarda en az 10 kaydı yoksa maç listelenir, analiz edilmez.
- Kupa maçlarında tur atlama (uzatma/penaltı) hesaplanmaz; olasılıklar 90 dakika içindir.
- Olasılıklar bilgi amaçlıdır; bahis tavsiyesi değildir.
