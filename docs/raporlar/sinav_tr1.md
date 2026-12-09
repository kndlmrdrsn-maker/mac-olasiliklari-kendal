# Kronolojik sınav raporu — Türkiye Süper Lig

Üretim: 2026-12-09T23:36:54Z · Model: `xi=0.001,ridge=2.0,new=0,dc=0,alpha=0.75`

Değerler log loss (düşük = iyi). Her tahmin yalnızca tahmin anından önceki verilerle yapılmıştır (haftalık yeniden eğitim).

## Dönem: calib (2024-07-01 → 2025-07-01), n=341

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 0.9478 | 0.5592 | 0.1916 | 0.5601 | 0.6713 | 0.6858 | 2.9726 | 1.0192 | 1.8725 |
| Yalnız Poisson güçleri | 0.9576 | 0.5665 | 0.1948 | 0.5396 | 0.6722 | 0.6807 | 2.9756 | 1.0175 | 1.8797 |
| Elo (sıralı lojit) | 0.9468 | 0.5582 | 0.1914 | 0.5455 | 0.6908 | 0.6849 | 3.2468 | — | — |
| Lig frekansı | 1.0507 | 0.6332 | 0.2264 | 0.4839 | 0.6908 | 0.6849 | 3.2468 | 1.0838 | 1.9973 |

Kalibrasyon (ECE): H 0.073, D 0.0149, A 0.0507, OU2.5 0.0325, BTTS 0.0136
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.012
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 341}

## Dönem: test (2025-07-01 → bugün), n=431

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 0.987 | 0.5902 | 0.1992 | 0.5081 | 0.6754 | 0.6977 | 2.9206 | 1.0331 | 1.8495 |
| Yalnız Poisson güçleri | 0.9867 | 0.5903 | 0.1992 | 0.5012 | 0.6759 | 0.6995 | 2.9159 | 1.0297 | 1.8562 |
| Elo (sıralı lojit) | 0.9874 | 0.5903 | 0.1991 | 0.5128 | 0.6892 | 0.6931 | 3.1037 | — | — |
| Lig frekansı | 1.0775 | 0.6524 | 0.23 | 0.4339 | 0.6892 | 0.6931 | 3.1037 | 1.1115 | 1.9692 |

Kalibrasyon (ECE): H 0.0542, D 0.0104, A 0.0636, OU2.5 0.0245, BTTS 0.0612
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.687
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 431}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=1.18: kalibrasyon dönemi 0.9478 → 0.9451; son sınavda 0.987 → 0.9872. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 0.9485 / maç önü 0.9485 / naif 1.0508 (n=337); t=45: model 0.8482 / maç önü 0.9485 / naif 0.9126 (n=337)
**test**: t=0: model 0.9798 / maç önü 0.9798 / naif 1.0796 (n=117); t=15: model 1.07 / maç önü 1.0836 / naif 1.0291 (n=27); t=30: model 1.077 / maç önü 1.0836 / naif 1.0357 (n=27); t=45: model 0.7865 / maç önü 0.9798 / naif 0.8585 (n=117); t=60: model 0.7191 / maç önü 1.0836 / naif 0.7581 (n=27); t=75: model 0.5871 / maç önü 1.0836 / naif 0.6943 (n=27)

**Güncel sezon (gol dakikalı maçlar)**: t=0: model 1.0836 / maç önü 1.0836 (n=27); t=15: model 1.07 / maç önü 1.0836 (n=27); t=30: model 1.077 / maç önü 1.0836 (n=27); t=45: model 0.961 / maç önü 1.0836 (n=27); t=60: model 0.7191 / maç önü 1.0836 (n=27); t=75: model 0.5871 / maç önü 1.0836 (n=27)

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
