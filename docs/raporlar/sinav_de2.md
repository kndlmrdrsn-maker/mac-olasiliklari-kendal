# Kronolojik sınav raporu — Almanya 2. Bundesliga

Üretim: 2026-12-09T21:04:12Z · Model: `xi=0.001,ridge=8.0,new=0,dc=0,alpha=0.5`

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
| Seçilen model | 1.0465 | 0.6298 | 0.2222 | 0.456 | 0.6822 | 0.6886 | 3.0398 | 1.0625 | 1.947 |
| Yalnız Poisson güçleri | 1.0473 | 0.6305 | 0.2226 | 0.4606 | 0.6874 | 0.6977 | 3.0539 | 1.0662 | 1.9491 |
| Elo (sıralı lojit) | 1.0491 | 0.6317 | 0.2228 | 0.4653 | 0.6799 | 0.6794 | 3.1243 | — | — |
| Lig frekansı | 1.0617 | 0.6411 | 0.2273 | 0.4676 | 0.6799 | 0.6794 | 3.1243 | 1.0678 | 1.9635 |

Kalibrasyon (ECE): H 0.0402, D 0.0049, A 0.0296, OU2.5 0.0206, BTTS 0.1025
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.208
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 432}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=0.68: kalibrasyon dönemi 1.0771 → 1.0716; son sınavda 1.0465 → 1.0537. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 1.077 / maç önü 1.077 / naif 1.0943 (n=306); t=15: model 0.743 / maç önü 0.8908 / naif 0.7034 (n=45); t=30: model 0.6806 / maç önü 0.8908 / naif 0.6466 (n=45); t=45: model 0.9519 / maç önü 1.077 / naif 0.9955 (n=306); t=60: model 0.4309 / maç önü 0.8908 / naif 0.46 (n=45); t=75: model 0.3299 / maç önü 0.8908 / naif 0.4272 (n=45)
**test**: t=0: model 1.0522 / maç önü 1.0522 / naif 1.0646 (n=340); t=15: model 0.8454 / maç önü 0.9505 / naif 0.8457 (n=90); t=30: model 0.7739 / maç önü 0.9505 / naif 0.7546 (n=90); t=45: model 0.8648 / maç önü 1.0522 / naif 0.8962 (n=340); t=60: model 0.5512 / maç önü 0.9505 / naif 0.6276 (n=90); t=75: model 0.3196 / maç önü 0.9505 / naif 0.4877 (n=90)

**Güncel sezon (gol dakikalı maçlar)**: t=0: model 1.0904 / maç önü 1.0904 (n=34); t=15: model 0.8868 / maç önü 1.0379 (n=12); t=30: model 0.7602 / maç önü 1.0379 (n=12); t=45: model 0.8796 / maç önü 1.0904 (n=34); t=60: model 0.4772 / maç önü 1.0379 (n=12); t=75: model 0.3153 / maç önü 1.0379 (n=12)

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
