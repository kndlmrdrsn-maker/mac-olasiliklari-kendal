# Kronolojik sınav raporu — İsviçre Super League

Üretim: 2026-12-14T06:39:57Z · Model: `xi=0.001,ridge=20.0,new=1,dc=0,alpha=0.5`

Değerler log loss (düşük = iyi). Her tahmin yalnızca tahmin anından önceki verilerle yapılmıştır (haftalık yeniden eğitim).

## Dönem: calib (2024-07-01 → 2025-07-01), n=228

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 1.0447 | 0.628 | 0.2156 | 0.4518 | 0.6938 | 0.679 | 3.0349 | 1.0866 | 1.9403 |
| Yalnız Poisson güçleri | 1.0478 | 0.6302 | 0.2168 | 0.4561 | 0.7009 | 0.6838 | 3.049 | 1.0923 | 1.9475 |
| Elo (sıralı lojit) | 1.0465 | 0.6297 | 0.2165 | 0.5 | 0.6876 | 0.6703 | 3.2456 | — | — |
| Lig frekansı | 1.0558 | 0.6362 | 0.2198 | 0.4781 | 0.6876 | 0.6703 | 3.2456 | 1.0916 | 1.9578 |

Kalibrasyon (ECE): H 0.0452, D 0.0254, A 0.0635, OU2.5 0.0288, BTTS 0.0478
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.0
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 228}

## Dönem: test (2025-07-01 → bugün), n=78

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 1.0701 | 0.6461 | 0.2313 | 0.4359 | 0.6139 | 0.6322 | 3.4311 | 1.072 | 2.1203 |
| Yalnız Poisson güçleri | 1.0695 | 0.6454 | 0.2314 | 0.4359 | 0.6002 | 0.6272 | 3.4078 | 1.078 | 2.1109 |
| Elo (sıralı lojit) | 1.0667 | 0.6434 | 0.2295 | 0.4744 | 0.6515 | 0.637 | 3.6063 | — | — |
| Lig frekansı | 1.1101 | 0.676 | 0.2458 | 0.3846 | 0.6515 | 0.637 | 3.6063 | 1.0918 | 2.1944 |

Kalibrasyon (ECE): H 0.0859, D 0.0267, A 0.0761, OU2.5 0.1297, BTTS 0.0822
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.308
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 78}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=0.96: kalibrasyon dönemi 1.0447 → 1.0447; son sınavda 1.0701 → 1.0687. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 1.046 / maç önü 1.046 / naif 1.0558 (n=228); t=45: model 0.8197 / maç önü 1.046 / naif 0.864 (n=228)
**test**: t=0: model 1.0457 / maç önü 1.0457 / naif 1.1006 (n=53); t=15: model 1.0478 / maç önü 1.0457 / naif 1.1707 (n=53); t=30: model 1.005 / maç önü 1.0457 / naif 1.0504 (n=53); t=45: model 0.9921 / maç önü 1.0457 / naif 1.0985 (n=53); t=60: model 0.9227 / maç önü 1.0457 / naif 1.0226 (n=53); t=75: model 0.761 / maç önü 1.0457 / naif 0.7872 (n=53)

**Güncel sezon (gol dakikalı maçlar)**: t=0: model 1.0457 / maç önü 1.0457 (n=53); t=15: model 1.0478 / maç önü 1.0457 (n=53); t=30: model 1.005 / maç önü 1.0457 (n=53); t=45: model 0.9921 / maç önü 1.0457 (n=53); t=60: model 0.9227 / maç önü 1.0457 (n=53); t=75: model 0.761 / maç önü 1.0457 (n=53)

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
