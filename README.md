# Futbol Olasılık Analiz Motoru (FOAM)

Süper Lig öncelikli, istatistiksel maç olasılıkları: maç önü (1X2, skorlar, alt/üst, karşılıklı gol,
ilk/ikinci yarı, İY/MS, çifte şans, takım golü, handikap), canlı hesap (manuel giriş + tarihsel
yeniden oynatma) ve kronolojik sınav raporları. Çalışma zamanında hiçbir dil modeline bağlı değildir.

- Teknik kararlar ve gerekçeler: [docs/KARARLAR.md](docs/KARARLAR.md)
- Sınav raporları: [docs/raporlar/](docs/raporlar/) (her `--evaluate` derlemesinde yeniden üretilir)

## Sınav özeti (9 Aralık 2026 derlemesi)

Son sınav dönemi 2025-07-01 → bugün; her tahmin yalnızca o haftadan önceki verilerle. Log loss, düşük = iyi.

| Lig | n | Model 1X2 | Elo 1X2 | Lig frekansı 1X2 | Model 2,5 Ü/A | Frekans 2,5 Ü/A | Model KG | Frekans KG | Canlı 45' (maç önü → devre) |
|---|---|---|---|---|---|---|---|---|---|
| Süper Lig | 431 | 0,983 | 0,984 | 1,078 | 0,680 | 0,689 | **0,699** | 0,693 | 1,007 → 0,803 (n=126) |
| Eredivisie | 440 | 1,001 | 1,000 | 1,084 | 0,645 | 0,656 | 0,651 | 0,665 | 0,989 → 0,785 (n=368) |
| Primeira Liga | 423 | 0,925 | 0,933 | 1,080 | 0,678 | 0,690 | 0,691 | 0,694 | 0,930 → 0,789 (n=368) |

Kalın: model lig frekansını geçemedi (Süper Lig karşılıklı gol); arayüz bunu ilgili pazarda rozetle gösterir.
Ayrıntı ve kalibrasyon: `docs/raporlar/`.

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
  explain.py       Kurala dayalı Türkçe açıklamalar
  build.py         Uçtan uca akış, tahmin kaydı, site verisi
site/              Statik arayüz (index.html, app.js, engine.js, style.css, data/*.json)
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

- Güncel sezon sonuçları Wikipedia'dan gelir; tarih ve devre skoru içermez (tarih = planlanan fikstür tarihi).
- Gerçek canlı akış yok; canlı hesap manuel giriş ve tarihsel yeniden oynatma ile çalışır.
- Korner, kart, şut, oyuncu, kadro, xG, oran: izinli tarihçeli veri olmadığı için kapsam dışı.
- TFF 1. Lig ve kupa (tur atlama): yetersiz veri nedeniyle kapsam dışı.
- Olasılıklar bilgi amaçlıdır; bahis tavsiyesi değildir.
