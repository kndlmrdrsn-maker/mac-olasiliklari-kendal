# Kronolojik sınav raporu — Almanya Bundesliga

Üretim: 2026-12-09T20:20:18Z · Model: `xi=0.003,ridge=2.0,new=0,dc=1,alpha=0.25`

Değerler log loss (düşük = iyi). Her tahmin yalnızca tahmin anından önceki verilerle yapılmıştır (haftalık yeniden eğitim).

## Dönem: calib (2024-07-01 → 2025-07-01), n=305

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 1.0241 | 0.6131 | 0.2112 | 0.4951 | 0.6516 | 0.676 | 3.1212 | 1.0553 | 1.8863 |
| Yalnız Poisson güçleri | 1.0248 | 0.6132 | 0.211 | 0.4951 | 0.6512 | 0.6745 | 3.1212 | 1.0563 | 1.8886 |
| Elo (sıralı lojit) | 1.027 | 0.6166 | 0.2132 | 0.4852 | 0.6734 | 0.6856 | 3.3181 | — | — |
| Lig frekansı | 1.0964 | 0.6664 | 0.2388 | 0.3869 | 0.6734 | 0.6856 | 3.3181 | 1.1083 | 1.958 |

Kalibrasyon (ECE): H 0.0535, D 0.031, A 0.0675, OU2.5 0.0309, BTTS 0.0497
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.0
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 305}

## Dönem: test (2025-07-01 → bugün), n=414

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 0.982 | 0.5834 | 0.2003 | 0.5483 | 0.6483 | 0.6713 | 3.139 | 1.0457 | 1.8349 |
| Yalnız Poisson güçleri | 0.9837 | 0.5845 | 0.2006 | 0.5459 | 0.6556 | 0.6748 | 3.1495 | 1.0465 | 1.8367 |
| Elo (sıralı lojit) | 0.9785 | 0.5811 | 0.1997 | 0.5483 | 0.6506 | 0.6689 | 3.3012 | — | — |
| Lig frekansı | 1.0672 | 0.6455 | 0.2316 | 0.4517 | 0.6506 | 0.6689 | 3.3012 | 1.0929 | 1.9276 |

Kalibrasyon (ECE): H 0.0554, D 0.0255, A 0.0232, OU2.5 0.0734, BTTS 0.021
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.174
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 414}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=0.82: kalibrasyon dönemi 1.0241 → 1.0212; son sınavda 0.982 → 0.9873. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 1.024 / maç önü 1.024 / naif 1.0964 (n=305); t=45: model 0.7896 / maç önü 1.024 / naif 0.8501 (n=305)
**test**: t=0: model 0.9766 / maç önü 0.9766 / naif 1.0683 (n=342); t=15: model 0.9161 / maç önü 0.9655 / naif 1.0153 (n=294); t=30: model 0.8689 / maç önü 0.9655 / naif 0.969 (n=294); t=45: model 0.7672 / maç önü 0.9766 / naif 0.8348 (n=342); t=60: model 0.672 / maç önü 0.9655 / naif 0.7686 (n=294); t=75: model 0.6334 / maç önü 0.9655 / naif 0.6907 (n=294)

**Güncel sezon (gol dakikalı maçlar)**: t=0: model 0.9711 / maç önü 0.9711 (n=36); t=45: model 0.7467 / maç önü 0.9711 (n=36)

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
