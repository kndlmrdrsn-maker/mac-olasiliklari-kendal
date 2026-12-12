# Teknik kararlar ve gerekçeleri

Bu belge, sistemi devralacak kişinin "neden böyle?" sorusuna cevap verir. Sayısal sınav
sonuçları `docs/raporlar/sinav_<lig>.md` dosyalarında, her derlemede yeniden üretilir.

## 1. Mimari: statik site + merkezî toplu hesaplama

- **Karar:** Tüm veri alımı ve model hesabı bir Python toplu işinde (`python -m engine.build`)
  merkezî olarak yapılır; çıktılar `site/data/*.json` dosyalarına yazılır. Site saf HTML/JS'dir,
  sunucu tarafı kod yoktur.
- **Neden:** Bütçe sıfır; statik site ücretsiz barındırılabilir (GitHub Pages, Claude Artifact).
  Aynı veri/model sürümü tüm kullanıcılarla paylaşılır; kullanıcı isteği hiçbir zaman veri
  kaynağına gitmez (kota/izin sorunu yok). Skor modelleri CPU'da milisaniyeler sürer, GPU gerekmez.
- **Canlı hesap tarayıcıda:** `site/engine.js`, `engine/model.py` içindeki `joint()` ve
  `next_goal()` fonksiyonlarının birebir JS karşılığıdır. Eşdeğerlik `tests/test_engine.py::test_js_engine_parity`
  ile sınanır (5 durumda 8 olasılık, tolerans 2e-5).
- **LLM bağımlılığı yok:** Açıklamalar `engine/explain.py` içinde kural/şablonla sayılardan üretilir.

## 2. Veri kaynakları

| Kaynak | Kullanım | Lisans / koşul | Karar |
|---|---|---|---|
| OpenFootball `europe` | Geçmiş sezonlar, fikstür tarihleri, devre skorları, (2026-27 ilk 4 hafta) gol dakikaları | CC0 1.0 | **Birincil** |
| İngilizce Wikipedia sezon sayfası sonuç matrisi | OpenFootball'da sonucu eksik geçmiş maçlar | Metin CC BY-SA 4.0; skorlar olgusal veri | **Tamamlayıcı**, çapraz kontrollü |
| Football-Data.co.uk | — | Sayfa: veri "private individuals only, NOT commerical or data training products using automated bots/scrapers/AI" | **Kullanılmadı** |
| OpenFootball `champions-league`, `england`, `deutschland`, `espana`, `italy`, `austria`, `belgium`, `world` | Diğer ligler ve Avrupa kupaları arşivi | CC0 1.0 | **Birincil** (git ile sığ klon; GitHub API sınırına takılmaz) |
| Wikipedia maç kutuları (kupa sayfaları) | Kupa fikstür ve sonuçları, gol dakikaları | CC BY-SA 4.0 metin; skorlar olgusal | **Kupalar için birincil** |
| martj42/international_results | Millî maçlar, golcüler, penaltılar | CC0 | **Millî maçlar için birincil** |
| StatsBomb açık veri | — | Yeniden dağıtım yasak, kayıt şartı, güncel sezon yok | **Kullanılmadı** |
| API-Football vb. | — | Hesap/anahtar gerekir; yayın lisansı vermez | **Kullanılmadı** |

Bulgular (9 Aralık 2026 itibarıyla):
- OpenFootball'un otomatik güncellemesi 6 Ekim 2026'da durmuş. Süper Lig 2026-27 dosyasında yalnızca
  1-4. haftaların sonuçları var; 2025-26 dosyası 99/306 maçta kalmış; 2021-22 ve 2022-23 sezonları yok.
- Wikipedia matrisi 7 Aralık 2026'ya kadar güncel. Çakışan maçlarda iki kaynak karşılaştırıldı:
  Süper Lig 2025-26'da 99/99, 2026-27'de 36/36, 2024-25'te 337/338 uyumlu (tek fark Göztepe–Adana
  Demirspor: hükmen sonuç düzeltmesi). Eredivisie 2026-27 63/63, 2025-26 305/305; Primeira Liga
  2026-27 62/62 uyumlu.
- Veri tazeliği kapısı: güncel sezonun son sonucu 14 günden eskiyse lig "veri eski" olarak işaretlenir
  ve tahminler kayda alınmaz (ör. ilk derlemede "Sporting CP" adı eşleşmediği için Primeira Liga 80 gün
  eski kalmıştı; ad eşlemesi düzeltildi).
