# Kronolojik sınav raporu — Portekiz Primeira Liga

Üretim: 2026-12-09T20:23:12Z · Model: `xi=0.002,ridge=2.0,new=0,dc=0,alpha=0.25`

Değerler log loss (düşük = iyi). Her tahmin yalnızca tahmin anından önceki verilerle yapılmıştır (haftalık yeniden eğitim).

## Dönem: calib (2024-07-01 → 2025-07-01), n=306

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 0.9471 | 0.5607 | 0.1872 | 0.5327 | 0.6724 | 0.6976 | 2.7204 | 1.0021 | 1.7938 |
| Yalnız Poisson güçleri | 0.9469 | 0.5606 | 0.1871 | 0.5294 | 0.6755 | 0.7003 | 2.7243 | 1.0012 | 1.7931 |
| Elo (sıralı lojit) | 0.9525 | 0.5645 | 0.1893 | 0.549 | 0.6942 | 0.6928 | 3.0219 | — | — |
| Lig frekansı | 1.0814 | 0.6542 | 0.2303 | 0.4314 | 0.6942 | 0.6928 | 3.0219 | 1.0774 | 1.9422 |

Kalibrasyon (ECE): H 0.0315, D 0.023, A 0.0523, OU2.5 0.0241, BTTS 0.0739
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.0
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 306}

## Dönem: test (2025-07-01 → bugün), n=423

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 0.9249 | 0.5468 | 0.181 | 0.5697 | 0.6779 | 0.6907 | 2.8029 | 0.9689 | 1.7824 |
| Yalnız Poisson güçleri | 0.9237 | 0.546 | 0.1808 | 0.565 | 0.6798 | 0.692 | 2.8052 | 0.9682 | 1.7799 |
| Elo (sıralı lojit) | 0.9329 | 0.5517 | 0.1826 | 0.565 | 0.6903 | 0.6941 | 3.0507 | — | — |
| Lig frekansı | 1.08 | 0.6544 | 0.2327 | 0.4137 | 0.6903 | 0.6941 | 3.0507 | 1.0755 | 1.9508 |

Kalibrasyon (ECE): H 0.0644, D 0.0287, A 0.0593, OU2.5 0.0487, BTTS 0.0134
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.13
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 423}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=1.08: kalibrasyon dönemi 0.9471 → 0.9465; son sınavda 0.9249 → 0.924. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 0.9473 / maç önü 0.9473 / naif 1.0814 (n=306); t=45: model 0.7923 / maç önü 0.9473 / naif 0.8649 (n=306)
**test**: t=0: model 0.93 / maç önü 0.93 / naif 1.0847 (n=368); t=45: model 0.7892 / maç önü 0.93 / naif 0.8754 (n=368)

**Güncel sezon (gol dakikalı maçlar)**: t=0: model 0.9615 / maç önü 0.9615 (n=62); t=45: model 0.7831 / maç önü 0.9615 (n=62)

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
