# Kronolojik sınav raporu — Fransa Ligue 1

Üretim: 2026-12-09T20:22:16Z · Model: `xi=0.001,ridge=8.0,new=0,dc=0,alpha=0.25`

Değerler log loss (düşük = iyi). Her tahmin yalnızca tahmin anından önceki verilerle yapılmıştır (haftalık yeniden eğitim).

## Dönem: calib (2024-07-01 → 2025-07-01), n=305

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 0.9699 | 0.5754 | 0.2065 | 0.5639 | 0.6775 | 0.6839 | 3.0023 | 1.0601 | 1.8511 |
| Yalnız Poisson güçleri | 0.9718 | 0.5766 | 0.2072 | 0.5672 | 0.6758 | 0.6825 | 3.0036 | 1.0619 | 1.8537 |
| Elo (sıralı lojit) | 0.9743 | 0.5775 | 0.2068 | 0.5443 | 0.6867 | 0.6833 | 3.2097 | — | — |
| Lig frekansı | 1.0535 | 0.637 | 0.2363 | 0.4689 | 0.6867 | 0.6833 | 3.2097 | 1.1004 | 1.9426 |

Kalibrasyon (ECE): H 0.0646, D 0.0482, A 0.0241, OU2.5 0.0287, BTTS 0.0303
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.0
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 305}

## Dönem: test (2025-07-01 → bugün), n=423

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 0.9934 | 0.593 | 0.2069 | 0.5272 | 0.6874 | 0.6911 | 3.0287 | 1.0567 | 1.8637 |
| Yalnız Poisson güçleri | 0.993 | 0.5927 | 0.2068 | 0.5225 | 0.6887 | 0.6928 | 3.032 | 1.0571 | 1.8644 |
| Elo (sıralı lojit) | 0.9995 | 0.5972 | 0.2086 | 0.5225 | 0.6914 | 0.6927 | 3.179 | — | — |
| Lig frekansı | 1.0636 | 0.643 | 0.2312 | 0.4563 | 0.6914 | 0.6927 | 3.179 | 1.0869 | 1.9296 |

Kalibrasyon (ECE): H 0.0396, D 0.0029, A 0.0404, OU2.5 0.0115, BTTS 0.0234
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.17
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 423}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=1.3: kalibrasyon dönemi 0.9699 → 0.9637; son sınavda 0.9934 → 0.9927. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 0.9699 / maç önü 0.9699 / naif 1.0535 (n=305); t=45: model 0.7536 / maç önü 0.9699 / naif 0.8426 (n=305)
**test**: t=0: model 1.0053 / maç önü 1.0053 / naif 1.0695 (n=351); t=15: model 0.9395 / maç önü 0.9624 / naif 1.012 (n=282); t=30: model 0.8707 / maç önü 0.9624 / naif 0.9129 (n=282); t=45: model 0.8106 / maç önü 1.0053 / naif 0.8429 (n=351); t=60: model 0.7579 / maç önü 0.9624 / naif 0.7531 (n=282); t=75: model 0.6539 / maç önü 0.9624 / naif 0.6768 (n=282)

**Güncel sezon (gol dakikalı maçlar)**: t=0: model 1.0586 / maç önü 1.0586 (n=45); t=45: model 0.9032 / maç önü 1.0586 (n=45)

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