- Kural (`engine/data.py`): Wikipedia yalnızca OpenFootball'da sonucu eksik maçları doldurur; çakışan
  maçlarda uyuşmazlık oranı %2'yi aşarsa o sezon Wikipedia kullanılmaz ve uyarı yayımlanır.
- Wikipedia matrisinde tarih ve devre skoru yok. Bu maçların tarihi OpenFootball fikstüründeki
  **planlanan** tarihtir (`date_approx=True`). Ertelenen maçlarda birkaç günlük hata olabilir; sınav
  raporu bu maçların oranını gösterir.
- Ham Wikipedia metni depoya işlenmez (`.gitignore`); yalnızca türetilmiş skorlar kullanılır.

## 3. Model

**Ortak skor dağılımı (tek kaynak):** Her maç için ilk yarı skoru ve (devre durumuna koşullu)
ikinci yarı skoru modellenir; maç sonu skoru ikisinin toplamıdır. 1X2, çifte şans, alt/üst,
karşılıklı gol, takım golü, handikap, ilk yarı, ikinci yarı, İY/MS ve "daha çok gol olacak yarı"
aynı tablodan türetilir; bu yüzden birbirleriyle tutarlıdır (testlerle doğrulanır).

- İlk yarı: Poisson(λ·φ); ikinci yarı: Poisson(λ·(1−φ)·k[durum]), durum = devre sonunda önde / eşit / geride.
  φ ve k, eğitim penceresindeki devre skorlu maçlardan ağırlıklı en çok olabilirlikle tahmin edilir.
  Süper Lig'de (son eğitim) ev sahibi devrede gerideyse ikinci yarı gol hızı ~%19 artıyor, öndeyse ~%19 düşüyor.
- **Gol beklentisi λ** iki bileşenin log-ölçekte harmanıdır (ağırlık α seçim döneminde belirlenir):
  1. Zaman ağırlıklı (w = e^(−ξ·gün)), ridge cezalı Poisson regresyonu: lig düzeyi, iç saha, takım hücum/savunma.
  2. Elo→gol: gol farkı ağırlıklı Elo reytingi (K=20, iç saha 60, yeni takım 1450, sezon başında
     ortalamaya 1/3 geri çekme); reyting farkı Poisson GLM ile ev/deplasman gol beklentisine çevrilir.
- **Neden harman:** İlk denemede saf Poisson güçleri 1X2'de Elo kıyas modelinin gerisinde kaldı ve
  2,5 alt/üstte lig frekansını geçemedi. Elo bileşeni eklenince her ikisi de iyileşti (bkz. sınav raporu
  "Yalnız Poisson güçleri" satırı). Elo'yu yalnızca 1X2 veren ayrı bir model yerine gol beklentisine
  çevirmek, tüm pazarların ortak dağılımdan türetilmesini korur.
- **Dixon–Coles ρ:** Her eğitimde tahmin edilir ama yalnızca seçim döneminde ölçüt toplamında
  >0,002 nat kazanç sağlarsa kullanılır. Süper Lig ve Primeira Liga'da kazanç sağlamadı → kapalı;
  Eredivisie'de sağladı → açık. Açıkken İY/MS tablosu, hem ilk yarı (satır) hem maç sonu (sütun)
  marjinallerine oransal uydurma (IPF) ile yeniden dengelenir; tutarlılık testle doğrulanır.
- **Seçilen modeller (seçim dönemi 2023-24):** Süper Lig ξ=0,001, α=1 (Elo→gol); Eredivisie ξ=0,003,
  α=0,5, DC açık; Primeira Liga ξ=0,002, α=0,25. Hepsinde ridge=2, yeni takım ofseti kapalı.
- **Sıcaklık ölçekleme (kalibrasyon):** Kalibrasyon döneminde ölçülür, son sınavdaki etkisi raporlanır;
  ortak dağılımın tutarlılığını bozacağı ve kazanç küçük olduğu için uygulanmaz.
- **Kullanılmayan değişkenler:** derbi, hava, kadro, sakatlık, xG, oran. İzinli tarihçeli veri olmadığı
  için katkıları ölçülemez; test edilmeden sabit etki atanmadı. Kırmızı kart: canlı modelde yok, çünkü
  elimizdeki veride kart olayı yok ve etkisi sınanamaz.

## 4. Doğrulama protokolü

