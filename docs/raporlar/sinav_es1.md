# Kronolojik sınav raporu — İspanya La Liga

Üretim: 2026-12-09T21:04:49Z · Model: `xi=0.001,ridge=2.0,new=0,dc=0,alpha=0.0`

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

## Dönem: test (2025-07-01 → bugün), n=532

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 0.9692 | 0.574 | 0.1978 | 0.5263 | 0.6758 | 0.6832 | 2.8582 | 1.0212 | 1.8796 |
| Yalnız Poisson güçleri | 0.9692 | 0.574 | 0.1978 | 0.5263 | 0.6758 | 0.6832 | 2.8582 | 1.0212 | 1.8796 |
| Elo (sıralı lojit) | 0.9831 | 0.5818 | 0.2017 | 0.5188 | 0.6971 | 0.6886 | 3.0572 | — | — |
| Lig frekansı | 1.0599 | 0.6398 | 0.2273 | 0.468 | 0.6971 | 0.6886 | 3.0572 | 1.0665 | 1.9733 |

Kalibrasyon (ECE): H 0.0511, D 0.0154, A 0.0394, OU2.5 0.0479, BTTS 0.0745
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.156
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 532}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=1.14: kalibrasyon dönemi 0.9727 → 0.971; son sınavda 0.9692 → 0.9665. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 0.9726 / maç önü 0.9726 / naif 1.0709 (n=380); t=45: model 0.8702 / maç önü 0.9726 / naif 0.9597 (n=380)
**test**: t=0: model 0.9677 / maç önü 0.9677 / naif 1.0506 (n=444); t=15: model 0.9576 / maç önü 0.9751 / naif 1.0217 (n=380); t=30: model 0.9245 / maç önü 0.9751 / naif 0.9752 (n=380); t=45: model 0.834 / maç önü 0.9677 / naif 0.9067 (n=444); t=60: model 0.7542 / maç önü 0.9751 / naif 0.8135 (n=380); t=75: model 0.6084 / maç önü 0.9751 / naif 0.7028 (n=380)

**Güncel sezon (gol dakikalı maçlar)**: t=0: model 0.924 / maç önü 0.924 (n=64); t=45: model 0.7461 / maç önü 0.924 (n=64)

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
