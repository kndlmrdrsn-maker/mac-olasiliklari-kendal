# Kronolojik sınav raporu — İngiltere Premier League

Üretim: 2026-12-14T06:31:09Z · Model: `xi=0.003,ridge=2.0,new=1,dc=0,alpha=0.5`

Değerler log loss (düşük = iyi). Her tahmin yalnızca tahmin anından önceki verilerle yapılmıştır (haftalık yeniden eğitim).

## Dönem: calib (2024-07-01 → 2025-07-01), n=380

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 0.9792 | 0.5847 | 0.2004 | 0.5158 | 0.6826 | 0.6855 | 2.9612 | 1.0452 | 1.9254 |
| Yalnız Poisson güçleri | 0.9719 | 0.58 | 0.1986 | 0.5184 | 0.6826 | 0.6882 | 2.9604 | 1.0408 | 1.9171 |
| Elo (sıralı lojit) | 0.9931 | 0.5939 | 0.204 | 0.5132 | 0.6854 | 0.6824 | 3.1249 | — | — |
| Lig frekansı | 1.086 | 0.6595 | 0.2371 | 0.4079 | 0.6854 | 0.6824 | 3.1249 | 1.0924 | 2.0357 |

Kalibrasyon (ECE): H 0.0556, D 0.0248, A 0.0554, OU2.5 0.0261, BTTS 0.0227
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.0
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 380}

## Dönem: test (2025-07-01 → bugün), n=529

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 1.0318 | 0.6201 | 0.2088 | 0.4707 | 0.6915 | 0.6913 | 2.9141 | 1.0417 | 1.914 |
| Yalnız Poisson güçleri | 1.0332 | 0.6205 | 0.2093 | 0.465 | 0.6972 | 0.6943 | 2.9241 | 1.044 | 1.9209 |
| Elo (sıralı lojit) | 1.0359 | 0.6234 | 0.2096 | 0.4707 | 0.7004 | 0.6929 | 3.0536 | — | — |
| Lig frekansı | 1.0889 | 0.6588 | 0.2269 | 0.4234 | 0.7004 | 0.6929 | 3.0536 | 1.0785 | 1.9791 |

Kalibrasyon (ECE): H 0.0233, D 0.0368, A 0.0307, OU2.5 0.0131, BTTS 0.0237
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.168
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 529}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=0.96: kalibrasyon dönemi 0.9792 → 0.9791; son sınavda 1.0318 → 1.0315. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 0.978 / maç önü 0.978 / naif 1.086 (n=380); t=45: model 0.8429 / maç önü 0.978 / naif 0.9427 (n=380)
**test**: t=0: model 1.0254 / maç önü 1.0254 / naif 1.0845 (n=435); t=15: model 0.9883 / maç önü 1.0266 / naif 1.045 (n=380); t=30: model 0.9528 / maç önü 1.0266 / naif 1.0128 (n=380); t=45: model 0.8403 / maç önü 1.0254 / naif 0.9006 (n=435); t=60: model 0.7452 / maç önü 1.0266 / naif 0.826 (n=380); t=75: model 0.5961 / maç önü 1.0266 / naif 0.7494 (n=380)

**Güncel sezon (gol dakikalı maçlar)**: t=0: model 1.0169 / maç önü 1.0169 (n=55); t=45: model 0.8291 / maç önü 1.0169 (n=55)

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
