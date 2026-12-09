# Kronolojik sınav raporu — İngiltere Championship

Üretim: 2026-12-09T20:19:46Z · Model: `xi=0.001,ridge=2.0,new=0,dc=0,alpha=0.5`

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
| Seçilen model | 1.0685 | 0.6464 | 0.2243 | 0.4407 | 0.7016 | 0.6863 | 2.8839 | 1.076 | 1.9731 |
| Yalnız Poisson güçleri | 1.0808 | 0.6547 | 0.2279 | 0.4268 | 0.7113 | 0.6882 | 2.9057 | 1.0787 | 1.9836 |
| Elo (sıralı lojit) | 1.0626 | 0.6421 | 0.2225 | 0.423 | 0.6952 | 0.69 | 2.9452 | — | — |
| Lig frekansı | 1.0831 | 0.6563 | 0.2298 | 0.4192 | 0.6952 | 0.69 | 2.9452 | 1.0867 | 1.992 |

Kalibrasyon (ECE): H 0.035, D 0.0026, A 0.0385, OU2.5 0.0578, BTTS 0.0574
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.178
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 792}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=1.1: kalibrasyon dönemi 1.0269 → 1.0264; son sınavda 1.0685 → 1.0705. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 1.0281 / maç önü 1.0281 / naif 1.0735 (n=556); t=45: model 0.8692 / maç önü 1.0281 / naif 0.9022 (n=556)
**test**: t=0: model 1.0688 / maç önü 1.0688 / naif 1.0854 (n=651); t=45: model 0.8684 / maç önü 1.0688 / naif 0.9052 (n=651)

**Güncel sezon (gol dakikalı maçlar)**: t=0: model 1.1078 / maç önü 1.1078 (n=95); t=45: model 0.8823 / maç önü 1.1078 (n=95)

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
