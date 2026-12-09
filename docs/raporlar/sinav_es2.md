# Kronolojik sınav raporu — İspanya Segunda División

Üretim: 2026-12-09T20:21:14Z · Model: `xi=0.001,ridge=20.0,new=0,dc=0,alpha=0.25`

Değerler log loss (düşük = iyi). Her tahmin yalnızca tahmin anından önceki verilerle yapılmıştır (haftalık yeniden eğitim).

## Dönem: calib (2024-07-01 → 2025-07-01), n=462

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 1.0389 | 0.6251 | 0.2115 | 0.4784 | 0.7034 | 0.6987 | 2.823 | 1.0409 | 1.9213 |
| Yalnız Poisson güçleri | 1.0424 | 0.6276 | 0.2126 | 0.4697 | 0.7051 | 0.6989 | 2.8285 | 1.0415 | 1.9239 |
| Elo (sıralı lojit) | 1.0322 | 0.6203 | 0.2094 | 0.4805 | 0.7238 | 0.7087 | 2.9216 | — | — |
| Lig frekansı | 1.0655 | 0.6431 | 0.2198 | 0.4632 | 0.7238 | 0.7087 | 2.9216 | 1.0528 | 1.9482 |

Kalibrasyon (ECE): H 0.0311, D 0.0064, A 0.0469, OU2.5 0.0802, BTTS 0.0663
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.019
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 462}

## Dönem: test (2025-07-01 → bugün), n=462

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 1.0566 | 0.6367 | 0.2247 | 0.4589 | 0.6936 | 0.6889 | 2.8967 | 1.0813 | 1.9336 |
| Yalnız Poisson güçleri | 1.0596 | 0.6388 | 0.2258 | 0.4545 | 0.6932 | 0.6872 | 2.8981 | 1.0819 | 1.9347 |
| Elo (sıralı lojit) | 1.0563 | 0.6354 | 0.2229 | 0.4697 | 0.7047 | 0.6978 | 2.9897 | — | — |
| Lig frekansı | 1.0777 | 0.6509 | 0.2311 | 0.4481 | 0.7047 | 0.6978 | 2.9897 | 1.078 | 1.9439 |

Kalibrasyon (ECE): H 0.0339, D 0.0283, A 0.0367, OU2.5 0.0674, BTTS 0.0675
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.716
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 462}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=1.3: kalibrasyon dönemi 1.0389 → 1.0357; son sınavda 1.0566 → 1.0597. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 1.0413 / maç önü 1.0413 / naif 1.0664 (n=453); t=45: model 0.8667 / maç önü 1.0413 / naif 0.8955 (n=453)
**test**: t=0: model 1.0815 / maç önü 1.0815 / naif 1.0886 (n=131); t=45: model 0.859 / maç önü 1.0815 / naif 0.8664 (n=131)

**Güncel sezon (gol dakikalı maçlar)**: 

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
