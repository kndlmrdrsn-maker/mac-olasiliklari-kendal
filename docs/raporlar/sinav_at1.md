# Kronolojik sınav raporu — Avusturya Bundesliga

Üretim: 2026-12-09T20:24:10Z · Model: `xi=0.002,ridge=2.0,new=1,dc=1,alpha=0.5`

Değerler log loss (düşük = iyi). Her tahmin yalnızca tahmin anından önceki verilerle yapılmıştır (haftalık yeniden eğitim).

## Dönem: calib (2024-07-01 → 2025-07-01), n=194

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 1.0156 | 0.6097 | 0.208 | 0.5258 | 0.699 | 0.687 | 2.9175 | 1.03 | 1.9166 |
| Yalnız Poisson güçleri | 1.0218 | 0.6143 | 0.2092 | 0.5155 | 0.7137 | 0.6942 | 2.9356 | 1.0292 | 1.9213 |
| Elo (sıralı lojit) | 1.0159 | 0.609 | 0.2086 | 0.5052 | 0.6902 | 0.6868 | 3.1238 | — | — |
| Lig frekansı | 1.0825 | 0.656 | 0.2321 | 0.4278 | 0.6902 | 0.6868 | 3.1238 | 1.0643 | 1.9864 |

Kalibrasyon (ECE): H 0.0521, D 0.0314, A 0.0332, OU2.5 0.046, BTTS 0.0376
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.0
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 194}

## Dönem: test (2025-07-01 → bugün), n=282

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 1.055 | 0.6348 | 0.2257 | 0.4752 | 0.6915 | 0.6889 | 3.0234 | 1.0839 | 1.9113 |
| Yalnız Poisson güçleri | 1.0563 | 0.6362 | 0.226 | 0.4681 | 0.6986 | 0.6908 | 3.0305 | 1.0856 | 1.9125 |
| Elo (sıralı lojit) | 1.0608 | 0.6396 | 0.2283 | 0.461 | 0.6924 | 0.6906 | 3.1815 | — | — |
| Lig frekansı | 1.0728 | 0.6493 | 0.2332 | 0.4433 | 0.6924 | 0.6906 | 3.1815 | 1.0989 | 1.9148 |

Kalibrasyon (ECE): H 0.0738, D 0.0403, A 0.0415, OU2.5 0.044, BTTS 0.0209
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.16
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 282}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=1.06: kalibrasyon dönemi 1.0156 → 1.0153; son sınavda 1.055 → 1.0558. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 1.0159 / maç önü 1.0159 / naif 1.0825 (n=194); t=45: model 0.8869 / maç önü 1.0159 / naif 0.9217 (n=194)
**test**: t=0: model 1.0663 / maç önü 1.0663 / naif 1.0736 (n=237); t=15: model 0.9896 / maç önü 1.0525 / naif 1.0023 (n=224); t=30: model 0.9155 / maç önü 1.0525 / naif 0.9216 (n=224); t=45: model 0.8139 / maç önü 1.0663 / naif 0.8167 (n=237); t=60: model 0.7728 / maç önü 1.0525 / naif 0.7961 (n=224); t=75: model 0.5965 / maç önü 1.0525 / naif 0.6467 (n=224)

**Güncel sezon (gol dakikalı maçlar)**: t=0: model 0.9726 / maç önü 0.9726 (n=42); t=15: model 0.8721 / maç önü 0.9655 (n=41); t=30: model 0.8121 / maç önü 0.9655 (n=41); t=45: model 0.6939 / maç önü 0.9726 (n=42); t=60: model 0.6854 / maç önü 0.9655 (n=41); t=75: model 0.5425 / maç önü 0.9655 (n=41)

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
