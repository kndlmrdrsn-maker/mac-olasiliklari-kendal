# Kronolojik sınav raporu — Türkiye Süper Lig

Üretim: 2026-12-09T20:19:06Z · Model: `xi=0.001,ridge=2.0,new=0,dc=0,alpha=1.0`

Değerler log loss (düşük = iyi). Her tahmin yalnızca tahmin anından önceki verilerle yapılmıştır (haftalık yeniden eğitim).

## Dönem: calib (2024-07-01 → 2025-07-01), n=341

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 0.9473 | 0.5586 | 0.1914 | 0.5718 | 0.675 | 0.6902 | 2.9815 | 1.0216 | 1.874 |
| Yalnız Poisson güçleri | 0.9577 | 0.5666 | 0.1948 | 0.5367 | 0.6722 | 0.6807 | 2.9756 | 1.0175 | 1.8797 |
| Elo (sıralı lojit) | 0.9468 | 0.5582 | 0.1914 | 0.5455 | 0.6908 | 0.6849 | 3.2468 | — | — |
| Lig frekansı | 1.0507 | 0.6332 | 0.2264 | 0.4839 | 0.6908 | 0.6849 | 3.2468 | 1.084 | 1.9977 |

Kalibrasyon (ECE): H 0.0466, D 0.0139, A 0.0544, OU2.5 0.0262, BTTS 0.0151
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.012
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 341}

## Dönem: test (2025-07-01 → bugün), n=431

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 0.9833 | 0.5873 | 0.1976 | 0.5336 | 0.6795 | 0.6985 | 2.9227 | 1.0264 | 1.8571 |
| Yalnız Poisson güçleri | 0.9871 | 0.5907 | 0.1993 | 0.5081 | 0.6772 | 0.6977 | 2.9146 | 1.0228 | 1.8676 |
| Elo (sıralı lojit) | 0.9836 | 0.5872 | 0.1973 | 0.5244 | 0.6892 | 0.6931 | 3.1037 | — | — |
| Lig frekansı | 1.0775 | 0.6524 | 0.23 | 0.4339 | 0.6892 | 0.6931 | 3.1037 | 1.0993 | 1.9696 |

Kalibrasyon (ECE): H 0.0618, D 0.0114, A 0.0599, OU2.5 0.0161, BTTS 0.062
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.687
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 431}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=1.14: kalibrasyon dönemi 0.9473 → 0.9457; son sınavda 0.9833 → 0.9842. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 0.9479 / maç önü 0.9479 / naif 1.0508 (n=337); t=45: model 0.8469 / maç önü 0.9479 / naif 0.9128 (n=337)
**test**: t=0: model 1.0066 / maç önü 1.0066 / naif 1.1016 (n=126); t=15: model 1.0655 / maç önü 1.0816 / naif 1.0293 (n=27); t=30: model 1.0758 / maç önü 1.0816 / naif 1.0359 (n=27); t=45: model 0.803 / maç önü 1.0066 / naif 0.871 (n=126); t=60: model 0.7144 / maç önü 1.0816 / naif 0.7585 (n=27); t=75: model 0.5851 / maç önü 1.0816 / naif 0.6941 (n=27)

**Güncel sezon (gol dakikalı maçlar)**: t=0: model 1.0816 / maç önü 1.0816 (n=27); t=15: model 1.0655 / maç önü 1.0816 (n=27); t=30: model 1.0758 / maç önü 1.0816 (n=27); t=45: model 0.9599 / maç önü 1.0816 (n=27); t=60: model 0.7144 / maç önü 1.0816 (n=27); t=75: model 0.5851 / maç önü 1.0816 (n=27)

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
