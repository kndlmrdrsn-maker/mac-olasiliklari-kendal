# Futbol Veri Motoru

Python 3.11 ile çalışır. API anahtarı, ücretli abonelik, LLM ve zorunlu Python paketi yok. Komutları bu klasörde çalıştır.

```powershell
python -m unittest -v
python motor.py collect
python motor.py report --output out/coverage.json
python motor.py export --league tr1 --format bot --output out/bot_tr1.json
```

- `collect --source of-tr1-2026-27,ol-de1` seçili uç noktaları işler. `sources` katalog anahtarlarını listeler.
- `collect --refresh` yeniden indirmeyi zorlamak yerine koşullu HTTP kontrolü yapar. Kaynağın bekleme süresi geçerlidir.
- `python motor.py --research collect --output out/research-collection.json` açık StatsBomb araştırmasını ayrı `data/research.sqlite3` dosyasına alır. Bu arşiv ana proje çıktısına dahil edilmez.
- `python motor.py history of-tr1-2026-27 KAYIT_ID` geçmiş sürümleri gösterir. Ham sıkıştırılmış yanıtı çıkarmak için `python motor.py raw SHA256 --output orijinal.txt` kullanılabilir.
- `page_snapshot.py`, izinli bir kaynaktan alınmış **yerel** HTML veya kaydedilmiş tarayıcı DOM’undaki SportsEvent JSON-LD bloklarını denetler. Canlı tarayıcı oturumu başlatmaz. Etkin kaynakların hepsi daha az masraflı doğrudan veri uç noktaları sunduğu için Playwright kullanılmadı.

## Veri ve zaman sözleşmesi

| Alan | Anlamı |
|---|---|
| `id`, `source_key`, `canonical_id` | Sağlayıcı gözlem kimliği, uç nokta kimliği ve uzlaştırma kimliği. Takım adı eşlemeleri açıkça `sources.py` içinde. Tarihi değişen bir kanonik kimlik, eski bot kimliğinin otomatik yerine geçmemeli. |
| `date`, `time`, `kickoff_utc` | Kaynağın tarih ve saat bilgisi. Planlanan tarih, fiilî başlangıç kanıtı sayılmaz. UTC kaynaktan alınır ya da doğrulanmış lig diliminden dönüştürülür. Windows Python’da IANA zaman dilimi yoksa yerel saat korunur, UTC boş kalabilir. |
| `score_1h`, `score_2h`, `score_90`, `score_final` | İlk yarı, yalnızca ikinci yarı, 90 dakika ve bildirilen nihai skor. Belirsiz uzatma/seri sonucu, 90 dakika skoruna çevrilmez. Millî maç CSV’si için nihai skor uzatma içerebilir. |
| `goals`, `details` | Varsa gol olayları, dakika ve ek süre. Uluslararası gol grupları ayrı gözlem olarak saklanır. StatsBomb olayında ham aksiyon koordinatları ayrı ham sürümde kalır. |
| `source_url`, `license`, `source_published_at`, `available_at` | Kaynak ve lisans, zaman dilimi doğrulanmış kaynak güncellemesi, bu **sürümün** sisteme ilk ulaştığı an. Belirsiz yayın zamanı boş kalır. |

Dışa aktarım biçimleri `observations` (varsayılan, kaynak bazında), `reconciled` (maç ve çelişki listesi) ve `bot` (ana projenin beklediği maç alanları). Çelişkili adaylar bot çıktısına girmez. ODbL verisini toplu yayımlamadan önce sağlayıcının atıf ve paylaşım koşullarını uygulayın. `bot` çıktısı varsayılan olarak ODbL satırlarını dışarıda tutar. Bilinçli olarak dahil etmek için `--include-odbl` gerekir.

Geçmiş sınavda `export --as-of 2026-12-09T19:30:00Z` ile yalnız o zamana kadar gözlenmiş sürümleri kullanın. **İlk yüklemeden önceki bilgi anları bu arşivden üretilemez.** Eski maç tarihi, o skorun o gün sistemde bilindiği anlamına gelmez. Ana model veri kesitini maç tarihiyle birlikte `available_at` üzerinden uygulamalı.

## Ana projeye entegrasyon

1. Motoru ayrı dizin olarak koruyun. `out/bot_tr1.json` üretildikten sonra ana projede bir okuyucu/adaptör ekleyin. Dosya `hg`, `ag`, `hthg`, `htag`, `home`, `away`, `id` ve diğer maç alanlarını içerir. Takım ve maç kimliği eşleme sınavı yapmadan geçmiş tahmin günlüklerini yeni kimliklerle birleştirmeyin.
2. GitHub Actions için bu klasörü depo köküne `Futbol_Veri_Motoru/` adıyla ekleyip `github-actions.example.yml` dosyasını `.github/workflows/futbol-veri.yml` olarak uyarlayın. Şablon salt okunur depo yetkisiyle test, toplama, arşiv önbelleği ve rapor çıktısı üretir. Ana proje aynı işte kullanılacaksa, veri derlemesinden önce motorun toplama ve dışa aktarma adımlarını çağırın ya da doğrulanmış çıktıyı diğer işten alın.
3. GitHub önbelleği kalıcı yedek değildir. Kota veya saklama süresi dolarsa geri yüklenmeyebilir. İlk başarılı koşuda kaynak durumlarını ve artefaktı kontrol edin. Uzun süreli bilgi-kesiti geçmişi gerekiyorsa SQLite dosyası için ayrıca yetkili ve lisansa uygun kalıcı yedek saklayın. Şablon **GitHub Actions üzerinde fiilen çalıştırılmadı**.

Sağlıklı değişmeyen içerik yeniden arşivlenmez. Ağ kesintisi, CAPTCHA, yanıt şeması hatası ve büyük kayıt kaybında son sağlam arşiv kalır. Doğrulanmış skoru silen yeni kaynak sürümü reddedilir. Toplama çıkış kodu `0` sağlıklı işlem, `3` kısmi/kesintili işlem, `2` kullanılabilir veri yok veya komut hatası anlamına gelir.

Test sonuçları ve izin incelemesi [KAYNAKLAR.md](KAYNAKLAR.md) dosyasında. Sayısal besleme ayrıntıları `out/coverage.json` ve `out/research-coverage.json` içindedir.
