# Kronolojik sınav raporu — Hollanda Eredivisie

Üretim: 2026-12-21T05:35:50Z · Model: `xi=0.003,ridge=2.0,new=0,dc=1,alpha=0.5`

Değerler log loss (düşük = iyi). Her tahmin yalnızca tahmin anından önceki verilerle yapılmıştır (haftalık yeniden eğitim).

## Dönem: calib (2024-07-01 → 2025-07-01), n=306

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 0.9728 | 0.5805 | 0.1965 | 0.5327 | 0.6823 | 0.69 | 3.0058 | 1.0262 | 1.8521 |
| Yalnız Poisson güçleri | 0.9774 | 0.5839 | 0.1985 | 0.5294 | 0.686 | 0.6949 | 3.0136 | 1.0335 | 1.8591 |
| Elo (sıralı lojit) | 0.9747 | 0.5808 | 0.196 | 0.5294 | 0.6961 | 0.6872 | 3.221 | — | — |
| Lig frekansı | 1.0668 | 0.6446 | 0.2281 | 0.4542 | 0.6961 | 0.6872 | 3.221 | 1.0819 | 1.953 |

Kalibrasyon (ECE): H 0.0472, D 0.0276, A 0.052, OU2.5 0.0379, BTTS 0.025
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.0
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 306}

## Dönem: test (2025-07-01 → bugün), n=457

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 0.9987 | 0.5955 | 0.2017 | 0.4989 | 0.6468 | 0.6554 | 3.1209 | 1.0424 | 1.8419 |
| Yalnız Poisson güçleri | 0.9982 | 0.5949 | 0.2012 | 0.4967 | 0.6486 | 0.6546 | 3.129 | 1.0408 | 1.838 |
| Elo (sıralı lojit) | 0.9997 | 0.5969 | 0.2031 | 0.4923 | 0.6573 | 0.6667 | 3.2921 | — | — |
| Lig frekansı | 1.0827 | 0.6562 | 0.2317 | 0.4136 | 0.6573 | 0.6667 | 3.2921 | 1.0909 | 1.9416 |

Kalibrasyon (ECE): H 0.062, D 0.0425, A 0.0296, OU2.5 0.05, BTTS 0.0446
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.195
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 457}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=0.88: kalibrasyon dönemi 0.9728 → 0.9706; son sınavda 0.9987 → 0.9979. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 0.9729 / maç önü 0.9729 / naif 1.0668 (n=306); t=45: model 0.8017 / maç önü 0.9729 / naif 0.871 (n=306)
**test**: t=0: model 0.988 / maç önü 0.988 / naif 1.0807 (n=367); t=45: model 0.785 / maç önü 0.988 / naif 0.8509 (n=367)

**Güncel sezon (gol dakikalı maçlar)**: t=0: model 1.0026 / maç önü 1.0026 (n=62); t=45: model 0.746 / maç önü 1.0026 (n=62)

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
