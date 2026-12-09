# Kronolojik sınav raporu — Yunanistan Super League

Üretim: 2026-12-09T21:09:43Z · Model: `xi=0.002,ridge=2.0,new=0,dc=0,alpha=0.75`

Değerler log loss (düşük = iyi). Her tahmin yalnızca tahmin anından önceki verilerle yapılmıştır (haftalık yeniden eğitim).

## Dönem: calib (2024-07-01 → 2025-07-01), n=236

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 0.9948 | 0.5899 | 0.2091 | 0.5212 | 0.6973 | 0.6913 | 2.7603 | 1.0121 | 1.8743 |
| Yalnız Poisson güçleri | 0.9902 | 0.5876 | 0.2079 | 0.5254 | 0.6982 | 0.6973 | 2.7625 | 1.0137 | 1.8707 |
| Elo (sıralı lojit) | 1.0041 | 0.5926 | 0.2105 | 0.5254 | 0.7209 | 0.6981 | 3.1019 | — | — |
| Lig frekansı | 1.0774 | 0.6534 | 0.2402 | 0.411 | 0.7209 | 0.6981 | 3.1019 | 1.0812 | 1.973 |

Kalibrasyon (ECE): H 0.0934, D 0.0263, A 0.0659, OU2.5 0.058, BTTS 0.0175
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.0
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 236}

## Dönem: test (2025-07-01 → bugün), n=270

| Model | 1X2 LL | 1X2 Brier | RPS | İsabet | 2,5 Ü/A LL | KG LL | Skor LL | İY 1X2 LL | İY/MS LL |
|---|---|---|---|---|---|---|---|---|---|
| Seçilen model | 0.9127 | 0.5367 | 0.1781 | 0.5852 | 0.6892 | 0.6863 | 2.7838 | 1.0236 | 1.8761 |
| Yalnız Poisson güçleri | 0.9179 | 0.5396 | 0.1797 | 0.5556 | 0.6918 | 0.6939 | 2.8088 | 1.0255 | 1.8808 |
| Elo (sıralı lojit) | 0.9048 | 0.5331 | 0.1766 | 0.5741 | 0.6966 | 0.695 | 3.057 | — | — |
| Lig frekansı | 1.0684 | 0.6461 | 0.2307 | 0.4481 | 0.6966 | 0.695 | 3.057 | 1.088 | 2.049 |

Kalibrasyon (ECE): H 0.0523, D 0.0337, A 0.0406, OU2.5 0.0134, BTTS 0.0462
Tarihi yaklaşık (Wikipedia'dan tamamlanan) maç oranı: 0.641
Sızıntı kontrolü: {'max_train_date_lt_block_start': True, 'n': 270}

## Kalibrasyon düzeltmesi

1X2 sıcaklık ölçekleme T=0.9: kalibrasyon dönemi 0.9948 → 0.9936; son sınavda 0.9127 → 0.9196. Uygulanmadı: Kazanç küçük ve sıcaklık ölçekleme ortak skor dağılımından türetilen pazarlar arasındaki tutarlılığı bozar.

## Canlı (tarihsel yeniden oynatma) sınavı

Dakika t'deki skorla maç sonucu (1X2) log loss. 'prematch' = maç önü tahmini değiştirmeden; 'naive' = skor durumuna koşullu lig frekansı.

**calib**: t=0: model 0.9946 / maç önü 0.9946 / naif 1.0774 (n=236); t=45: model 0.8477 / maç önü 0.9946 / naif 0.8912 (n=236)
**test**: t=0: model 0.9088 / maç önü 0.9088 / naif 1.0641 (n=94); t=15: model 0.8213 / maç önü 0.9004 / naif 0.9233 (n=33); t=30: model 0.8595 / maç önü 0.9004 / naif 1.0072 (n=33); t=45: model 0.8242 / maç önü 0.9088 / naif 0.9596 (n=94); t=60: model 0.7391 / maç önü 0.9004 / naif 0.8661 (n=33); t=75: model 0.7386 / maç önü 0.9004 / naif 0.7926 (n=33)

**Güncel sezon (gol dakikalı maçlar)**: t=0: model 0.9004 / maç önü 0.9004 (n=33); t=15: model 0.8213 / maç önü 0.9004 (n=33); t=30: model 0.8595 / maç önü 0.9004 (n=33); t=45: model 0.7454 / maç önü 0.9004 (n=33); t=60: model 0.7391 / maç önü 0.9004 (n=33); t=75: model 0.7386 / maç önü 0.9004 (n=33)

Not: Gerçek canlı veri gecikmesi bu sınavda ölçülmez; olay zamanları sonradan kaydedilmiş veriden gelir.
