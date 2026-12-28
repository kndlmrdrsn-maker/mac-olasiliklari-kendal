# Kronolojik sınav raporu — Portekiz Primeira Liga

Üretim: 2026-12-28T13:40:40Z · Model: `xi=0.002,ridge=2.0,new=0,dc=0,alpha=0.25`

Değerler log loss (düşük = iyi). Her tahmin yalnızca tahmin anından önceki verilerle yapılmıştır (haftalık yeniden eğitim).

## Dönem: calib (2024-07-01 → 2025-07-01), n=306

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 0.9471 | 0.5607 | 0.1872 | 0.5327 | 0.6724 | 0.6976 | 2.7204 | 1.0021 | 1.7938 |
| Yalnız Poisson güçleri | 0.9469 | 0.5606 | 0.1871 | 0.5294 | 0.6755 | 0.7003 | 2.7243 | 1.0012 | 1.7931 |
| Elo (sıralı lojit) | 0.9525 | 0.5645 | 0.1893 | 0.549 | 0.6942 | 0.6928 | 3.0219 | — | — |
| Lig frekansı | 1.0814 | 0.6542 | 0.2303 | 0.4314 | 0.6942 | 0.6928 | 3.0219 | 1.0774 | 1.9422 |

Kalibrasyon (ECE): H 0.0315, D 0.023, A 0.0523, OU2.5 0.0241, BTTS 0.0739
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.0
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 306}

## Dönem: test (2025-07-01 → bugün), n=442

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 0.9231 | 0.5458 | 0.1789 | 0.5588 | 0.6749 | 0.6888 | 2.8089 | 0.9706 | 1.7833 |
| Yalnız Poisson güçleri | 0.9218 | 0.5449 | 0.1787 | 0.5566 | 0.6763 | 0.6894 | 2.8103 | 0.9698 | 1.7808 |
| Elo (sıralı lojit) | 0.9295 | 0.5498 | 0.1802 | 0.5588 | 0.6904 | 0.6936 | 3.0613 | — | — |
| Lig frekansı | 1.0829 | 0.6564 | 0.2319 | 0.4095 | 0.6904 | 0.6936 | 3.0613 | 1.0775 | 1.9539 |

Kalibrasyon (ECE): H 0.0636, D 0.0376, A 0.0498, OU2.5 0.0468, BTTS 0.0261
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.167
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 442}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=1.08: kalibrasyon dönemi 0.9471 → 0.9465; son sınavda 0.9231 → 0.922. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 0.9473 / maç önü 0.9473 / naif 1.0814 (n=306); t=45: model 0.7923 / maç önü 0.9473 / naif 0.8649 (n=306)
**test**: t=0: model 0.9255 / maç önü 0.9255 / naif 1.0835 (n=364); t=45: model 0.7876 / maç önü 0.9255 / naif 0.8764 (n=364)

**Güncel sezon (gol dakikalı maçlar)**: t=0: model 0.9361 / maç önü 0.9361 (n=58); t=45: model 0.766 / maç önü 0.9361 (n=58)

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
