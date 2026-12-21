# Kronolojik sınav raporu — Almanya Bundesliga

Üretim: 2026-12-21T05:32:43Z · Model: `xi=0.003,ridge=2.0,new=0,dc=1,alpha=0.25`

Değerler log loss (düşük = iyi). Her tahmin yalnızca tahmin anından önceki verilerle yapılmıştır (haftalık yeniden eğitim).

## Dönem: calib (2024-07-01 → 2025-07-01), n=305

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 1.0241 | 0.6131 | 0.2112 | 0.4951 | 0.6516 | 0.676 | 3.1212 | 1.056 | 1.8867 |
| Yalnız Poisson güçleri | 1.0248 | 0.6132 | 0.211 | 0.4951 | 0.6512 | 0.6745 | 3.1212 | 1.0571 | 1.8891 |
| Elo (sıralı lojit) | 1.027 | 0.6166 | 0.2132 | 0.4852 | 0.6734 | 0.6856 | 3.3181 | — | — |
| Lig frekansı | 1.0964 | 0.6664 | 0.2388 | 0.3869 | 0.6734 | 0.6856 | 3.3181 | 1.1083 | 1.958 |

Kalibrasyon (ECE): H 0.0534, D 0.0313, A 0.0715, OU2.5 0.0309, BTTS 0.0498
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.0
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 305}

## Dönem: test (2025-07-01 → bugün), n=432

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 0.983 | 0.5838 | 0.2012 | 0.5486 | 0.6469 | 0.6658 | 3.1462 | 1.0456 | 1.8319 |
| Yalnız Poisson güçleri | 0.9862 | 0.5857 | 0.2019 | 0.5463 | 0.6546 | 0.6689 | 3.157 | 1.0462 | 1.8329 |
| Elo (sıralı lojit) | 0.9759 | 0.5791 | 0.1996 | 0.544 | 0.6471 | 0.6653 | 3.306 | — | — |
| Lig frekansı | 1.0655 | 0.6444 | 0.2317 | 0.456 | 0.6471 | 0.6653 | 3.306 | 1.0934 | 1.9276 |

Kalibrasyon (ECE): H 0.0515, D 0.0272, A 0.0271, OU2.5 0.0755, BTTS 0.0205
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.208
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 432}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=0.82: kalibrasyon dönemi 1.0241 → 1.0212; son sınavda 0.983 → 0.9882. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 1.024 / maç önü 1.024 / naif 1.0964 (n=305); t=45: model 0.7868 / maç önü 1.024 / naif 0.8501 (n=305)
**test**: t=0: model 0.9711 / maç önü 0.9711 / naif 1.0658 (n=339); t=15: model 0.9302 / maç önü 0.9773 / naif 1.0285 (n=306); t=30: model 0.878 / maç önü 0.9773 / naif 0.984 (n=306); t=45: model 0.7621 / maç önü 0.9711 / naif 0.8343 (n=339); t=60: model 0.6699 / maç önü 0.9773 / naif 0.7733 (n=306); t=75: model 0.6179 / maç önü 0.9773 / naif 0.6984 (n=306)

**Güncel sezon (gol dakikalı maçlar)**: t=0: model 0.9143 / maç önü 0.9143 (n=33); t=45: model 0.7103 / maç önü 0.9143 (n=33)

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
