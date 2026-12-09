# Kronolojik sınav raporu — Almanya 2. Bundesliga

Üretim: 2026-12-09T20:20:41Z · Model: `xi=0.001,ridge=8.0,new=0,dc=0,alpha=0.5`

Değerler log loss (düşük = iyi). Her tahmin yalnızca tahmin anından önceki verilerle yapılmıştır (haftalık yeniden eğitim).

## Dönem: calib (2024-07-01 → 2025-07-01), n=306

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 1.0771 | 0.6519 | 0.2243 | 0.4118 | 0.668 | 0.6727 | 3.1027 | 1.0636 | 2.0398 |
| Yalnız Poisson güçleri | 1.0753 | 0.6511 | 0.224 | 0.4085 | 0.6662 | 0.6733 | 3.105 | 1.0604 | 2.0354 |
| Elo (sıralı lojit) | 1.0792 | 0.653 | 0.2251 | 0.4216 | 0.6751 | 0.676 | 3.1918 | — | — |
| Lig frekansı | 1.0943 | 0.6637 | 0.2298 | 0.4052 | 0.6751 | 0.676 | 3.1918 | 1.0728 | 2.0696 |

Kalibrasyon (ECE): H 0.082, D 0.0427, A 0.0374, OU2.5 0.0204, BTTS 0.0141
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.0
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 306}

## Dönem: test (2025-07-01 → bugün), n=432

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 1.046 | 0.6294 | 0.222 | 0.463 | 0.6827 | 0.6883 | 3.0378 | 1.0616 | 1.9475 |
| Yalnız Poisson güçleri | 1.0476 | 0.6307 | 0.2228 | 0.463 | 0.6886 | 0.6974 | 3.0517 | 1.0654 | 1.9498 |
| Elo (sıralı lojit) | 1.0479 | 0.6307 | 0.2224 | 0.4583 | 0.6799 | 0.6794 | 3.1243 | — | — |
| Lig frekansı | 1.0617 | 0.6411 | 0.2273 | 0.4676 | 0.6799 | 0.6794 | 3.1243 | 1.0669 | 1.9639 |

Kalibrasyon (ECE): H 0.0506, D 0.0045, A 0.0302, OU2.5 0.0273, BTTS 0.0979
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.208
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 432}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=0.68: kalibrasyon dönemi 1.0771 → 1.0716; son sınavda 1.046 → 1.0534. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 1.077 / maç önü 1.077 / naif 1.0943 (n=306); t=15: model 0.7431 / maç önü 0.8908 / naif 0.7034 (n=45); t=30: model 0.6808 / maç önü 0.8908 / naif 0.6466 (n=45); t=45: model 0.9519 / maç önü 1.077 / naif 0.9955 (n=306); t=60: model 0.4309 / maç önü 0.8908 / naif 0.46 (n=45); t=75: model 0.331 / maç önü 0.8908 / naif 0.4272 (n=45)
**test**: t=0: model 1.0544 / maç önü 1.0544 / naif 1.0663 (n=342); t=15: model 0.8457 / maç önü 0.9506 / naif 0.8457 (n=90); t=30: model 0.7743 / maç önü 0.9506 / naif 0.7546 (n=90); t=45: model 0.8663 / maç önü 1.0544 / naif 0.8974 (n=342); t=60: model 0.5518 / maç önü 0.9506 / naif 0.6276 (n=90); t=75: model 0.3192 / maç önü 0.9506 / naif 0.4877 (n=90)

**Güncel sezon (gol dakikalı maçlar)**: t=0: model 1.1084 / maç önü 1.1084 (n=36); t=15: model 0.8875 / maç önü 1.0385 (n=12); t=30: model 0.7608 / maç önü 1.0385 (n=12); t=45: model 0.8932 / maç önü 1.1084 (n=36); t=60: model 0.4763 / maç önü 1.0385 (n=12); t=75: model 0.3119 / maç önü 1.0385 (n=12)

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
