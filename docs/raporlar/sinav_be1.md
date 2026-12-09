# Kronolojik sınav raporu — Belçika Pro League

Üretim: 2026-12-09T21:11:40Z · Model: `xi=0.001,ridge=8.0,new=1,dc=0,alpha=0.5`

Değerler log loss (düşük = iyi). Her tahmin yalnızca tahmin anından önceki verilerle yapılmıştır (haftalık yeniden eğitim).

## Dönem: calib (2024-07-01 → 2025-07-01), n=313

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 1.0159 | 0.6069 | 0.2015 | 0.5048 | 0.6763 | 0.6915 | 2.948 | 1.048 | 1.8553 |
| Yalnız Poisson güçleri | 1.0186 | 0.6097 | 0.2029 | 0.492 | 0.6723 | 0.6908 | 2.9467 | 1.0465 | 1.8565 |
| Elo (sıralı lojit) | 1.0138 | 0.6052 | 0.201 | 0.5048 | 0.6938 | 0.6918 | 3.2016 | — | — |
| Lig frekansı | 1.0772 | 0.6515 | 0.2229 | 0.4377 | 0.6938 | 0.6918 | 3.2016 | 1.0856 | 1.9153 |

Kalibrasyon (ECE): H 0.035, D 0.0471, A 0.0281, OU2.5 0.0469, BTTS 0.0114
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.0
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 313}

## Dönem: test (2025-07-01 → bugün), n=241

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 1.0343 | 0.6226 | 0.2159 | 0.4398 | 0.6968 | 0.6926 | 2.8922 | 1.0703 | 1.8776 |
| Yalnız Poisson güçleri | 1.0386 | 0.6243 | 0.2173 | 0.4232 | 0.6971 | 0.6952 | 2.8927 | 1.0686 | 1.8811 |
| Elo (sıralı lojit) | 1.0444 | 0.6303 | 0.2185 | 0.4564 | 0.6998 | 0.6908 | 3.0305 | — | — |
| Lig frekansı | 1.0863 | 0.6584 | 0.2326 | 0.4108 | 0.6998 | 0.6908 | 3.0305 | 1.0732 | 1.9508 |

Kalibrasyon (ECE): H 0.0708, D 0.0288, A 0.0755, OU2.5 0.0502, BTTS 0.025
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.494
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 241}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=0.92: kalibrasyon dönemi 1.0159 → 1.0154; son sınavda 1.0343 → 1.0326. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 1.016 / maç önü 1.016 / naif 1.0772 (n=313); t=45: model 0.7852 / maç önü 1.016 / naif 0.8304 (n=313)
**test**: t=0: model 0.9864 / maç önü 0.9864 / naif 1.0609 (n=112); t=45: model 0.7772 / maç önü 0.9864 / naif 0.8771 (n=112)

**Güncel sezon (gol dakikalı maçlar)**: 

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
