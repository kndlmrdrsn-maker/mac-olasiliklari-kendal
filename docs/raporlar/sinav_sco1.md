# Kronolojik sınav raporu — İskoçya Premiership

Üretim: 2026-12-09T21:10:06Z · Model: `xi=0.001,ridge=8.0,new=0,dc=0,alpha=0.5`

Değerler log loss (düşük = iyi). Her tahmin yalnızca tahmin anından önceki verilerle yapılmıştır (haftalık yeniden eğitim).

## Dönem: calib (2024-07-01 → 2025-07-01), n=228

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 0.9693 | 0.5729 | 0.2048 | 0.5351 | 0.6754 | 0.6795 | 2.9425 | 1.0502 | 1.8635 |
| Yalnız Poisson güçleri | 0.9692 | 0.5738 | 0.2046 | 0.557 | 0.6779 | 0.6788 | 2.9491 | 1.0495 | 1.8641 |
| Elo (sıralı lojit) | 0.9764 | 0.5783 | 0.2075 | 0.5395 | 0.6808 | 0.6926 | 3.2611 | — | — |
| Lig frekansı | 1.055 | 0.6369 | 0.2337 | 0.4737 | 0.6808 | 0.6926 | 3.2611 | 1.0975 | 1.972 |

Kalibrasyon (ECE): H 0.0628, D 0.0299, A 0.0556, OU2.5 0.0822, BTTS 0.0291
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.0
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 228}

## Dönem: test (2025-07-01 → bugün), n=105

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 1.0403 | 0.6287 | 0.2096 | 0.4667 | 0.7016 | 0.6835 | 2.878 | 1.1304 | 2.0229 |
| Yalnız Poisson güçleri | 1.0354 | 0.6249 | 0.2078 | 0.4571 | 0.714 | 0.6863 | 2.8998 | 1.1338 | 2.0221 |
| Elo (sıralı lojit) | 1.0423 | 0.6297 | 0.2101 | 0.4762 | 0.6937 | 0.6913 | 3.0087 | — | — |
| Lig frekansı | 1.1089 | 0.674 | 0.2314 | 0.3714 | 0.6937 | 0.6913 | 3.0087 | 1.1078 | 2.0542 |

Kalibrasyon (ECE): H 0.1261, D 0.0559, A 0.0796, OU2.5 0.0408, BTTS 0.0306
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.0
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 105}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=1.02: kalibrasyon dönemi 0.9693 → 0.9693; son sınavda 1.0403 → 1.0413. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 0.9679 / maç önü 0.9679 / naif 1.055 (n=228); t=45: model 0.7927 / maç önü 0.9679 / naif 0.8748 (n=228)
**test**: t=0: model 1.0421 / maç önü 1.0421 / naif 1.1089 (n=105); t=15: model 0.8453 / maç önü 1.0251 / naif 0.858 (n=42); t=30: model 0.8539 / maç önü 1.0251 / naif 0.8966 (n=42); t=45: model 0.8551 / maç önü 1.0421 / naif 0.9458 (n=105); t=60: model 0.7402 / maç önü 1.0251 / naif 0.8381 (n=42); t=75: model 0.6149 / maç önü 1.0251 / naif 0.7168 (n=42)

**Güncel sezon (gol dakikalı maçlar)**: t=0: model 1.0251 / maç önü 1.0251 (n=42); t=15: model 0.8453 / maç önü 1.0251 (n=42); t=30: model 0.8539 / maç önü 1.0251 (n=42); t=45: model 0.7401 / maç önü 1.0251 (n=42); t=60: model 0.7402 / maç önü 1.0251 (n=42); t=75: model 0.6149 / maç önü 1.0251 (n=42)

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
