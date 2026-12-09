# Kronolojik sınav raporu — Çekya 1. Lig

Üretim: 2026-12-09T21:10:22Z · Model: `xi=0.001,ridge=2.0,new=0,dc=0,alpha=0.75`

Değerler log loss (düşük = iyi). Her tahmin yalnızca tahmin anından önceki verilerle yapılmıştır (haftalık yeniden eğitim).

## Dönem: calib (2024-07-01 → 2025-07-01), n=276

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 0.8994 | 0.5283 | 0.1812 | 0.6123 | 0.6948 | 0.6903 | 2.8345 | 0.9964 | 1.7526 |
| Yalnız Poisson güçleri | 0.9079 | 0.5336 | 0.1832 | 0.6087 | 0.6973 | 0.6843 | 2.8436 | 1.0 | 1.764 |
| Elo (sıralı lojit) | 0.8947 | 0.5249 | 0.1799 | 0.6087 | 0.6915 | 0.704 | 3.2315 | — | — |
| Lig frekansı | 1.0541 | 0.6365 | 0.2334 | 0.4674 | 0.6915 | 0.704 | 3.2315 | 1.0918 | 1.9367 |

Kalibrasyon (ECE): H 0.0578, D 0.0269, A 0.0513, OU2.5 0.0491, BTTS 0.0369
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.0
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 276}

## Dönem: test (2025-07-01 → bugün), n=135

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 0.982 | 0.5862 | 0.204 | 0.5111 | 0.6895 | 0.6976 | 2.9876 | 1.0809 | 1.7627 |
| Yalnız Poisson güçleri | 0.9807 | 0.585 | 0.2027 | 0.5333 | 0.7035 | 0.7112 | 3.0031 | 1.0496 | 1.74 |
| Elo (sıralı lojit) | 0.9903 | 0.5905 | 0.2061 | 0.5111 | 0.6864 | 0.6917 | 3.1562 | — | — |
| Lig frekansı | 1.0764 | 0.6531 | 0.2381 | 0.4148 | 0.6864 | 0.6917 | 3.1562 | 1.1395 | 1.8465 |

Kalibrasyon (ECE): H 0.059, D 0.0427, A 0.1113, OU2.5 0.0746, BTTS 0.0147
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.474
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 135}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=1.26: kalibrasyon dönemi 0.8994 → 0.8926; son sınavda 0.982 → 0.9883. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 0.899 / maç önü 0.899 / naif 1.0541 (n=276); t=45: model 0.731 / maç önü 0.899 / naif 0.8441 (n=276)
**test**: t=0: model 0.9561 / maç önü 0.9561 / naif 1.0331 (n=67); t=15: model 0.9031 / maç önü 0.9561 / naif 0.9599 (n=67); t=30: model 0.8131 / maç önü 0.9561 / naif 0.8405 (n=67); t=45: model 0.668 / maç önü 0.9561 / naif 0.7086 (n=67); t=60: model 0.5958 / maç önü 0.9561 / naif 0.6754 (n=67); t=75: model 0.416 / maç önü 0.9561 / naif 0.5452 (n=67)

**Güncel sezon (gol dakikalı maçlar)**: t=0: model 0.9561 / maç önü 0.9561 (n=67); t=15: model 0.9031 / maç önü 0.9561 (n=67); t=30: model 0.8131 / maç önü 0.9561 (n=67); t=45: model 0.668 / maç önü 0.9561 (n=67); t=60: model 0.5958 / maç önü 0.9561 (n=67); t=75: model 0.416 / maç önü 0.9561 (n=67)

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
