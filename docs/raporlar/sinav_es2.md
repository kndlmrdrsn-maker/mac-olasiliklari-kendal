# Kronolojik sınav raporu — İspanya Segunda División

Üretim: 2026-12-09T21:05:24Z · Model: `xi=0.001,ridge=20.0,new=0,dc=0,alpha=0.25`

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
| Seçilen model | 1.0659 | 0.643 | 0.2281 | 0.4437 | 0.6955 | 0.6887 | 2.9126 | 1.1232 | 1.9607 |
| Yalnız Poisson güçleri | 1.0676 | 0.6443 | 0.2288 | 0.4459 | 0.6946 | 0.687 | 2.9116 | 1.1234 | 1.9606 |
| Elo (sıralı lojit) | 1.072 | 0.6457 | 0.2278 | 0.4481 | 0.7047 | 0.6978 | 2.9897 | — | — |
| Lig frekansı | 1.0777 | 0.6509 | 0.2311 | 0.4481 | 0.7047 | 0.6978 | 2.9897 | 1.1179 | 1.9808 |

Kalibrasyon (ECE): H 0.0194, D 0.0347, A 0.036, OU2.5 0.0645, BTTS 0.0642
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.716
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 462}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=1.3: kalibrasyon dönemi 1.0389 → 1.0357; son sınavda 1.0659 → 1.0712. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 1.0413 / maç önü 1.0413 / naif 1.0664 (n=453); t=45: model 0.8667 / maç önü 1.0413 / naif 0.8955 (n=453)
**test**: t=0: model 1.0541 / maç önü 1.0541 / naif 1.0683 (n=115); t=45: model 0.8454 / maç önü 1.0541 / naif 0.8634 (n=115)

**Güncel sezon (gol dakikalı maçlar)**: 

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
