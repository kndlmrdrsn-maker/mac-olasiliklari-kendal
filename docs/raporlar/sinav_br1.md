# Kronolojik sınav raporu — Brezilya Série A

Üretim: 2026-12-09T23:44:22Z · Model: `xi=0.001,ridge=20.0,new=0,dc=0,alpha=0.25`

Değerler log loss (düşük = iyi). Her tahmin yalnızca tahmin anından önceki verilerle yapılmıştır (haftalık yeniden eğitim).

## Dönem: calib (2024-07-01 → 2025-07-01), n=372

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 1.0216 | 0.6116 | 0.2088 | 0.5 | 0.6924 | 0.6931 | 2.7027 | 1.0485 | 1.9008 |
| Yalnız Poisson güçleri | 1.0229 | 0.6126 | 0.2092 | 0.5 | 0.6941 | 0.6939 | 2.7056 | 1.049 | 1.9021 |
| Elo (sıralı lojit) | 1.0188 | 0.6091 | 0.2079 | 0.4919 | 0.6895 | 0.693 | 2.8113 | — | — |
| Lig frekansı | 1.0517 | 0.6335 | 0.2191 | 0.4839 | 0.6895 | 0.693 | 2.8113 | 1.0609 | 1.9386 |

Kalibrasyon (ECE): H 0.054, D 0.0053, A 0.0342, OU2.5 0.0254, BTTS 0.0108
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.0
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 372}

## Dönem: test (2025-07-01 → bugün), n=644

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 1.0066 | 0.6032 | 0.2057 | 0.5047 | 0.6952 | 0.6946 | 2.8348 | 1.049 | 1.899 |
| Yalnız Poisson güçleri | 1.0094 | 0.605 | 0.2066 | 0.514 | 0.6968 | 0.6951 | 2.8407 | 1.049 | 1.9008 |
| Elo (sıralı lojit) | 1.0042 | 0.6021 | 0.2048 | 0.5093 | 0.6978 | 0.6938 | 2.9713 | — | — |
| Lig frekansı | 1.0451 | 0.6289 | 0.2187 | 0.4938 | 0.6978 | 0.6938 | 2.9713 | 1.0728 | 1.9429 |

Kalibrasyon (ECE): H 0.0344, D 0.0106, A 0.0421, OU2.5 0.0409, BTTS 0.0469
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.16
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 644}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=1.3: kalibrasyon dönemi 1.0216 → 1.0172; son sınavda 1.0066 → 1.0041. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 1.0216 / maç önü 1.0216 / naif 1.0517 (n=372); t=45: model 0.84 / maç önü 1.0216 / naif 0.8776 (n=372)
**test**: t=0: model 1.0005 / maç önü 1.0005 / naif 1.0414 (n=525); t=45: model 0.8301 / maç önü 1.0005 / naif 0.8698 (n=525)

**Güncel sezon (gol dakikalı maçlar)**: t=0: model 1.0018 / maç önü 1.0018 (n=91); t=45: model 0.8907 / maç önü 1.0018 (n=91)

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