- **Kronolojik, ileri yürüyen sınav** (`engine/backtest.py`): test maçları haftalık bloklara ayrılır; her
  blok için model yalnızca blok başlangıcından ÖNCEKİ maçlarla yeniden eğitilir. Her kayıtta
  `train_max < tarih` doğrulanır; ayrıca `test_no_leakage_future_rows_do_not_change_fit` gelecekteki
  satırları bozup modelin değişmediğini sınar.
- **Ayrık dönemler:** seçim 2023-07→2024-07, kalibrasyon 2024-07→2025-07, son sınav 2025-07→bugün.
  Hiperparametre ızgarası (ξ × ridge × yeni takım × α, ardından DC) yalnızca seçim dönemi skoruyla seçilir.
- **Ölçüler:** log loss (birincil), Brier, RPS, isabet, kalibrasyon eğrisi + ECE; pazarlar için ayrı log loss.
- **Kıyaslar:** lig frekansı (bilgisiz), Elo + sıralı lojit (aynı haftalık bilgi kesitiyle), yalnız Poisson güçleri.
  Oran verisi olmadığı için marjı arındırılmış piyasa kıyası yapılamadı.
- **Yayın kapısı:** Bir lig, son sınavda ≥100 maç ve 1X2 log loss'ta lig frekansını geçmezse "kapalı"
  olarak işaretlenir ve tahminleri kayda alınmaz.
- **Pazar düzeyinde dürüstlük:** Arayüzde her sınanan pazarın yanında son sınav sonucu rozet olarak
  gösterilir; ör. karşılıklı gol pazarında model lig frekansını geçemediyse bu açıkça yazılır.

## 5. Tahmin kaydı ve "öğrenme"

- `data/state/predictions_<lig>.jsonl` ekleme-yalnız kayıttır. Her derlemede, başlama anından önce
  yapılan tahminler (maç kimliği, model sürümü, veri imzası, zaman) yazılır. Saat bilinmiyorsa güvenli
  son an "planlanan tarih − 3 gün"dür. GitHub Actions bu dosyayı her çalıştırmada depoya işler; commit
  zamanı tahminin sonuçtan önce yapıldığının bağımsız kanıtıdır.
- Sonuçlar geldikçe "ileriye dönük sınav" (Doğrulama sekmesi) dolar.
- `data/state/first_seen_<lig>.json`: sonucun sisteme ilk girdiği zaman (olay zamanından ayrı) ve
  kaynaktaki sonradan düzeltmeler (ör. hükmen, hatalı giriş) iz olarak tutulur.
- **Model davranışı tek sonuca göre değişmez:** Hiperparametreler `models/<lig>.json` içinde dondurulur;
  günlük derleme yalnızca aynı tanımla parametreleri yeni veriyle yeniden tahmin eder. Seçim yalnızca
  `--select` ile, tercihen sezon sonunda ve tüm dönem sınavı yeniden çalıştırılarak yapılır.

## 6. Canlı analiz

- İzinli ve ücretsiz canlı veri akışı bulunamadı. Bu yüzden canlı hesap iki modda: **manuel giriş**
  (dakika, skor, devre skoru) ve **tarihsel yeniden oynatma** (gol dakikası kayıtlı maçlar). Arayüz bunu
  açıkça yazar.
- Model: maç önü λ'lar + kalan süre oranı + mevcut skor + (ikinci yarıda) devre durumu. Yarı içinde gol
  yoğunluğu sabit varsayılır (dakika profili için yeterli veri yok: yalnızca 27 maçta gol dakikası var).
- Sınav: 45. dakikada tüm devre skorlu maçlarda; 15/30/60/75. dakikalarda yalnızca gol dakikalı maçlarda.
  Gerçek canlı gecikme ölçülmez (olay zamanları sonradan kaydedilmiş veriden gelir).

## 7. Kapsam (v2)

Hedef: tüm ülkelerin 1. ve 2. ligleri, yerel kupalar, Avrupa kupaları ve millî maçlar. Bir yarışma ancak
**ücretsiz ve otomatik kullanıma izin veren** bir kaynakta güncel fikstür + sonuç varsa ve model o yarışmada
kronolojik sınavı geçerse yayımlanır. Kapsanamayanlar sitede "Kapsam" sekmesinde gerekçesiyle listelenir.

