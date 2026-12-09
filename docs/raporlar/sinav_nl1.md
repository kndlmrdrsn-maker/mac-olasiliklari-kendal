# Kronolojik sınav raporu — Hollanda Eredivisie

Üretim: 2026-12-09T23:41:01Z · Model: `xi=0.003,ridge=2.0,new=0,dc=1,alpha=0.5`

Değerler log loss (düşük = iyi). Her tahmin yalnızca tahmin anından önceki verilerle yapılmıştır (haftalık yeniden eğitim).

## Dönem: calib (2024-07-01 → 2025-07-01), n=306

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 0.9729 | 0.5806 | 0.1965 | 0.5327 | 0.6822 | 0.6899 | 3.0058 | 1.0262 | 1.8521 |
| Yalnız Poisson güçleri | 0.9776 | 0.584 | 0.1985 | 0.5294 | 0.6859 | 0.6949 | 3.0136 | 1.0336 | 1.8592 |
| Elo (sıralı lojit) | 0.9748 | 0.5809 | 0.196 | 0.5294 | 0.6961 | 0.6872 | 3.2202 | — | — |
| Lig frekansı | 1.0668 | 0.6446 | 0.2281 | 0.4542 | 0.6961 | 0.6872 | 3.2202 | 1.0819 | 1.953 |

Kalibrasyon (ECE): H 0.0472, D 0.0275, A 0.0518, OU2.5 0.0377, BTTS 0.0248
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.0
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 306}

## Dönem: test (2025-07-01 → bugün), n=440

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 1.0021 | 0.5977 | 0.2019 | 0.5 | 0.6446 | 0.652 | 3.1147 | 1.0424 | 1.8418 |
| Yalnız Poisson güçleri | 1.002 | 0.5973 | 0.2015 | 0.4977 | 0.6468 | 0.6518 | 3.1232 | 1.0408 | 1.838 |
| Elo (sıralı lojit) | 1.0024 | 0.5987 | 0.2031 | 0.4932 | 0.6556 | 0.6646 | 3.2894 | — | — |
| Lig frekansı | 1.0842 | 0.6571 | 0.2314 | 0.4114 | 0.6556 | 0.6646 | 3.2894 | 1.0909 | 1.9416 |

Kalibrasyon (ECE): H 0.064, D 0.0437, A 0.0271, OU2.5 0.0461, BTTS 0.0541
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.164
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 440}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=0.88: kalibrasyon dönemi 0.9729 → 0.9706; son sınavda 1.0021 → 1.0009. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 0.973 / maç önü 0.973 / naif 1.0668 (n=306); t=45: model 0.8017 / maç önü 0.973 / naif 0.871 (n=306)
**test**: t=0: model 0.988 / maç önü 0.988 / naif 1.0807 (n=367); t=45: model 0.785 / maç önü 0.988 / naif 0.8509 (n=367)

**Güncel sezon (gol dakikalı maçlar)**: t=0: model 1.0027 / maç önü 1.0027 (n=62); t=45: model 0.746 / maç önü 1.0027 (n=62)

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
