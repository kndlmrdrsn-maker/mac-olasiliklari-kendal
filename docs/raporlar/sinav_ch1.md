# Kronolojik sınav raporu — İsviçre Super League

Üretim: 2026-12-09T20:24:02Z · Model: `xi=0.001,ridge=20.0,new=1,dc=0,alpha=0.25`

Değerler log loss (düşük = iyi). Her tahmin yalnızca tahmin anından önceki verilerle yapılmıştır (haftalık yeniden eğitim).

## Dönem: calib (2024-07-01 → 2025-07-01), n=228

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 1.0459 | 0.6288 | 0.2161 | 0.4605 | 0.6971 | 0.6812 | 3.0409 | 1.0892 | 1.9434 |
| Yalnız Poisson güçleri | 1.0478 | 0.6302 | 0.2168 | 0.4561 | 0.7009 | 0.6838 | 3.049 | 1.0923 | 1.9475 |
| Elo (sıralı lojit) | 1.0465 | 0.6297 | 0.2165 | 0.5 | 0.6876 | 0.6703 | 3.2456 | — | — |
| Lig frekansı | 1.0558 | 0.6362 | 0.2198 | 0.4781 | 0.6876 | 0.6703 | 3.2456 | 1.0916 | 1.9578 |

Kalibrasyon (ECE): H 0.0384, D 0.0236, A 0.0642, OU2.5 0.0406, BTTS 0.0584
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.0
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 228}

## Dönem: test (2025-07-01 → bugün), n=77

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 1.0624 | 0.64 | 0.2313 | 0.4545 | 0.6082 | 0.6305 | 3.42 | 1.0723 | 2.1133 |
| Yalnız Poisson güçleri | 1.0625 | 0.6399 | 0.2315 | 0.4416 | 0.6018 | 0.6281 | 3.4081 | 1.0758 | 2.1099 |
| Elo (sıralı lojit) | 1.061 | 0.6388 | 0.2299 | 0.4805 | 0.6523 | 0.6385 | 3.616 | — | — |
| Lig frekansı | 1.1068 | 0.6736 | 0.247 | 0.3896 | 0.6523 | 0.6385 | 3.616 | 1.0899 | 2.1913 |

Kalibrasyon (ECE): H 0.0805, D 0.0177, A 0.0955, OU2.5 0.1221, BTTS 0.0721
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.299
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 77}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=0.98: kalibrasyon dönemi 1.0459 → 1.0459; son sınavda 1.0624 → 1.0618. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 1.0469 / maç önü 1.0469 / naif 1.0558 (n=228); t=45: model 0.8197 / maç önü 1.0469 / naif 0.864 (n=228)
**test**: t=0: model 1.0466 / maç önü 1.0466 / naif 1.1056 (n=54); t=15: model 1.0415 / maç önü 1.0392 / naif 1.1707 (n=53); t=30: model 1.0014 / maç önü 1.0392 / naif 1.0504 (n=53); t=45: model 0.9888 / maç önü 1.0466 / naif 1.0975 (n=54); t=60: model 0.9205 / maç önü 1.0392 / naif 1.0226 (n=53); t=75: model 0.7576 / maç önü 1.0392 / naif 0.7872 (n=53)

**Güncel sezon (gol dakikalı maçlar)**: t=0: model 1.0466 / maç önü 1.0466 (n=54); t=15: model 1.0415 / maç önü 1.0392 (n=53); t=30: model 1.0014 / maç önü 1.0392 (n=53); t=45: model 0.9888 / maç önü 1.0466 (n=54); t=60: model 0.9205 / maç önü 1.0392 (n=53); t=75: model 0.7576 / maç önü 1.0392 (n=53)

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