- **Ligler** (`engine/config.py` → `LEAGUES`): Türkiye, İngiltere (1-2), Almanya (1-2), İspanya (1-2), İtalya (1-2),
  Fransa (1-2), Hollanda, Portekiz, Yunanistan, İskoçya, Çekya, İsviçre, Avusturya, Belçika. Her lig aynı motor ve
  aynı sınav/kapı protokolüyle ayrı ayrı modellenir; bir ligin hatası diğerlerini durdurmaz.
- **Kulüp kupaları** (`engine/clubs.py`): Şampiyonlar Ligi, Avrupa Ligi, Konferans Ligi (eleme turları dahil) ve
  Türkiye Kupası, FA Cup, EFL Cup, DFB-Pokal, Copa del Rey, Coppa Italia, Coupe de France, KNVB Beker, Taça de
  Portugal. Fikstür/sonuç: OpenFootball `champions-league` arşivi + Wikipedia maç kutuları.
  Model: tüm kulüp maçlarından (ligler + kupalar) çevrim içi güncellenen **ligler arası güç puanı**
  (takım puanı + lig puanı; lig puanı yalnızca ligler arası maçlarla değişir) ve bu farktan gol beklentisi
  (Poisson GLM, kupa maçları ×3 ağırlık). Takımın son 365 günde kayıtlı en az 10 maçı yoksa maç listelenir ama
  **analiz yapılmaz** ("veri yetersiz"). Son sınav (2025-07 → bugün, n=778): 1X2 log loss 0,966, kupa frekansı 1,030.
- **Millî maçlar** (`engine/intl.py`): martj42/international_results (CC0) — 1872'den bugüne sonuçlar, golcüler,
  penaltılar. Turnuva ağırlıklı Elo (DK 60, kıta şampiyonaları 50, elemeler/Uluslar Ligi 40, diğer 30, hazırlık 20)
  + gol farkı çarpanı; gol beklentisi Elo farkından. Dünya Kupası, kıta turnuvaları, elemeler, Uluslar Ligi ve
  hazırlık maçları kapsanır. Golcü beklentisi: oyuncunun son 4 yılda takım gollerindeki payı × takım gol beklentisi
  ("oynarsa" varsayımı; kadro verisi yok).
- **Kapsam dışı ligler:** OpenFootball'daki diğer ülke dosyaları (İskandinavya, Güney Amerika, Asya vb.) aylardır
  güncellenmiyor; derleme bunları tarar ve son sonuç/sıradaki fikstür tarihleriyle sitede listeler. Başka izinli
  ücretsiz kaynak bulunamadı.
- **Korner, kart, şut, isabetli şut, faul, ofsayt, kulüp oyuncu istatistikleri:** bu verileri içeren ücretsiz
  kaynaklardan football-data.co.uk otomatik kullanımı yasaklıyor; StatsBomb açık verisi yeniden dağıtımı yasaklıyor,
  kayıt istiyor ve güncel değil. İzinli güncel kaynak olmadığı için **tahmin üretilmez**; arayüz bunları
  "hesaplanmıyor" olarak açıkça gösterir.
- **Ek olaylar** (`engine/extras.py`, JS eşi `site/engine.js`): toplam gol dağılımı, fark, beraberlikte iade,
  gol yememe, gol yemeden kazanma, tek/çift, ilk golü atan, iki yarıda gol, iki yarıyı kazanma, 15 dakikalık
  dilimlerde gol ve ilk golün zamanı (dilim payları gol dakikası kayıtlı ≥300 maçtan), penaltıdan gol
  (penaltı golü payı × gol beklentisi). Penaltı olasılığı kupa sınavında sabit orandan iyi çıkmadı; arayüz bunu
  rozetle gösterir.

## 8. Dağıtım

- **Claude Artifact** (bu oturumda yayımlandı): statik anlık görüntü; Anthropic barındırır, bilgisayara
  bağlı değil. Kendiliğinden güncellenmez.
