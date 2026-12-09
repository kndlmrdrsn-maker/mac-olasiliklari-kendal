# Kronolojik sınav raporu — Belçika Pro League

Üretim: 2026-12-09T20:24:27Z · Model: `xi=0.001,ridge=8.0,new=1,dc=0,alpha=0.5`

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
| Seçilen model | 1.0373 | 0.6241 | 0.2169 | 0.4523 | 0.6943 | 0.6922 | 2.8931 | 1.057 | 1.8762 |
| Yalnız Poisson güçleri | 1.0387 | 0.6242 | 0.2174 | 0.4315 | 0.6965 | 0.6962 | 2.8933 | 1.0554 | 1.8798 |
| Elo (sıralı lojit) | 1.0486 | 0.6325 | 0.2199 | 0.4606 | 0.6998 | 0.6908 | 3.0305 | — | — |
| Lig frekansı | 1.0863 | 0.6584 | 0.2326 | 0.4108 | 0.6998 | 0.6908 | 3.0305 | 1.0633 | 1.9371 |

Kalibrasyon (ECE): H 0.074, D 0.0293, A 0.0863, OU2.5 0.0422, BTTS 0.0294
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.494
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 241}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=0.92: kalibrasyon dönemi 1.0159 → 1.0154; son sınavda 1.0373 → 1.0359. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 1.016 / maç önü 1.016 / naif 1.0772 (n=313); t=45: model 0.7852 / maç önü 1.016 / naif 0.8304 (n=313)
**test**: t=0: model 1.0138 / maç önü 1.0138 / naif 1.0784 (n=121); t=45: model 0.7914 / maç önü 1.0138 / naif 0.8734 (n=121)

**Güncel sezon (gol dakikalı maçlar)**: 

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
