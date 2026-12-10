# Futbol Olasılık Analiz Motoru (FOAM)

Dünyanın en önemli 15 ligi (her ülkeden en üst lig), kupalar, kıta kulüp turnuvaları ve millî maçlar için istatistiksel
olasılıklar: maç sonucu, ilk/ikinci yarı, karşılıklı gol, gol alt/üst, olası skorlar, korner, kart, penaltı ve duran top.
Kupon oluşturucu (`site/kupon/`) ve bağımsız oran örüntüsü analizi (`site/oran/`). Çalışma zamanında hiçbir dil modeline veya ücretli API'ye bağlı değildir.

Site: https://kndlmrdrsn-maker.github.io/mac-olasiliklari-kendal/

- Teknik kararlar, kapsam ve kaynaklar: [docs/KARARLAR.md](docs/KARARLAR.md)
- Sınav raporları: [docs/raporlar/](docs/raporlar/) (her `--evaluate` derlemesinde yeniden üretilir)

## Sınav özeti (10 Aralık 2026 derlemesi)

Son sınav dönemi 2025-07-01 → bugün; her tahmin yalnızca o maçtan önce bilinen verilerle. Log loss, düşük = iyi.
Yayın kapısı: en az 100 sınav maçı ve model < frekans; tazelik kapısı: son sonuç ≤ 14 gün.

| Yarışma | n | Model 1X2 log loss | Frekans 1X2 log loss | Durum |
|---|---|---|---|---|
| Türkiye · Süper Lig | 431 | 0,987 | 1,077 | yayında |
| İngiltere · Premier League | 520 | 1,033 | 1,088 | yayında |
| Almanya · Bundesliga | 414 | 0,982 | 1,067 | yayında |
| İspanya · La Liga | 532 | 0,969 | 1,060 | yayında |
| İtalya · Serie A | 520 | 0,978 | 1,082 | yayında |
| Fransa · Ligue 1 | 423 | 0,994 | 1,064 | yayında |
| Hollanda · Eredivisie | 440 | 1,002 | 1,084 | yayında |
| Portekiz · Primeira Liga | 423 | 0,925 | 1,080 | yayında |
| Yunanistan · Super League | 270 | 0,913 | 1,068 | yayında |
| İskoçya · Premiership | 105 | 1,040 | 1,109 | veri eski |
| Çekya · 1. Lig | 135 | 0,982 | 1,076 | yayında |
| İsviçre · Super League | 77 | 1,064 | 1,107 | sınav yetersiz |
| Avusturya · Bundesliga | 282 | 1,055 | 1,073 | yayında |
| Belçika · Pro League | 241 | 1,034 | 1,086 | veri eski |
| Brezilya · Série A | 644 | 1,007 | 1,045 | yayında |
| Dünya · Millî takım maçları | 1535 | 0,848 | 1,048 | yayında |
| Dünya · Kadın millî takım maçları | 974 | 0,795 | 1,000 | yayında |
| Kulüp kupaları (ortak model) | 730 | 0,995 | 1,032 | yayında |

### Tahmin türlerine göre başarı (bütün yarışmalar)

| Tahmin türü | Maç | Doğru | Yanlış | Başarı | Log loss (model / frekans) | ECE |
|---|---|---|---|---|---|---|
| Maç sonucu (1X2) | 8696 | 4799 | 3897 | %55,2 | 0,944 / 1,057 | %4,0 |
| Çifte şans | 8696 | 6938 | 1758 | %79,8 | 0,480 / 0,553 | %2,6 |
| 1,5 Alt/Üst | 8696 | 6769 | 1927 | %77,8 | 0,521 / 0,529 | %2,5 |
| 2,5 Alt/Üst | 8696 | 4910 | 3786 | %56,5 | 0,676 / 0,685 | %3,0 |
| 3,5 Alt/Üst | 8696 | 5861 | 2835 | %67,4 | 0,624 / 0,632 | %3,9 |
| Karşılıklı gol | 8696 | 4845 | 3851 | %55,7 | 0,682 / 0,686 | %2,7 |
| Ev sahibi gol atar | 8696 | 6751 | 1945 | %77,6 | 0,495 / 0,540 | %3,3 |
| Deplasman gol atar | 8696 | 6093 | 2603 | %70,1 | 0,582 / 0,623 | %3,4 |
| Handikap (ev −1,5) | 8696 | 6723 | 1973 | %77,3 | 0,491 / 0,564 | %2,8 |
| Doğru skor | 8696 | 1067 | 7629 | %12,3 | 2,992 / 3,204 | %1,3 |
| İlk yarı sonucu | 5235 | 2290 | 2945 | %43,7 | 1,038 / 1,085 | %4,1 |
| İlk yarı 0,5 Alt/Üst | 5235 | 3830 | 1405 | %73,2 | 0,580 / 0,582 | %4,0 |
| İlk yarı / maç sonucu | 5235 | 1737 | 3498 | %33,2 | 1,854 / 1,950 | %4,2 |