- **GitHub Pages + Actions** (`.github/workflows/update.yml`): günlük otomatik güncelleme ve yayın. Açık
  depoda ücretsizdir. Kurulum için bir GitHub hesabı ve depo gerekir (README'deki adımlar).

## 9. v3: bağımsız teknik denetim düzeltmeleri ve yeni bileşenler

**Tek olasılık sözleşmesi.** Dixon–Coles düzeltmesi artık yarı yolları üzerinde maç sonu skoruna bağlı τ ile
yeniden ağırlıklandırma olarak uygulanır (`model.joint`, `engine.js joint`). Maç sonu, ilk yarı, İY/MS, ikinci yarı,
yarı karşılaştırması ve "iki yarıda" olayları aynı ölçüden türetilir; canlı hesap aynı τ'yu kullanır. 0. dakika ve 0-0'da
canlı sonuç maç önü tahminiyle birebir aynıdır; "başka gol olmaz" = P(maç sonu = mevcut skor). ρ, tahminde
kullanılan harmanlanmış λ'larla tahmin edilir ve her maç için τ > 0 kalacak aralığa kırpılır.
Testler: `test_live_minute_zero_equals_prematch`, DC açık/kapalı Python↔JS eşdeğerliği.

**Bilgi zamanı.** Wikipedia'dan tamamlanan (tarihi yaklaşık) sonuçlar, sınavda ancak sistemin ilk gördüğü günden
(`data/state/first_seen_*.json`) ya da sezon sonundan (hangisi önceyse) sonra eğitime girer (`model.known_before`).
Eski varsayım duyarlılık sınavı olarak ayrıca raporlanır. tr1'de (test maçlarının %69'u tarihi yaklaşık) 1X2 log loss
ana sınavda 0,987, eski iyimser varsayımla 0,983: önceki rakamlar hafif iyimserdi, model yine de frekansı (1,077) geçer.

**Yeniden oynatma ve canlı.** Sınav kayıtları o haftanın yarı parametrelerini ve ρ'yu taşır; yeniden oynatma bunları
kullanır. Yarıların uzatma süresi gol dakikası bilinen maçlardan ölçülür (uzatma golü / normal sürede dakika başına gol);
90. dakikada kalan süre artık sıfır değildir. Tarihsel canlı sınav gol listesi boş (golsüz) maçları da içerir.

**Kayıt alanları.** `kickoff_utc` yalnızca gerçek saat bilindiğinde doludur; kayıt sınırı `log_guard_utc` ayrı
tutulur. `predicted_at` veri alımı ve model eğitimi bittikten sonraki zamandır. Veri imzası bütün maçların
tarih/saat/durum/skor/kaynak alanlarını, kaynak sürümünü (OpenFootball commit SHA, Wikipedia revid) ve eğitim
kesitini içerir. İleriye dönük puanlama 1X2, 1,5/2,5/3,5 Ü/A, KG ve İY sonucunu kapsar.

**Veri denetimi.** Her derlemede: aynı gün yinelenen maç satırları çıkarılır; maç sonunu aşan devre skoru kullanılmaz;
0-0 maçlar için türetilen devre skoru/boş gol listesi yalnızca sezonun diğer maçlarında kapsam ≥ %95 ise tutulur
(aksi halde yarı modeli golsüz maçlara kayardı); Wikipedia tamamlaması, iki kaynakta ortak sonuç az ve eşleme
eksiksiz değilse kabul edilmez; güncel sezonda eksik sonuç oranı ve saat bilinme oranı raporlanır. Bulgular sitede
"Kapsam ve kaynaklar → Otomatik veri denetimi" bölümündedir. Optimizasyon yakınsamazsa model yayımlanmaz.

**Kesinti.** Bir ligin kaynağı alınamazsa son sağlıklı çıktısı en çok 3 gün korunur (geçmiş fikstürler çıkarılır,
kesinti notu gösterilir); bütün yarışmalar kesintideyse derleme hata ile biter ve Pages yayımlanmaz.

**İş akışı güvenliği.** Elle tetikleme kipi seçim listesidir ve kabuğa ortam değişkeniyle geçer; izinler görev
bazındadır; dışarıdan gelen commit'lerle yarışta yeniden temellendirip 3 kez dener.

**Öğrenme (şampiyon/rakip).** Model her derlemede en yeni sonuçlarla yeniden eğitilir. Haftalık sınavda seçim
tablosundaki farklı harmanlı (α) en iyi aday, kalibrasyon döneminde aynı maçlarda şampiyonla karşılaştırılır;
ortalama ölçüt farkı < −0,005 ve haftalık blok bootstrap %90 üst sınırı < 0 ise şampiyon olur (son sınav dönemi
seçimde kullanılmaz). Değişiklikler `models/<lig>.json` içinde `history` olarak saklanır.

**Başarı karnesi.** `engine/scorecard.py`, sınav kayıtlarındaki λ/yarı/ρ değerlerinden bütün pazarları yeniden
hesaplar ve 13 tahmin türü için doğru/yanlış, başarı %, log loss (aynı türde lig frekansıyla), Brier, ECE, güven
bantları ve haftalık blok bootstrap %90 aralığı üretir; lig ve tür bazında sitede gösterilir.

