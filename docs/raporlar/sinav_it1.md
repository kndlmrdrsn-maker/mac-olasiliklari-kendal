# Kronolojik sınav raporu — İtalya Serie A

Üretim: 2026-12-09T20:21:34Z · Model: `xi=0.003,ridge=2.0,new=0,dc=0,alpha=0.25`

Değerler log loss (düşük = iyi). Her tahmin yalnızca tahmin anından önceki verilerle yapılmıştır (haftalık yeniden eğitim).

## Dönem: calib (2024-07-01 → 2025-07-01), n=380

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 0.9753 | 0.5831 | 0.1912 | 0.5263 | 0.6932 | 0.6974 | 2.7746 | 1.0397 | 1.9087 |
| Yalnız Poisson güçleri | 0.9752 | 0.583 | 0.1914 | 0.5368 | 0.6968 | 0.7016 | 2.7811 | 1.0394 | 1.9088 |
| Elo (sıralı lojit) | 0.9788 | 0.5855 | 0.1913 | 0.5263 | 0.6926 | 0.6927 | 2.9404 | — | — |
| Lig frekansı | 1.09 | 0.6609 | 0.2287 | 0.3974 | 0.6926 | 0.6927 | 2.9404 | 1.0846 | 2.0229 |

Kalibrasyon (ECE): H 0.0279, D 0.0191, A 0.0441, OU2.5 0.0803, BTTS 0.0295
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.0
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 380}

## Dönem: test (2025-07-01 → bugün), n=520

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 0.9768 | 0.5797 | 0.1995 | 0.5327 | 0.699 | 0.6894 | 2.8323 | 1.0347 | 1.8437 |
| Yalnız Poisson güçleri | 0.9771 | 0.5799 | 0.1995 | 0.5423 | 0.7031 | 0.6907 | 2.835 | 1.0341 | 1.8441 |
| Elo (sıralı lojit) | 0.9764 | 0.5786 | 0.1994 | 0.5212 | 0.6933 | 0.6959 | 3.0334 | — | — |
| Lig frekansı | 1.0819 | 0.6554 | 0.2352 | 0.4154 | 0.6933 | 0.6959 | 3.0334 | 1.0749 | 1.9524 |

Kalibrasyon (ECE): H 0.029, D 0.0287, A 0.0285, OU2.5 0.0436, BTTS 0.0198
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.173
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 520}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=1.18: kalibrasyon dönemi 0.9753 → 0.9728; son sınavda 0.9768 → 0.9736. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 0.975 / maç önü 0.975 / naif 1.09 (n=380); t=45: model 0.8494 / maç önü 0.975 / naif 0.9381 (n=380)
**test**: t=0: model 0.988 / maç önü 0.988 / naif 1.0884 (n=430); t=15: model 0.9253 / maç önü 0.9713 / naif 1.0063 (n=344); t=30: model 0.8764 / maç önü 0.9713 / naif 0.9243 (n=344); t=45: model 0.7949 / maç önü 0.988 / naif 0.8781 (n=430); t=60: model 0.6921 / maç önü 0.9713 / naif 0.7647 (n=344); t=75: model 0.5477 / maç önü 0.9713 / naif 0.6595 (n=344)

**Güncel sezon (gol dakikalı maçlar)**: t=0: model 0.9164 / maç önü 0.9164 (n=50); t=45: model 0.8185 / maç önü 0.9164 (n=50)

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
