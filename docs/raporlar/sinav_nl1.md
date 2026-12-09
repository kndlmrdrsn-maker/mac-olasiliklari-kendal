# Kronolojik sınav raporu — Hollanda Eredivisie

Üretim: 2026-12-09T20:22:50Z · Model: `xi=0.003,ridge=2.0,new=0,dc=1,alpha=0.5`

Değerler log loss (düşük = iyi). Her tahmin yalnızca tahmin anından önceki verilerle yapılmıştır (haftalık yeniden eğitim).

## Dönem: calib (2024-07-01 → 2025-07-01), n=306

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 0.9729 | 0.5806 | 0.1965 | 0.5327 | 0.6822 | 0.6899 | 3.0057 | 1.0263 | 1.8522 |
| Yalnız Poisson güçleri | 0.9776 | 0.584 | 0.1985 | 0.5294 | 0.6859 | 0.6949 | 3.0136 | 1.0335 | 1.8592 |
| Elo (sıralı lojit) | 0.9748 | 0.5809 | 0.196 | 0.5294 | 0.6961 | 0.6872 | 3.2202 | — | — |
| Lig frekansı | 1.0668 | 0.6446 | 0.2281 | 0.4542 | 0.6961 | 0.6872 | 3.2202 | 1.0819 | 1.953 |

Kalibrasyon (ECE): H 0.0473, D 0.0296, A 0.0506, OU2.5 0.0377, BTTS 0.0248
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.0
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 306}

## Dönem: test (2025-07-01 → bugün), n=440

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 1.0006 | 0.5964 | 0.2012 | 0.5114 | 0.6445 | 0.6513 | 3.1099 | 1.0423 | 1.8418 |
| Yalnız Poisson güçleri | 1.0007 | 0.5962 | 0.2009 | 0.5068 | 0.6466 | 0.6507 | 3.1177 | 1.0406 | 1.8381 |
| Elo (sıralı lojit) | 1.0002 | 0.5968 | 0.2023 | 0.5023 | 0.6556 | 0.6646 | 3.2894 | — | — |
| Lig frekansı | 1.0842 | 0.6571 | 0.2314 | 0.4114 | 0.6556 | 0.6646 | 3.2894 | 1.0905 | 1.9416 |

Kalibrasyon (ECE): H 0.0604, D 0.0407, A 0.031, OU2.5 0.0554, BTTS 0.0572
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.164
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 440}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=0.88: kalibrasyon dönemi 0.9729 → 0.9706; son sınavda 1.0006 → 0.9996. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 0.9728 / maç önü 0.9728 / naif 1.0668 (n=306); t=45: model 0.7998 / maç önü 0.9728 / naif 0.871 (n=306)
**test**: t=0: model 0.9888 / maç önü 0.9888 / naif 1.0816 (n=368); t=45: model 0.7847 / maç önü 0.9888 / naif 0.8512 (n=368)

**Güncel sezon (gol dakikalı maçlar)**: t=0: model 1.0086 / maç önü 1.0086 (n=63); t=45: model 0.7486 / maç önü 1.0086 (n=63)

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
