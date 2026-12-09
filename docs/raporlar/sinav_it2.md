# Kronolojik sınav raporu — İtalya Serie B

Üretim: 2026-12-09T21:06:47Z · Model: `xi=0.002,ridge=8.0,new=0,dc=1,alpha=0.5`

Değerler log loss (düşük = iyi). Her tahmin yalnızca tahmin anından önceki verilerle yapılmıştır (haftalık yeniden eğitim).

## Dönem: calib (2024-07-01 → 2025-07-01), n=386

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 1.0719 | 0.6483 | 0.213 | 0.399 | 0.6974 | 0.6948 | 2.7726 | 1.0695 | 1.957 |
| Yalnız Poisson güçleri | 1.0706 | 0.6474 | 0.2123 | 0.3938 | 0.7068 | 0.7 | 2.7821 | 1.0714 | 1.9587 |
| Elo (sıralı lojit) | 1.0729 | 0.6489 | 0.2135 | 0.4041 | 0.6901 | 0.6908 | 2.8414 | — | — |
| Lig frekansı | 1.0837 | 0.6567 | 0.217 | 0.4093 | 0.6901 | 0.6908 | 2.8414 | 1.0668 | 1.9688 |

Kalibrasyon (ECE): H 0.0506, D 0.023, A 0.0478, OU2.5 0.0371, BTTS 0.016
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.0
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 386}

## Dönem: test (2025-07-01 → bugün), n=380

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 1.0264 | 0.6168 | 0.2021 | 0.4842 | 0.6928 | 0.6917 | 2.7765 | 1.0619 | 1.9317 |
| Yalnız Poisson güçleri | 1.0321 | 0.6204 | 0.2036 | 0.4816 | 0.6973 | 0.6937 | 2.7866 | 1.0665 | 1.9374 |
| Elo (sıralı lojit) | 1.0225 | 0.6147 | 0.2013 | 0.4737 | 0.6929 | 0.6897 | 2.8875 | — | — |
| Lig frekansı | 1.0733 | 0.6496 | 0.2176 | 0.45 | 0.6929 | 0.6897 | 2.8875 | 1.0951 | 1.9863 |

Kalibrasyon (ECE): H 0.0524, D 0.0174, A 0.044, OU2.5 0.0121, BTTS 0.0062
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.187
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 380}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=1.06: kalibrasyon dönemi 1.0719 → 1.0719; son sınavda 1.0264 → 1.0247. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 1.0708 / maç önü 1.0708 / naif 1.0837 (n=386); t=45: model 0.8629 / maç önü 1.0708 / naif 0.9024 (n=386)
**test**: t=0: model 1.0214 / maç önü 1.0214 / naif 1.0746 (n=283); t=45: model 0.855 / maç önü 1.0214 / naif 0.8913 (n=283)

**Güncel sezon (gol dakikalı maçlar)**: 

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
