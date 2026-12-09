# Kronolojik sınav raporu — Fransa Ligue 2

Üretim: 2026-12-09T21:08:02Z · Model: `xi=0.001,ridge=20.0,new=0,dc=0,alpha=0.5`

Değerler log loss (düşük = iyi). Her tahmin yalnızca tahmin anından önceki verilerle yapılmıştır (haftalık yeniden eğitim).

## Dönem: calib (2024-07-01 → 2025-07-01), n=306

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 1.0372 | 0.6232 | 0.2203 | 0.5131 | 0.6968 | 0.6927 | 2.8902 | 1.0651 | 1.9242 |
| Yalnız Poisson güçleri | 1.0435 | 0.6277 | 0.222 | 0.5131 | 0.7021 | 0.6924 | 2.8968 | 1.0702 | 1.9317 |
| Elo (sıralı lojit) | 1.0362 | 0.6222 | 0.2198 | 0.5 | 0.6939 | 0.6924 | 2.9774 | — | — |
| Lig frekansı | 1.0561 | 0.6372 | 0.2276 | 0.4869 | 0.6939 | 0.6924 | 2.9774 | 1.0784 | 1.948 |

Kalibrasyon (ECE): H 0.0658, D 0.0456, A 0.0264, OU2.5 0.0429, BTTS 0.0163
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.0
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 306}

## Dönem: test (2025-07-01 → bugün), n=305

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 1.0873 | 0.659 | 0.223 | 0.3803 | 0.6875 | 0.692 | 2.917 | 1.0878 | 2.0032 |
| Yalnız Poisson güçleri | 1.089 | 0.6599 | 0.2235 | 0.3836 | 0.6849 | 0.6924 | 2.9199 | 1.0865 | 2.0037 |
| Elo (sıralı lojit) | 1.083 | 0.6562 | 0.2219 | 0.4197 | 0.6919 | 0.6946 | 2.9986 | — | — |
| Lig frekansı | 1.1028 | 0.6698 | 0.2282 | 0.377 | 0.6919 | 0.6946 | 2.9986 | 1.0825 | 2.0095 |

Kalibrasyon (ECE): H 0.057, D 0.0335, A 0.0248, OU2.5 0.0149, BTTS 0.0259
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.62
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 305}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=1.5: kalibrasyon dönemi 1.0372 → 1.0298; son sınavda 1.0873 → 1.1028. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 1.0379 / maç önü 1.0379 / naif 1.0561 (n=306); t=45: model 0.8331 / maç önü 1.0379 / naif 0.8698 (n=306)
**test**: t=0: model 1.0873 / maç önü 1.0873 / naif 1.0854 (n=107); t=45: model 0.8758 / maç önü 1.0873 / naif 0.927 (n=107)

**Güncel sezon (gol dakikalı maçlar)**: 

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
