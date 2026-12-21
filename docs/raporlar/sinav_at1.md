# Kronolojik sınav raporu — Avusturya Bundesliga

Üretim: 2026-12-21T05:38:53Z · Model: `xi=0.002,ridge=2.0,new=1,dc=1,alpha=0.5`

Değerler log loss (düşük = iyi). Her tahmin yalnızca tahmin anından önceki verilerle yapılmıştır (haftalık yeniden eğitim).

## Dönem: calib (2024-07-01 → 2025-07-01), n=194

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 1.0156 | 0.6097 | 0.208 | 0.5258 | 0.699 | 0.687 | 2.9179 | 1.0288 | 1.9151 |
| Yalnız Poisson güçleri | 1.0218 | 0.6143 | 0.2092 | 0.5155 | 0.7137 | 0.6942 | 2.9356 | 1.0279 | 1.9198 |
| Elo (sıralı lojit) | 1.0159 | 0.609 | 0.2086 | 0.5052 | 0.6902 | 0.6868 | 3.1238 | — | — |
| Lig frekansı | 1.0825 | 0.656 | 0.2321 | 0.4278 | 0.6902 | 0.6868 | 3.1238 | 1.0643 | 1.9864 |

Kalibrasyon (ECE): H 0.052, D 0.0345, A 0.0332, OU2.5 0.046, BTTS 0.0378
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.0
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 194}

## Dönem: test (2025-07-01 → bugün), n=291

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 1.0497 | 0.6317 | 0.2248 | 0.4845 | 0.69 | 0.6886 | 3.0472 | 1.0858 | 1.913 |
| Yalnız Poisson güçleri | 1.0513 | 0.6329 | 0.225 | 0.4811 | 0.6966 | 0.6888 | 3.0526 | 1.0875 | 1.914 |
| Elo (sıralı lojit) | 1.0542 | 0.6353 | 0.2267 | 0.4777 | 0.6922 | 0.6908 | 3.2127 | — | — |
| Lig frekansı | 1.0722 | 0.649 | 0.2339 | 0.4433 | 0.6922 | 0.6908 | 3.2127 | 1.1 | 1.9157 |

Kalibrasyon (ECE): H 0.0627, D 0.045, A 0.0335, OU2.5 0.0538, BTTS 0.0173
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.186
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 291}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=1.06: kalibrasyon dönemi 1.0156 → 1.0154; son sınavda 1.0497 → 1.0503. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 1.0159 / maç önü 1.0159 / naif 1.0825 (n=194); t=45: model 0.8911 / maç önü 1.0159 / naif 0.9217 (n=194)
**test**: t=0: model 1.0656 / maç önü 1.0656 / naif 1.0728 (n=236); t=15: model 1.0091 / maç önü 1.0656 / naif 1.016 (n=236); t=30: model 0.9334 / maç önü 1.0656 / naif 0.9394 (n=236); t=45: model 0.8172 / maç önü 1.0656 / naif 0.8166 (n=236); t=60: model 0.7771 / maç önü 1.0656 / naif 0.798 (n=236); t=75: model 0.5897 / maç önü 1.0656 / naif 0.6562 (n=236)

**Güncel sezon (gol dakikalı maçlar)**: t=0: model 0.9655 / maç önü 0.9655 (n=41); t=15: model 0.8791 / maç önü 0.9655 (n=41); t=30: model 0.8208 / maç önü 0.9655 (n=41); t=45: model 0.6971 / maç önü 0.9655 (n=41); t=60: model 0.689 / maç önü 0.9655 (n=41); t=75: model 0.5323 / maç önü 0.9655 (n=41)

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
