# Kronolojik sınav raporu — İtalya Serie B

Üretim: 2026-12-09T20:21:57Z · Model: `xi=0.002,ridge=8.0,new=0,dc=1,alpha=0.5`

Değerler log loss (düşük = iyi). Her tahmin yalnızca tahmin anından önceki verilerle yapılmıştır (haftalık yeniden eğitim).

## Dönem: calib (2024-07-01 → 2025-07-01), n=386

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 1.0718 | 0.6482 | 0.213 | 0.3964 | 0.6974 | 0.6948 | 2.7724 | 1.0697 | 1.9571 |
| Yalnız Poisson güçleri | 1.0706 | 0.6474 | 0.2123 | 0.3938 | 0.7068 | 0.7 | 2.7821 | 1.0716 | 1.9588 |
| Elo (sıralı lojit) | 1.0729 | 0.6489 | 0.2135 | 0.4041 | 0.6901 | 0.6908 | 2.8414 | — | — |
| Lig frekansı | 1.0837 | 0.6567 | 0.217 | 0.4093 | 0.6901 | 0.6908 | 2.8414 | 1.0668 | 1.9688 |

Kalibrasyon (ECE): H 0.0474, D 0.0232, A 0.0479, OU2.5 0.0371, BTTS 0.0161
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.0
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 386}

## Dönem: test (2025-07-01 → bugün), n=380

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 1.027 | 0.6175 | 0.2023 | 0.4816 | 0.6941 | 0.6912 | 2.7809 | 1.0446 | 1.912 |
| Yalnız Poisson güçleri | 1.033 | 0.6214 | 0.2038 | 0.4842 | 0.6982 | 0.6924 | 2.7903 | 1.0488 | 1.9171 |
| Elo (sıralı lojit) | 1.0221 | 0.6145 | 0.2012 | 0.4737 | 0.6929 | 0.6897 | 2.8875 | — | — |
| Lig frekansı | 1.0733 | 0.6496 | 0.2176 | 0.45 | 0.6929 | 0.6897 | 2.8875 | 1.0713 | 1.957 |

Kalibrasyon (ECE): H 0.0539, D 0.0055, A 0.0534, OU2.5 0.0277, BTTS 0.0164
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.187
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 380}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=1.06: kalibrasyon dönemi 1.0718 → 1.0717; son sınavda 1.027 → 1.0252. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 1.0707 / maç önü 1.0707 / naif 1.0837 (n=386); t=45: model 0.8633 / maç önü 1.0707 / naif 0.9024 (n=386)
**test**: t=0: model 1.0359 / maç önü 1.0359 / naif 1.0781 (n=309); t=45: model 0.855 / maç önü 1.0359 / naif 0.8858 (n=309)

**Güncel sezon (gol dakikalı maçlar)**: 

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
