# Kronolojik sınav raporu — İngiltere Premier League

Üretim: 2026-12-09T20:19:22Z · Model: `xi=0.003,ridge=2.0,new=1,dc=0,alpha=0.5`

Değerler log loss (düşük = iyi). Her tahmin yalnızca tahmin anından önceki verilerle yapılmıştır (haftalık yeniden eğitim).

## Dönem: calib (2024-07-01 → 2025-07-01), n=380

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 0.9792 | 0.5847 | 0.2004 | 0.5158 | 0.6826 | 0.6855 | 2.9612 | 1.0452 | 1.9254 |
| Yalnız Poisson güçleri | 0.9719 | 0.58 | 0.1986 | 0.5184 | 0.6826 | 0.6882 | 2.9604 | 1.0408 | 1.9171 |
| Elo (sıralı lojit) | 0.9931 | 0.5939 | 0.204 | 0.5132 | 0.6854 | 0.6824 | 3.1249 | — | — |
| Lig frekansı | 1.086 | 0.6595 | 0.2371 | 0.4079 | 0.6854 | 0.6824 | 3.1249 | 1.0924 | 2.0357 |

Kalibrasyon (ECE): H 0.0556, D 0.0248, A 0.0554, OU2.5 0.0261, BTTS 0.0227
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.0
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 380}

## Dönem: test (2025-07-01 → bugün), n=520

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 1.0304 | 0.6191 | 0.2086 | 0.4712 | 0.6908 | 0.6901 | 2.9015 | 1.04 | 1.9144 |
| Yalnız Poisson güçleri | 1.0324 | 0.6198 | 0.2093 | 0.4712 | 0.6959 | 0.6928 | 2.9122 | 1.0423 | 1.9212 |
| Elo (sıralı lojit) | 1.0338 | 0.6218 | 0.2091 | 0.4769 | 0.7022 | 0.693 | 3.0451 | — | — |
| Lig frekansı | 1.0882 | 0.6583 | 0.2269 | 0.425 | 0.7022 | 0.693 | 3.0451 | 1.0773 | 1.9811 |

Kalibrasyon (ECE): H 0.0132, D 0.0352, A 0.0312, OU2.5 0.0218, BTTS 0.0217
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.154
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 520}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=0.96: kalibrasyon dönemi 0.9792 → 0.9791; son sınavda 1.0304 → 1.0302. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 0.978 / maç önü 0.978 / naif 1.086 (n=380); t=45: model 0.8429 / maç önü 0.978 / naif 0.9427 (n=380)
**test**: t=0: model 1.0292 / maç önü 1.0292 / naif 1.0889 (n=440); t=15: model 0.9634 / maç önü 0.9982 / naif 1.0126 (n=353); t=30: model 0.9327 / maç önü 0.9982 / naif 0.978 (n=353); t=45: model 0.8425 / maç önü 1.0292 / naif 0.9039 (n=440); t=60: model 0.738 / maç önü 0.9982 / naif 0.7985 (n=353); t=75: model 0.6021 / maç önü 0.9982 / naif 0.7161 (n=353)

**Güncel sezon (gol dakikalı maçlar)**: t=0: model 1.0458 / maç önü 1.0458 (n=60); t=45: model 0.8467 / maç önü 1.0458 (n=60)

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
