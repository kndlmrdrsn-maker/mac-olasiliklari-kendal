# Kronolojik sınav raporu — Fransa Ligue 1

Üretim: 2026-12-09T21:07:23Z · Model: `xi=0.001,ridge=8.0,new=0,dc=0,alpha=0.25`

Değerler log loss (düşük = iyi). Her tahmin yalnızca tahmin anından önceki verilerle yapılmıştır (haftalık yeniden eğitim).

## Dönem: calib (2024-07-01 → 2025-07-01), n=305

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 0.9699 | 0.5754 | 0.2065 | 0.5639 | 0.6775 | 0.6839 | 3.0023 | 1.0601 | 1.8511 |
| Yalnız Poisson güçleri | 0.9718 | 0.5766 | 0.2072 | 0.5672 | 0.6758 | 0.6825 | 3.0036 | 1.0619 | 1.8537 |
| Elo (sıralı lojit) | 0.9743 | 0.5775 | 0.2068 | 0.5443 | 0.6867 | 0.6833 | 3.2097 | — | — |
| Lig frekansı | 1.0535 | 0.637 | 0.2363 | 0.4689 | 0.6867 | 0.6833 | 3.2097 | 1.1004 | 1.9426 |

Kalibrasyon (ECE): H 0.0646, D 0.0482, A 0.0241, OU2.5 0.0287, BTTS 0.0303
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.0
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 305}

## Dönem: test (2025-07-01 → bugün), n=423

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 0.9939 | 0.5934 | 0.2072 | 0.5272 | 0.688 | 0.6909 | 3.0308 | 1.0589 | 1.8639 |
| Yalnız Poisson güçleri | 0.9927 | 0.5925 | 0.2068 | 0.5225 | 0.6895 | 0.6925 | 3.0334 | 1.0594 | 1.8646 |
| Elo (sıralı lojit) | 1.0031 | 0.5999 | 0.2099 | 0.5177 | 0.6914 | 0.6927 | 3.179 | — | — |
| Lig frekansı | 1.0636 | 0.643 | 0.2312 | 0.4563 | 0.6914 | 0.6927 | 3.179 | 1.0888 | 1.929 |

Kalibrasyon (ECE): H 0.0446, D 0.0028, A 0.0401, OU2.5 0.0123, BTTS 0.0261
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.17
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 423}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=1.3: kalibrasyon dönemi 0.9699 → 0.9637; son sınavda 0.9939 → 0.9929. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 0.9699 / maç önü 0.9699 / naif 1.0535 (n=305); t=45: model 0.7536 / maç önü 0.9699 / naif 0.8426 (n=305)
**test**: t=0: model 1.0013 / maç önü 1.0013 / naif 1.0651 (n=347); t=15: model 0.9683 / maç önü 0.9975 / naif 1.0465 (n=306); t=30: model 0.8955 / maç önü 0.9975 / naif 0.9552 (n=306); t=45: model 0.8086 / maç önü 1.0013 / naif 0.8404 (n=347); t=60: model 0.7574 / maç önü 0.9975 / naif 0.7777 (n=306); t=75: model 0.6338 / maç önü 0.9975 / naif 0.7074 (n=306)

**Güncel sezon (gol dakikalı maçlar)**: t=0: model 1.0299 / maç önü 1.0299 (n=41); t=45: model 0.8955 / maç önü 1.0299 (n=41)

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