**Futbol Veri Motoru** (`veri_motoru/`). İzinli kaynaklara sınırlı, anahtarsız HTTP erişimi ve ayrıştırıcılar.
Ana motorda kullanım: OpenLigaDB'den (ODbL 1.0, atıf: openligadb.de) Bundesliga ve 2. Bundesliga güncel sezon kesin
başlama saatleri ve sonuç çapraz kontrolü (skor bu kaynaktan eğitime yazılmaz). İlk derlemede 189 saat eklendi,
OpenFootball'daki 24 hatalı 2. Bundesliga saati düzeltildi, 234 sonuçta uyuşmazlık yok. Kadın millî maçları
(martj42/womens-international-results, Unlicense) ayrı yarışma olarak eklendi.

**Kupon oluşturucu** (`site/kupon/`). Site verisinden (`fixtures.json` + yarışma dosyaları) beslenir; örnek veri
kaldırıldı. İzinli oran kaynağı olmadığı için gerçek bahis oranı gösterilmez; kuponun model olasılığı (ayrı maçlar
bağımsız kabul edilerek çarpım) ve adil oranı gösterilir. Yüksek olasılık kuponu %60–90 aralığından seçer (%90 üstü
olaylar kupona bilgi katmaz).

**Oran örüntüsü analizi** (`site/oran/`). Ana motordan bağımsız; kullanıcının kendi CSV dosyası tarayıcıda işlenir.
Marjı ayıklanmış piyasa olasılığı, açılış→kapanış hareketi, favori/beraberlik/2,5 Ü/A bantları ve olasılık
kombinasyonları için gerçekleşme sıklığı, Wilson aralığı, varsayımsal getiri; geçerlilik kronolojik keşif (%70) /
doğrulama (%30) ayrımı ve Benjamini–Hochberg (q = 0,10) ile sınanır. Sentetik testlerde yerleştirilmiş örüntüyü
bulur ve adil oranlı rastgele veride sahte örüntü üretmez. Gerçek oran verisiyle sınanamamıştır: izinli otomatik
oran kaynağı yoktur.

**Yapılamayanlar.** Kadro, sakatlık, ceza, haber, korner, kart, şut, faul, ofsayt, xG, taktik ve oran verisi için
izinli, ücretsiz ve güncel kaynak bulunamadı; bu nedenle bu veriler modele girmez ve kadro açıklandığında tahmin
güncelleme yapılamaz. Canlı bahis ve otomatik canlı veri kapsam dışıdır.

## 10. v4: odaklı kapsam, korner/kart/penaltı/duran top

**Kapsam.** Dünyanın en önemli 15 ligi, her ülkeden yalnızca en üst lig: İngiltere, İspanya, İtalya, Almanya, Fransa,
Portekiz, Hollanda, Belçika, Türkiye, Çekya, Yunanistan, İsviçre, Avusturya, İskoçya ve Brezilya. Ölçüt: UEFA ülke
sıralamasının üst sıraları içinden güncel izinli verisi olanlar ve Avrupa dışından en güçlü lig. İkinci ligler
kaldırıldı. Kupalar (bu ülkelerin yerel kupaları), UEFA kupaları, UEFA Süper Kupa, FIFA Kıtalararası Kupa, Copa
Libertadores, Copa Sudamericana, AFC Şampiyonlar Ligi Elit, CAF Şampiyonlar Ligi, CONCACAF Şampiyonlar Kupası, Dünya
Kupası, Uluslar Ligi ve bütün millî maçlar korunur. Brezilya takvim yılı sezonuyla oynar (dosya "2026" → iç anahtar
"2026-27"). Yayında olmayan ligin (veri eski / sınav yetersiz) maçları listelenir, tahmin yerine veri durumu gösterilir;
sınavı geçemeyen ligde veri değiştikçe sınav haftayı beklemeden yinelenir.

