# Kronolojik sınav raporu — İngiltere Championship

Üretim: 2026-12-09T21:02:27Z · Model: `xi=0.001,ridge=2.0,new=0,dc=0,alpha=0.5`

Değerler log loss (düşük = iyi). Her tahmin yalnızca tahmin anından önceki verilerle yapılmıştır (haftalık yeniden eğitim).

## Dönem: calib (2024-07-01 → 2025-07-01), n=556

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 1.0269 | 0.618 | 0.2078 | 0.4802 | 0.6825 | 0.6872 | 2.7527 | 1.0475 | 1.922 |
| Yalnız Poisson güçleri | 1.0234 | 0.6164 | 0.2069 | 0.4748 | 0.6825 | 0.6875 | 2.747 | 1.0456 | 1.9169 |
| Elo (sıralı lojit) | 1.0364 | 0.6236 | 0.2105 | 0.4748 | 0.6898 | 0.6931 | 2.8748 | — | — |
| Lig frekansı | 1.0735 | 0.6485 | 0.2229 | 0.4568 | 0.6898 | 0.6931 | 2.8748 | 1.0699 | 1.9723 |

Kalibrasyon (ECE): H 0.0312, D 0.0169, A 0.041, OU2.5 0.0201, BTTS 0.0116
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.0
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 556}

## Dönem: test (2025-07-01 → bugün), n=792

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 1.0698 | 0.6474 | 0.2248 | 0.4331 | 0.7026 | 0.6861 | 2.8855 | 1.0784 | 1.9749 |
| Yalnız Poisson güçleri | 1.0823 | 0.6558 | 0.2284 | 0.4179 | 0.7145 | 0.6885 | 2.9096 | 1.0811 | 1.9855 |
| Elo (sıralı lojit) | 1.064 | 0.6431 | 0.223 | 0.4179 | 0.6952 | 0.69 | 2.9452 | — | — |
| Lig frekansı | 1.0831 | 0.6563 | 0.2298 | 0.4192 | 0.6952 | 0.69 | 2.9452 | 1.0894 | 1.9939 |

Kalibrasyon (ECE): H 0.0438, D 0.0042, A 0.043, OU2.5 0.059, BTTS 0.057
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.178
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 792}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=1.1: kalibrasyon dönemi 1.0269 → 1.0264; son sınavda 1.0698 → 1.0719. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 1.0281 / maç önü 1.0281 / naif 1.0735 (n=556); t=45: model 0.8692 / maç önü 1.0281 / naif 0.9022 (n=556)
**test**: t=0: model 1.0664 / maç önü 1.0664 / naif 1.0825 (n=644); t=45: model 0.8675 / maç önü 1.0664 / naif 0.9045 (n=644)

**Güncel sezon (gol dakikalı maçlar)**: t=0: model 1.0932 / maç önü 1.0932 (n=88); t=45: model 0.8771 / maç önü 1.0932 (n=88)

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