### Korner, kart, penaltı, duran top (5 büyük lig + UEFA kupaları, kaynak 11footy)

| Tahmin türü | Maç | Doğru | Yanlış | Başarı | Log loss (model / frekans) | ECE |
|---|---|---|---|---|---|---|
| Korner 9,5 alt/üst | 2537 | 1431 | 1106 | %56,4 | 0,685 / 0,692 | %5,1 |
| Daha çok korner (ev / eşit / deplasman) | 2537 | 1477 | 1060 | %58,2 | 0,893 / 0,935 | %5,5 |
| Sarı kart 4,5 alt/üst | 2537 | 1649 | 888 | %65,0 | 0,632 / 0,648 | %4,1 |
| Kırmızı kart var/yok | 2537 | 2120 | 417 | %83,6 | 0,441 / 0,442 | %1,7 |
| Penaltı var/yok | 2537 | 1874 | 663 | %73,9 | 0,572 / 0,572 | %2,7 |
| Duran toptan gol var/yok | 2068 | 1234 | 834 | %59,7 | 0,671 / 0,671 | %2,7 |

Kategori bir yarışmada frekansı geçemezse o yarışmada model yerine son 365 günün ortalaması "lig ortalaması" etiketiyle
gösterilir (ayrıntı: [docs/KARARLAR.md](docs/KARARLAR.md) §10).

Şut, faul, ofsayt ve kulüp oyuncu istatistikleri hesaplanmaz; korner ve kart yalnızca 11footy kapsamındaki yarışmalarda.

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
  events.py        Korner, kart, penaltı, duran top modeli ve sınavı (11footy)
  protect.py       Siteyi şifreler (gizli yayın); protect_assets/ giriş sayfası ve hizmet çalışanı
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
- Kadro, sakatlık, ceza, haber ve gerçek bahis oranı: izinli ücretsiz güncel kaynak yok; modele girmez.
- Korner/kart/penaltı/duran top yalnızca 5 büyük lig ve UEFA kupalarında; 11footy sürümü birkaç haftada bir yenilenir.
- Gerçek canlı akış yok; canlı hesap manuel giriş ve tarihsel yeniden oynatma ile çalışır.
- Korner, kart, şut, faul, ofsayt, kulüp oyuncuları, kadro, xG, oran: izinli tarihçeli veri olmadığı için hesaplanmaz.
- Kapsam dışı ligler ve gerekçeleri sitede "Kapsam ve kaynaklar" sekmesinde listelenir (kaynakta güncel
  sonuç olmayan ligler, sınavı geçemeyen ligler, izinli kaynağı olmayan ülkeler).
- Kupalarda takımlardan birinin son 365 günde kapsanan maçlarda en az 10 kaydı yoksa maç listelenir, analiz edilmez.
- Kupa maçlarında tur atlama (uzatma/penaltı) hesaplanmaz; olasılıklar 90 dakika içindir.
- Olasılıklar bilgi amaçlıdır; bahis tavsiyesi değildir.

## Gizli yayın (yalnızca sahibinin erişimi)

Actions değişkeni `SITE_REPO` (yayın deposu, `sahip/ad`) tanımlıysa site şifrelenip o depoya gönderilir ve bu depoda
açık site yayımlanmaz. Gerekenler: yayın deposunda yazma izinli dağıtım anahtarı (Deploy key) ve bu depoda
`SITE_DEPLOY_KEY` (anahtarın gizli yarısı) ile `SITE_PASSWORD` (en az 12 karakter) Actions gizlileri.
Ayrıntı: [docs/KARARLAR.md](docs/KARARLAR.md) §11.