**Kaynak değerlendirmesi (10 Aralık 2026).**
| Kaynak | Koşul | Karar |
|---|---|---|
| 11footy (fm-devlab/11footy-dataset) | CC BY-NC 4.0; 5 büyük lig + UEFA kupaları; korner, kart, penaltı, şut durumu, xG, kadro; sürümler birkaç haftada bir | **Kullanıldı**: korner/kart/penaltı/duran top |
| Football Charts (Zenodo 23348754) | CC BY 4.0; tamamlanmış sezonlar, sezon sonunda yenilenir; korner/kart yok | Kullanılmadı: mevcut kaynakların üstüne güncel veri katmıyor |
| Football Charts oran arşivi | Ücretli (tek seferlik €199) | Kullanılmadı (bütçe sıfır) |
| OpenFootballBase-Data | CC BY-SA 4.0; günlük; kadro, sonuç, hakem | Kullanılmadı: güncel sezon sonuçları bizim kaynaklarımızla aynı (OpenFootball + Wikipedia), maç başına korner/kart yok |
| StatsBomb açık veri | Lisans belgesi (PDF) doğrulanamadı; güncel sezon yok | Kullanılmadı |
| American Soccer Analysis | Yalnız Kuzey Amerika ligleri; koşullar okunamadı | Kapsam dışı |
| football-data.co.uk | Koşullar otomatik/bot kullanımını dışlıyor (bkz. §2); sayfalar bu kez 429 döndü | Kullanılmadı |
| TFF PFDK kararları | Kişisel ve ticari olmayan kullanım, kaynak gösterilerek; otomatik erişim izni belirtilmemiş; serbest metin | Kullanılmadı: güvenilir yapılandırılmış ceza listesi çıkarılamıyor |
| BBC / Guardian RSS | Bu ortamdan erişilemedi, koşullar doğrulanamadı | Kullanılmadı |

**Olay modeli** (`engine/events.py`). Her yarışmada takımın lehine/aleyhine korner, sarı kart, kırmızı kart, penaltı
(şut kaydındaki penaltı) ve duran top xG'si; saha ortalamasına oranla, ~170 gün yarı ömürlü ağırlıkla, lig ortalamasına
büzülerek (seyrek olaylarda güçlü büzme). Sayılar negatif binom (aşırı yayılım veriden), seyrek olaylar Poisson.
Sınav: 2025-07-01'den bugüne, her ay başında yalnızca önceki maçlarla yeniden kurulan ileri yürüyen sınav; sızıntı
kontrolü (eğitimdeki son maç < tahmin edilen maç) her derlemede doğrulanır. Bir kategori yalnızca son sınavda
yarışma frekansından iyi log loss verirse model olasılığı gösterilir; geçemezse son 365 günün yarışma ortalaması
"lig ortalaması" etiketiyle gösterilir ve kupona girmez.

**Kupon.** Gerçek oran otomatik alınamadığı için (izinli ücretsiz kaynak yok) kullanıcı bahis sitesinde gördüğü
oranı seçime elle girer. Model olasılığı/adil oran ile gerçek oran ve beklenen değer ayrı satırlarda gösterilir;
girilen oran yalnızca tarayıcıda kalır. Kupon pazarları odak kategorilerle sınırlandı.

**Güncelleme sıklığı.** Günlük derlemeye ek olarak her gün 13:10 ve 18:10 (TR) ve maç günleri gece derleme çalışır;
başlama saati değişiklikleri ve yeni sonuçlar maç öncesinde tahmine yansır.

