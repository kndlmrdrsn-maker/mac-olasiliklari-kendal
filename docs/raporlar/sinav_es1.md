# Kronolojik sınav raporu — İspanya La Liga

Üretim: 2026-12-21T05:33:29Z · Model: `xi=0.001,ridge=2.0,new=0,dc=0,alpha=0.0`

Değerler log loss (düşük = iyi). Her tahmin yalnızca tahmin anından önceki verilerle yapılmıştır (haftalık yeniden eğitim).

## Dönem: calib (2024-07-01 → 2025-07-01), n=380

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 0.9727 | 0.5771 | 0.1958 | 0.5395 | 0.673 | 0.6906 | 2.7588 | 1.017 | 1.9073 |
| Yalnız Poisson güçleri | 0.9727 | 0.5771 | 0.1958 | 0.5395 | 0.673 | 0.6906 | 2.7588 | 1.017 | 1.9073 |
| Elo (sıralı lojit) | 0.9753 | 0.5797 | 0.1967 | 0.5421 | 0.6935 | 0.6934 | 2.9575 | — | — |
| Lig frekansı | 1.0709 | 0.6476 | 0.2287 | 0.4447 | 0.6935 | 0.6934 | 2.9575 | 1.0541 | 2.0151 |

Kalibrasyon (ECE): H 0.0395, D 0.0153, A 0.0315, OU2.5 0.0347, BTTS 0.0579
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.0
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 380}

## Dönem: test (2025-07-01 → bugün), n=551

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 0.9653 | 0.5715 | 0.1959 | 0.5299 | 0.6732 | 0.6845 | 2.8589 | 1.0212 | 1.8796 |
| Yalnız Poisson güçleri | 0.9653 | 0.5715 | 0.1959 | 0.5299 | 0.6732 | 0.6845 | 2.8589 | 1.0212 | 1.8796 |
| Elo (sıralı lojit) | 0.9778 | 0.5784 | 0.1995 | 0.5227 | 0.6969 | 0.6891 | 3.0708 | — | — |
| Lig frekansı | 1.0608 | 0.6404 | 0.227 | 0.4664 | 0.6969 | 0.6891 | 3.0708 | 1.0665 | 1.9733 |

Kalibrasyon (ECE): H 0.0476, D 0.0179, A 0.0402, OU2.5 0.0449, BTTS 0.0684
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.185
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 551}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=1.14: kalibrasyon dönemi 0.9727 → 0.971; son sınavda 0.9653 → 0.9624. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 0.9726 / maç önü 0.9726 / naif 1.0709 (n=380); t=45: model 0.8702 / maç önü 0.9726 / naif 0.9597 (n=380)
**test**: t=0: model 0.9677 / maç önü 0.9677 / naif 1.0506 (n=444); t=15: model 0.9576 / maç önü 0.9751 / naif 1.0217 (n=380); t=30: model 0.9245 / maç önü 0.9751 / naif 0.9752 (n=380); t=45: model 0.834 / maç önü 0.9677 / naif 0.9067 (n=444); t=60: model 0.7542 / maç önü 0.9751 / naif 0.8135 (n=380); t=75: model 0.6084 / maç önü 0.9751 / naif 0.7028 (n=380)

**Güncel sezon (gol dakikalı maçlar)**: t=0: model 0.924 / maç önü 0.924 (n=64); t=45: model 0.7461 / maç önü 0.924 (n=64)

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
