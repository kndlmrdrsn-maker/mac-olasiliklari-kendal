# Kronolojik sınav raporu — İspanya La Liga

Üretim: 2026-12-09T20:20:59Z · Model: `xi=0.001,ridge=2.0,new=0,dc=0,alpha=0.0`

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

## Dönem: test (2025-07-01 → bugün), n=531

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 0.97 | 0.5745 | 0.198 | 0.5235 | 0.6753 | 0.6822 | 2.848 | 1.0192 | 1.8793 |
| Yalnız Poisson güçleri | 0.97 | 0.5745 | 0.198 | 0.5235 | 0.6753 | 0.6822 | 2.848 | 1.0192 | 1.8793 |
| Elo (sıralı lojit) | 0.9835 | 0.5818 | 0.2017 | 0.5235 | 0.697 | 0.6885 | 3.0511 | — | — |
| Lig frekansı | 1.0596 | 0.6395 | 0.227 | 0.4689 | 0.697 | 0.6885 | 3.0511 | 1.064 | 1.9717 |

Kalibrasyon (ECE): H 0.0472, D 0.0174, A 0.0405, OU2.5 0.0472, BTTS 0.0823
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.154
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 531}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=1.14: kalibrasyon dönemi 0.9727 → 0.971; son sınavda 0.97 → 0.9676. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 0.9726 / maç önü 0.9726 / naif 1.0709 (n=380); t=45: model 0.8702 / maç önü 0.9726 / naif 0.9597 (n=380)
**test**: t=0: model 0.9716 / maç önü 0.9716 / naif 1.0535 (n=449); t=15: model 0.9493 / maç önü 0.9635 / naif 1.0097 (n=365); t=30: model 0.9195 / maç önü 0.9635 / naif 0.9612 (n=365); t=45: model 0.836 / maç önü 0.9716 / naif 0.9077 (n=449); t=60: model 0.7586 / maç önü 0.9635 / naif 0.806 (n=365); t=75: model 0.6226 / maç önü 0.9635 / naif 0.6908 (n=365)

**Güncel sezon (gol dakikalı maçlar)**: t=0: model 0.9524 / maç önü 0.9524 (n=69); t=45: model 0.7657 / maç önü 0.9524 (n=69)

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