**Yapılamayanlar.** Kadro, sakatlık, ceza ve haber için maç öncesi güncel, otomatik kullanıma izinli ücretsiz kaynak
yok (11footy'nin eksik oyuncu kayıtları kadrodan çıkarım ve haftalarca geriden geliyor). Gerçek güncel ve geçmiş bahis
oranları için izinli ücretsiz kaynak yok; oran örüntüsü motoru kullanıcının kendi CSV dosyasıyla çalışmaya devam eder ve
gerçek oran verisiyle sınanamamıştır. Korner/kart verisi yalnızca 5 büyük lig ve UEFA kupaları için var.

## 11. v5: seyrek olaylar, ileriye dönük karne, gizli yayın (10 Aralık 2026)

**Kırmızı kart, penaltı, duran top golü.** Eski yöntem (olay sayısının ağırlıklı ortalaması × takım çarpanı) çoğu
yarışmada lig frekansını geçemiyordu; ağırlıklı ortalama bile frekanstan kötüydü (az olay, gürültülü). Yeni yöntem:
son 2 yılda olayın görüldüğü maç oranı (ağırlıksız) → Poisson yoğunluğu, üstüne takım eğilimi bol örnekli bir
göstergeden ve karekökle sönümlenerek: kırmızı ← sarı kart eğilimi, penaltı ← ceza sahası içinden şut eğilimi,
duran top golü ← duran top xG'si. Denenen seçenekler (tam/karekök çarpan, ağırlıklı/ağırlıksız ortalama) aynı ileri
yürüyen sınavla karşılaştırıldı. Sınavı geçen yarışma sayısı: kırmızı 2→6, penaltı 1→2, duran top golü 1→2 (8 yarışma;
duran top golünde 5). Geçemeyenlerde lig ortalaması gösterilmeye devam eder.

**Diğer liglerde korner/kart.** OpenFootballBase kart kayıtları Türkiye/Portekiz/Hollanda/Belçika/Avusturya'da
sezonda 2–60 maçla sınırlı, İskoçya/Yunanistan/İsviçre/Çekya/Brezilya'da yok; korner yok. Kullanılamaz.
**Hakem.** Aynı kaynakta hakem yalnızca oynanmış maçlarda (bu sezon ligin ~%10–35'i); maç öncesi atama yok.

**İleriye dönük karne.** Korner/kart/kırmızı/penaltı/duran top tahminleri de (yalnızca sınavı geçen model
olasılıkları) başlama saatinden önce kayda yazılır; 11footy'de maç sonuçlanınca (aynı takımlar, ±1 gün) karşılaştırılır.
Bütün yarışmaların birleşik ileriye dönük karnesi Doğrulama sayfasının başında.

**Gizli yayın.** GitHub'ın ücretsiz planında özel depodan Pages yayımlanamaz. Çözüm: kod ve veriler özel depoda; site
her derlemede `engine/protect.py` ile şifrelenip ayrı, herkese açık bir yayın deposuna tek commit olarak gönderilir.
Her dosya AES-256-GCM ile şifrelenir, dosya adları anahtarlı HMAC'tir; anahtar şifreden PBKDF2-SHA256 (600 000 tur)
ile türetilir. Tarayıcıda giriş sayfası anahtarı türetir, hizmet çalışanı (`sw.js`) her isteği çözerek sunar.
Sunucuda düz metin olarak yalnızca giriş sayfası ve hizmet çalışanı kodu durur. Tuz (`site_salt.txt`) gizli değildir.
Özel depoda Actions ayda 2000 dakika ücretsizdir; mevcut takvimle tahmini kullanım ~900–1100 dakika (normal derleme
~8 dk, haftalık sınav ~20 dk). Kota aşılırsa ödeme yöntemi tanımlı olmadığından ücret çıkmaz, ay sonuna kadar
otomatik güncelleme durur.

## 12. v6: maç dosyası (12 Aralık 2026)

Her maç için iki takımın bütün kulvarlardaki (lig + kupalar + kıta kupaları) son 20 maçı, son 10 maç özeti (G/B/M,
gol ortalaması, 2,5 üst, karşılıklı gol, gol yemediği/atamadığı), iç saha/deplasman formu, seri, aralarındaki son 10
maç, puan tablosu konumu ve hedef farkları (lider, ilk 4, son 3), dinlenme günü, son 14 günde maç sayısı ve sonraki maç.
Kaynak: zaten kullanılan güncel sonuç verisi; yalnızca maç tarihinden önceki sonuçlar (`engine/dossier.py`).
5 büyük lig ve UEFA kupalarında ek olarak 11footy'den (veri tarihiyle): maç başı xG/şut/isabetli şut, son diziliş,
son 5 lig maçında en sık başlayanlar, sezonun golcüleri. Yaklaşık bir ay geriden gelir; açıklanmış kadro değildir.

**Modele eklenmeyenler (sınandı).** Dinlenme farkı ve 14 günlük maç yoğunluğu, 15 ligin son sınav dönemindeki 5452
maçta Poisson yoğunluk düzeltmesi olarak denendi: dönemin ilk yarısında öğrenilip ikinci yarısında sınandığında
log loss 0,99592 → 0,99605, ters yönde 0,98757 → 0,98811 (kötüleşme). Bu yüzden yalnızca bilgi olarak gösterilir.
Motivasyon (tablo hedefi) sezon ortasında anlamlı sınanamaz; bilgi olarak gösterilir.

**Kaynak kontrolleri.** OpenFootballBase'de bu sezonun ilk 11 kaydı yok (yalnızca 2025/26); hakem yalnızca oynanmış
maçlarda. 11footy'nin şimdiye kadar tek sürümü var (2026-11-10); sakatlık kayıtları kadrodan çıkarım ("inferred"),
sarı kart cezaları veri tarihinden sonra büyük olasılıkla çekildiği için gösterilmez. Gelecek maçların hakemi yok.
