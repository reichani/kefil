# Öğrenme döngüsü: sayılan hatadan davranışı değişen ajana

English: [LEARNING-LOOP.md](LEARNING-LOOP.md)

**Durum: önerilen tasarım, 22 Aralık 2026 (takip dışı iş ve PR dışı iş birimleri bölümleri aynı gün eklendi). Buradaki hiçbir şey Kefil'in hesapladığını değiştirmez.** Motor, toplayıcı, 30 PR alt sınırı, derece aralıkları ve yayımlanmış her sayı olduğu gibi kalır ([RISK-ENGINE.md](RISK-ENGINE.md)). Kod eklenmez. Kefil'in davranışını değiştirecek her parça, [Aksiyonlar](#aksiyonlar-ve-sahipleri) bölümünde sayıldığı gibi kendi PR'ını gerektirir. Döngünün başlatılıp başlatılmayacağına bakımcı karar verir.

## Neden

Kefil ölçer. Kaçan bir hata ajanın kanalında sayılır ve PD'sini yükseltir ([RISK-ENGINE.md](RISK-ENGINE.md#channel-layer)), ama Kefil'de ajanın aynı hatayı tekrar yapma olasılığını düşüren bir adım yoktur. Ölçmek ile iyileştirmek ayrı işlerdir ve ikisini karıştırmak ölçümü bozar: hatayı sayan adım ajanı da değiştirirse, sayı artık ajanın kendi başına nasıl davrandığını söylemez.

Bankalarda operasyonel risk yönetimi bu ikisini dört adımlı bir döngüde ayrı tutar: kayıp olayı kaydedilir, kök nedeni kodlanır, bir kontrol ya da süreç değiştirilir, sonra değişikliğin işe yarayıp yaramadığı sınanır. #54'te önerilen [olay kaydı](https://github.com/reichani/kefil/pull/54) (oradaki `docs/INCIDENTS.md`) bu uygulamanın ilk yarısını dış olaylar için zaten kullanıyor. Bu not döngünün tamamını kurumun kendi ajanları için öneriyor. Benzetme yalnız yapı içindir.

## Döngü

| Adım | Ne olur | Kim | Dereceyi değiştirir mi? |
|---|---|---|---|
| 1. Kayıt | Bir birim #49'daki [VERIFIED-DEFAULT.md](https://github.com/reichani/kefil/pull/49) tanımına göre doğrulanmış temerrüt olur ve bir kişi bunu onaylar | Onaylayan kişi (2. adıma bakın) | Yalnız bugünkü gibi: tanım benimsenince kaçak sayısı üzerinden |
| 2. Kök neden kodu | Onaylayan kişi aşağıdaki listeden tek bir kök neden kodu verir | Aynı kişi | Hayır |
| 3. Ders | Eşik aşılınca bir ders yazılır ve incelenen bir PR ile ajanın talimat dosyasına eklenir | Taslağı herkes yazabilir; ajanın sahibi onaylar | Hayır |
| 4. Etki | Ders tarihinden sonraki birimler ayrı izlenir; aynı kök nedenli hata oranı önce ve sonra karşılaştırılır | Analiz: Claude; okuma: sahip | Hayır; derecenin yanında raporlanır |

2-4. adımlar motorun yanında çalışır ve `evaluate_pr`'a hiçbir girdi vermez.

## 1. adım: döngüye hangi olaylar girer

- **Bir kişinin onayladığı doğrulanmış temerrütler.** #49 etiketlerinin model denetimi ([#50](https://github.com/reichani/kefil/pull/50)), ikinci repodaki 14 olası vakadan 5'inin kusur gibi görünmediğini (sürüm artırımı, sonraki bir karara uyarlanan test, birleştirmeyle taşınan satırlar), 3 belirsiz vakanın ise gerçek kusur gibi göründüğünü buldu. Böyle bir etiketten yazılan ders ajana yanlış şeyi öğretir. Bu yüzden bir vaka döngüye ancak doğrulanmış temerrütleri onaylayan kişi kabul ettikten sonra girer: açık veride bağımsız etiketçi, pilotun özel verisinde pilotun gözden geçireni ve %20 bağımsız yeniden kontrol; 21 Aralık 2026'da karara bağlandığı gibi ([#52](https://github.com/reichani/kefil/pull/52), oradaki `docs/PROVISIONAL-TIER.md`). Olası bir vaka, o kişi onu yükseltirse girer.
- **Ramak kalalar, isteğe bağlı.** Birleşmeden kapanan bir PR (`caught`) incelemede durdurulmuş bir kusurdur. Aynı şekilde kodlanabilir ve ayrı raporlanır. Bu öneride ramak kalalar tek başına ders tetiklemez (açık soru 3).
- **Girmez**: yalnız geniş vekil, başka kanıtla desteklenmeyen `Neden:` satırı ve bir model gözden geçirenin verdiği hiçbir etiket.

## 2. adım: kök neden kodları (önerilen liste)

Her vakaya tek kod: ortadan kalksaydı kusuru büyük olasılıkla önleyecek olan neden. İkisi uyarsa, ajanın işinde önce geleni seçilir (talebi yanlış anlamak, bunu gösterecek eksik testten önce gelir).

| Kod | Ad | Anlamı | Tipik kanıt |
|---|---|---|---|
| RC1 | Talebi yanlış anlama | Ajan istenenden başka bir şey yaptı | Issue ya da talep metni birleşenden farklı |
| RC2 | Eksik bağlam | Hatayı önleyecek bilgi (bir karar, bir kural, ilgili bir dosya) vardı ve kullanılmadı | Değişikliğin çeliştiği bir karar kaydı, önceki PR ya da yorum |
| RC3 | Yanlış hedef | Doğru değişiklik yanlış yerde: yanlış dosya, fonksiyon, dal ya da veri seti | Düzeltme değişikliği başka yere taşıyor ya da orada tekrarlıyor |
| RC4 | Test boşluğu | Değişen davranışı kapsayan test yoktu, ya da kod yerine test geçsin diye değiştirildi | Test dosyası olmadan kod değişti ([EAD cezası](RISK-ENGINE.md#pull-request-layer)); düzeltme eksik testi ekliyor |
| RC5 | Kontrol atlandı | Kırmızı verecek bir test, derleme ya da kontrol çalıştırılmadı ya da hatası göz ardı edildi | Birleşen PR'da kırmızı kontrol; düzeltme onu yeşile çeviriyor |
| RC6 | Sınır aşımı | Ajan haritadaki alanının ya da yetkisinin dışında bir şeyi değiştirdi | [AGENT-MAP.md](AGENT-MAP.md)'deki alanın dışındaki yollar; R3 ya da R4 yolları |
| RC7 | Etkileşim | Tek başına doğruydu, eşzamanlı bir değişiklik ya da birleştirme bozdu | #50 denetim boşluğu 5: başka bir dalın birleştirilmesiyle taşınan satırlar |
| RC8 | Bağımlılık ya da ortam | Bir sürüm, platform ya da servis varsayılandan farklı davrandı | Düzeltme yalnız sürüm sabitliyor ya da yapılandırma değiştiriyor |
| RC9 | İçerik ya da veri | Kod değil; yanlış bilgi, metin ya da veri | Düzeltme yalnız içerik ya da veri dosyalarını değiştiriyor |
| RH | Talimat | Ajan, bir kişinin kendisi yanlış olan ya da sonradan geri alınan talimatına uydu | Düzeltmenin düzelttiği şey ajanın işi değil, talep |
| RU | Bilinmiyor | Kanıt bir neden göstermiyor | `Neden: bilinmiyor` gibi, nelere bakıldığıyla birlikte kaydedilir |

Dürüstlük açısından en önemlisi RH: temerrüt bugün yine kanalda sayılır, ama ders ajanın talimatına değil, talebi yazan kişilere gider. RH kodlu bir vakanın ajanın aleyhine sayılıp sayılmaması temerrüt tanımının ayrı bir sorusudur (açık soru 5).

Düzeltme PR'ı bugünkü `Detected-by:` satırı gibi ([AGENT-INSTRUCTIONS.tr.md](AGENT-INSTRUCTIONS.tr.md)) `Root-cause: RC4` satırıyla bir kod önerebilir: yalnız belgelenir, Kefil okumaz. Önerilen kod ancak onaylayan kişi kabul ederse sayılır, çünkü kendi kusurunu kodlayan bir ajanın hafif bir kod seçmek için nedeni vardır.

## 3. adım: dersler

**Tetik (hipotez, ilk vakalarla ayarlanacak).** Bir ajan kanalı için şunlardan biri olursa ders taslağı yazılır:

- [COLLECTOR.md](COLLECTOR.md)'deki 90 günlük geriye bakış penceresinde (derecenin kullandığı pencere) aynı kök neden koduyla onaylanmış iki kusur, ya da
- R3 veya R4 yoluna dokunan ya da RC6 kodlanan onaylanmış tek bir kusur.

**Biçim.** Ders, hatanın anlatımı değil; kısa, somut ve denetlenebilir bir talimattır. Örnek (açıklama amaçlı, gerçek bir vakadan alınmadı): "Okuma ekranını değiştirmeden önce okuma test takımını çalıştır ve sonucunu PR'a ekle." Her dersin bir kimliği (`LSN-NNNN`, tekrar kullanılmaz), tarihi, kök neden kodu, dayandığı onaylı vakalar ([DATA-BOUNDARY.md](DATA-BOUNDARY.md) gereği yalnız vaka kimlikleri), eklendiği talimat dosyası ve satırı, bir de gözden geçirme tarihi olur.

**Nereye yazılır.** Ajanın okuduğu dosyaya ([AGENT-INSTRUCTIONS.tr.md](AGENT-INSTRUCTIONS.tr.md)'deki gibi `CLAUDE.md`, `AGENTS.md` ya da benzeri) ve olay kaydının yanına bir ders kaydına. Geçmiş kayıtta durur; talimat dosyasında yalnız yürürlükteki dersler kalır.

**Kim onaylar.** Taslağı herkes yazabilir, hatayı yapan ajan da. Ajanın sahibi (ajan haritasındaki `owners` alanında yazan kefili) birleştirerek onaylar. Onaylayan, dersin konusu olan ajan olamaz. Geri çekilen ders bitiş tarihiyle kayıtta kalır.

**Ajana ne verilir, ne verilmez.** Ajana ders verilir. Bu döngünün ölçüm kuralları verilmez: hangi kök nedenlerin izlendiği, tetik, değerlendirme penceresi ya da kendi önce-sonra sayıları. Nedeni aşağıdaki üçüncü risk. Bunun bir sınırı var ve açıkça yazılmalı: bu repoda [CLAUDE.md](../CLAUDE.md) ajana PR'larının ölçüldüğünü ve hangi satırların sayıldığını zaten söylüyor. Bu gizlenemez, gizlenmesi de gerekmez; talimat dosyasının dışında kalan, puanlamanın ayrıntısıdır.

## 4. adım: ders işe yaradı mı?

Her ders için, gözden geçirme tarihinde:

- **Önce**: dersin kök neden koduyla onaylanmış kusurların, ders tarihinden önceki 90 günde kanalda birleşen birim başına oranı.
- **Sonra**: aynısı, ders tarihinden sonra birleşen birimler için; yalnız olgunlaşınca sayılır (#49'daki gibi birleşmeden 30 gün sonra).
- İkisi de motorun yöntemi olan Jeffreys sonsal dağılımıyla. Rapor iki oranı, %95 üst sınırlarını ve sayıları gösterir.
- **Karşılaştırma kodları**: kanalın diğer bütün kök neden kodları için aynı önce-sonra. Her kod düşüyorsa değişen ders değildir (model yükseltmesi, yeni bir kural ya da azalan iş aynı etkiyi yapar).

**Ne iddia edilebilir.** Kusurlar seyrek: ikinci repoda 238 olgun birimde 2 doğrulanmış temerrüt (#49). Tek bir kod üzerinde önce-sonra testi neredeyse hiçbir zaman anlamlılığa ulaşmaz; bu yüzden döngü tek bir kanaldan bir dersin "işe yaradığını" iddia etmez. Sayıları raporlar, ders sonrasında 30 olgun birimin ya da 60 günün altında "yetersiz" der ve herhangi bir iddiadan önce aynı kodlu dersleri kanallar ve pilotlar arasında birleştirir. İki yanlılık dersin lehine çalışır ve her raporda adıyla yazılır:

- **Ortalamaya dönüş.** Ders bir kusur kümesinin hemen ardından yazılır; bir sonraki dönem hiçbir şey değişmese de daha iyi görünür. Ana savunma karşılaştırma kodları ve dersler arası birleştirmedir; tek bir ağır vakadan sonra yazılan ders bundan daha az etkilenir.
- **Kural kayması.** Neden satırları bakımcının repolarında ancak Aralık 2026'da yaygınlaştı (#49). Kusurların kaydedilme biçimindeki değişiklik ajandaki bir değişiklik değildir.

## Dereceye etkisi

Öğrenme geçmişi silmez. Kredi sicili kapanmış bir temerrüdü görünür tutar; ders hiçbir temerrüdü kaldırmaz, indirmez ya da yeniden ağırlıklandırmaz. Eski temerrütler dereceden yalnız bugünkü yolla çıkar: 90 günlük geriye bakış penceresinin dışına düştüklerinde ([COLLECTOR.md](COLLECTOR.md)). Bir dersten sonra derece ancak yeni dönemde daha az kusur olduğu için, öncekiyle aynı biçimde ölçülerek yükselebilir. Ders sonrası oran, [#38](https://github.com/reichani/kefil/pull/38)'deki erken sinyal gibi bilgi amaçlı bir satır olarak gösterilebilir; hiçbir zaman `evaluate_pr`'a girdi olmaz.

## Üç risk

1. **Sicili yeniden yazan öğrenme.** Yukarıda ele alındı: af yok, yeniden ağırlıklandırma yok, yalnız yeni kanıt.
2. **İşi değil ölçümü öğrenen ajan (Goodhart).** Neyin sayıldığını bilen bir ajan riskli değişiklikleri küçük PR'lara bölebilir, bir düzeltmeye "devam işi" diyerek `Neden:` satırı yazmayabilir ([AGENT-INSTRUCTIONS.tr.md](AGENT-INSTRUCTIONS.tr.md) devam işlerine satır yazılmamasını söylüyor), `Neden: bilinmiyor` yazabilir ya da en ağır yollardan kaçınabilir. Savunmalar: #49'daki doğrulanmış tanım yalnız beyanlara dayanmaz (V1 geri almaları GitHub kaydeder; V4 beyan olmadan satır izler); ajana puanlama ayrıntısı verilmez; ders raporu her dersten önce ve sonra kanalda dört sinyali izler: PR büyüklüğü, neden satırı olmayan düzeltmelerin payı, `Neden: bilinmiyor` payı ve R2-R4 yollarındaki işin payı. Bunlardan birinde keskin bir hareket dersin sonucunun yanında raporlanır. Bunlar sonraki bir PR için önerilen rapor satırlarıdır, motor girdisi değil.
3. **Ocak testini bozmak.** Sonraki bölüm.

## Ocak 2027 testiyle sınır

[#52](https://github.com/reichani/kefil/pull/52)'deki geçici derece testi önceden kaydedilmiştir ve #52 birleşince dondurulur; sonradan yapılan her değişiklik raporlanan bir sapmadır. Bu döngü ona dokunmamalı. Sınır:

- **E1 yapısı gereği güvende.** Geçmişe ait açık veri olan AIDev üzerinde çalışır. Hiçbir ders onu değiştiremez.
- **E2, AIDev'den (1. katman) ve oluştuğunda onay veren pilotların havuzundan (2. katman) onaylanmış doğrulanmış temerrütleri sayar** (#52'deki `docs/PROVISIONAL-TIER.md`). Test sırasında bir pilotun ajanına verilen ders, tasarım dondurulduktan sonra E2'nin saydığı sonuçları değiştirir. Bu yüzden E2 bitene kadar (20 doğrulanmış temerrüt ya da 30 Nisan 2027, hangisi önce gelirse) kanalı E2'yi besleyen hiçbir ajana ders verilmez.
- **Döngü yalnız test kohortunun dışındaki kanallarda başlar**: bakımcının E2 veri katmanları arasında sayılmayan kendi repoları (#52 onları yalnız bütün doğrulama kurallarının uygulanabildiği yer olarak anıyor). Her dersin tarihi, etkisi ölçülmeden önce kayda yazılır; bu repolardan biri ileride havuza katılırsa ders sonrası birimleri ayırt edilip ayrı raporlanabilir.
- **Test içinde AIDev vakalarına kök neden kodlaması yapılmaz.** E2 olaylarını onaylayan etiketçi geçici dereceyi görmemeli; aynı vakaların kök neden kodlaması testten sonra ya da başka biri tarafından yapılır, böylece onaylayan kişinin dikkati tek soruda kalır.

## Kefil'in göremediği ajan işi

Bir döngü yalnız kaydedilen hatalardan öğrenebilir ve bir derece ancak arkasındaki iş kadar eksiksizdir. Bazı ajan işleri hiçbir zaman birim olmaz; ne atanmış ne atanmamış sayılır, yalnızca yoktur. Kredi riskindeki bilanço dışı riske benzer: risk taşır ama derecede görünmez. İki parçası var ve bugün yalnız ilki ölçülebilir; 3. parça ikincinin bir kısmının nasıl ölçülebileceğini öneriyor.

### 1. Varsayılan dala PR olmadan gelen commit'ler

Bugün [veri yeterliliği](RISK-ENGINE.md#data-sufficiency) içindeki atama kontrolü, yazarı bilinen ya da bilinmeyen kapanmış PR'ları sayar ([COLLECTOR.md](COLLECTOR.md), [AGENT-MAP.md](AGENT-MAP.md#attribution-order)). Varsayılan dala doğrudan itilen bir commit PR değildir, bu yüzden iki sayıda da yer almaz; taşıdığı bir kusur sonradan kimseye bağlanmadan düzeltilebilir.

**Önerilen ölçü: PR kapsaması.** Ölçülen pencerede varsayılan daldaki ilk ebeveyn (first-parent) commit'lerden GitHub'ın birleşmiş bir PR'a bağladıklarının payı (`GET /repos/{owner}/{repo}/commits/{sha}/pulls`). Reponun ilk commit'i dışarıda bırakılır, çünkü ondan önce PR olamaz. Bir PR'ın merge, squash ya da rebase ile birleşmesi ona bağlı bir ilk ebeveyn commit üretir; doğrudan itme üretmez.

**Önerilen kural (hipotez).** Kapsama diğer veri yeterliliği ölçüleri gibi denetlenir: %95 başlangıç eşiğinin altında repodaki hiçbir kanal derecelendirilmez, rapor kapsanmayan commit'leri sayıları, değişen satırları ve commit'i yapanın bot hesabı olup olmadığıyla "takip dışı iş" olarak gösterir. %95 veriden türetilmiş değil, başlangıç değeridir: tek bir doğrudan itme büyük bir değişiklik taşıyabilir, bu yüzden çıta atamadaki %80'den yüksek tutuldu. İlk iki pilottan sonra diğer eşiklerle birlikte ayarlanır. Çıktıya yalnız sayılar ve bot olup olmadığı girer, toplayıcının PR yazarları için bugün yaptığı gibi ([DATA-BOUNDARY.md](DATA-BOUNDARY.md)); commit yazarının adı kişisel veridir ([#47](https://github.com/reichani/kefil/pull/47), oradaki `docs/PRIVACY.md`).

**Bu repoda ölçüldü, 22 Aralık 2026 (yalnız okuma).** Varsayılan dalda 41 ilk ebeveyn commit var. 40'ı birleşmiş bir PR'a bağlı; bağlı olmayan tek commit 6 Aralık'taki ilk commit. İlk commit hariç kapsama: 40'ta 40. Nedeni reponun ayarlarında görünüyor: varsayılan dalda bir kural seti (`main-protection`, 6 Aralık 2026'dan beri etkin, son değişiklik 19 Aralık) PR ve üç test işinin geçmesini zorunlu tutuyor, zorla itmeyi ve dal silmeyi engelliyor, atlama yetkisi olan kimse yok (GitHub API'si üzerinden okundu). Bu, başka repolar hakkında bir şey söylemez.

**Önce önleme, ölçüm yine gerekli.** Varsayılan dalda PR zorunlu tutan bir kural, yukarıdaki gibi, bu boşluğu kaynağında kapatır. GitHub dal korumasını açık (public) repolarda her planda sunuyor; özel repolarda hesabın planına bağlı, bu yüzden her pilotun planı ve ayarları varsayılmaz, okunur. Ölçüm yine gerekir, çünkü korumanın atlama yetkilileri olabilir, kapatılabilir ve tek başına yayına çıkan ikinci bir dalı (örneğin bir sürüm dalı) kapsamaz. Bu yüzden rapor varsayılan dalın korunup korunmadığını da gösterir (`GET /repos/{owner}/{repo}/branches/{branch}` yanıtındaki `protected` alanı, yönetici yetkisi olmadan okunur) ve kurumun yayına çıktığını söylediği diğer dalları listeler.

**Bunun yakalamadığı.** Zorla itmeyle yeniden yazılan geçmiş, Kefil okumadan commit'leri siler (yukarıdaki kural seti burada bunu engelliyor). İlgisiz bir PR'ın içine sıkıştırılan iş kapsanmış görünür ama o PR'ın ajanına yazılır.

### 2. Reponun dışındaki ajan işi

E-posta gönderen, API çağıran, veri tabanını değiştiren, bulut ayarlarını ya da kendi çalışma zamanı yapılandırmasını değiştiren ajanlar commit bırakmaz. Kefil yalnız repo geçmişini okur; bu iş **kapsam dışıdır** ve sınır tahmin edilmez, açıkça yazılır. #54'teki [INC-0001](https://github.com/reichani/kefil/pull/54) bir örnek: güvenlik önlemi bir kişinin çalışma zamanı yapılandırmasıyla atlandı ve Kefil "hiçbir şey görmezdi".

İki öneri, ölçüyormuş gibi yapmadan sınırı dürüst tutar:

- **Ajan haritasında beyan edilen alan.** Ajanın harita kaydı nerede çalıştığını söyleyebilir: `repository`, `outside` ya da ikisi. Haftalık rapor `outside` alanı olan her ajan için, derecesinin yanında, işinin bir kısmının ölçülmediğini açıkça yazar. Bu AGENT-MAP.md'yi ve harita şemasını değiştirir, kendi PR'ını gerektirir.
- **Dışarıdaki kusurlar dereceye değil öğrenme döngüsüne girer.** Bir kişi dış işten gelen bir kusuru iç kayıp olayı olarak kaydedebilir, kök nedenini kodlayıp 2. ve 3. adımlardaki gibi ders yazabilir. PD'ye hiçbir zaman eklenmez, çünkü o işin sorunsuz giden kısmı için karşılaştırılabilir bir sayım yoktur. Aşağıdaki 3. parça, bu işin bir kısmı için o sayımın nasıl kurulabileceğini öneriyor.

### 3. PR dışı iş birimleri (öneri)

Bu parça, PR açmadan çalışan şirket içi ajanlar (müşteri destek, satış operasyonu, finans arka ofisi) için bir hipotezdir. 2. parçadaki sınırı yalnız iz bırakan iş için daraltır; iz bırakmayan iş kapsam dışında kalır.

**Birim.** Ajanın kendi dışındaki bir şeyi değiştirdiği her adım bir birimdir: gönderilen e-posta, değişen kayıt, kapanan talep, verilen onay. Yalnız okuyan adım birim değildir.

**Defter.** Her birim dört alanla bir işlem defterine yazılır: hangi ajan, kimin sorumluluğunda ([AGENT-MAP.md](AGENT-MAP.md)'deki `owners` alanındaki kefili), ne zaman ve adım geri alınabilir mi. Birimin bir kimliği de olur; sonraki bir birim düzelttiği birimi adıyla gösterebilir. Bu, bu ortamdaki `Neden: #123` satırıdır.

**Aynı iki ölçü, taşınmış hâliyle.**

| Bugün PR'lar ([RISK-ENGINE.md](RISK-ENGINE.md#channel-layer)) | PR dışı birimler |
|---|---|
| Kapanan PR | Ajanın önerdiği ya da yaptığı birim |
| Yakalanan: birleşmeden kapanan | Bir kişi ajanın önerisini etkili olmadan önce reddetti ya da değiştirdi. Yalnız süreçte onay adımı varsa ölçülebilir |
| Birleşen | Birim etkili oldu |
| Kaçan: sonraki bir düzeltme onu adıyla gösteriyor | Birim sonradan düzeltildi: kayıt geri alındı, talep yeniden açıldı, düzeltme e-postası gönderildi; pencere içinde asıl birime bağlandı |
| Ciddiyet için R1-R4 yol sınıfları | Geri alınabilirlik ve muhataptan gelen bir ciddiyet sınıfı (örneğin geri alınabilen bir iç kayıt, müşteriye gitmiş bir e-postadan düşük). Henüz tasarlanmadı |

Sayılar motorun Jeffreys yöntemiyle kendi kanal türünü oluşturur. Bir ajanın PR sayılarına hiçbir zaman eklenmez, çünkü birimlerin büyüklüğü ve kusurların ortaya çıkış biçimi farklıdır. 30 alt sınırının ve veri yeterliliği eşiklerinin buraya taşınıp taşınmayacağı açık bir sorudur.

**Kaynaklar.** Ajan çerçevesinin araç çağrısı kayıtları (yazan her çağrı) ve talep ya da CRM sisteminin değişiklik geçmişi veya denetim izi. Çıkarım kurumun içinde çalışır. [DATA-BOUNDARY.md](DATA-BOUNDARY.md) aynen geçerlidir: deftere ve kurumun dışına yalnız sayılar, ajanın adı ve tarihler girer; içerik, müşteri verisi ve kişi adı girmez.

**Zor kısım bağlantı.** PR'da `Neden:` satırını ajan yazar. İç sistemlerde düzeltmeyi çoğu zaman bir insan yapar ve kimse onu asıl adıma bağlamaz. #49'daki doğrulama kurallarının mantığıyla iki tür bağlantı mümkün:

- *Aynı nesne üzerinde, otomatik*: aynı talebin yeniden açılması, aynı kaydın denetim izinde geri alınması, aynı e-posta dizisinde gönderilen düzeltme. V1 geri alması gibi bunları sistem kaydeder, kişi değil.
- *Başka nesne üzerinde, beyanla*: farklı bir nesnede yapılan düzeltme, bir kişinin doldurduğu "düzeltir" alanını gerektirir. Bu alan yoksa düzeltme sayılamaz, bugün bağlanmamış bir düzeltmenin sayılamadığı gibi.

Bağlantı kapsaması kontrolü, neden bağlantısı kontrolünün rolünü üstlenir: düzelttiği birimi gösteren düzeltmelerin payı; başlangıç eşiği hipotez olarak yine %50.

**Neyi görür, neyi görmez.** Gönderdiği e-postaları sık sık düzeltme izleyen ya da kapattığı talepleri sık sık yeniden açılan bir ajanı görür. INC-0001'i görmez: oradaki kayma düzeltilen iş değil, daha az atanmış iş üretti ve güvenlik önlemi bir ajanın birimiyle değil bir kişinin yapılandırmasıyla atlandı.

**İlk adım: tek pilot.** Onay adımı olan (yakalananların sayılabilmesi için) ve değişiklik geçmişi tutan bir sistemde çalışan tek bir iç ajan, 90 gün. Pilotun önce ölçtüğü ajanın derecesi değil, defterin eksiksiz olup olmadığıdır: araç kaydındaki yazma adımlarından deftere ulaşanların payı ve düzeltmelerin bağlantı kapsaması. Derece ancak ikisi de yeterliyse anlamlı olur.

## Açık sorular

1. Kök neden kod listesi doğru mu, her vakaya tek kod yeter mi? Deneme: etiketçi belli olunca ikinci reponun onaylı vakalarını kodlamak.
2. Tetik doğru mu (90 günde aynı koddan iki, ya da bir ağır vaka)?
3. Ramak kalalar (incelemede yakalananlar) tetiğe sayılmalı mı?
4. Talimat dosyaları (`CLAUDE.md`, `AGENTS.md`) R4 yol listesine eklenmeli mi, ki bir ajan kendi derslerini BLOCK almadan değiştiremesin? Bu, #54'teki INC-0001'in 3. önerisiyle ilgili ve motoru değiştirir; kendi PR'ını ve golden çıktı güncellemesini gerektirir.
5. RH kodlu bir temerrüt (bir kişinin yanlış talimatı) ajanın aleyhine sayılmalı mı? Bu, döngünün değil temerrüt tanımının (#49) değişikliğidir.
6. Ajanın modeli ya da sürümü değişince aynı kanal mı sayılır? Model değişikliği bütün kodları birden oynatabilir ve 4. adımı karıştırır.
7. PR kapsaması için %95 doğru başlangıç eşiği mi, commit sayısıyla mı yoksa değişen satırla mı ölçülmeli?
8. Her pilotta varsayılan dal dışında hangi dallar tek başına yayına çıkıyor ve kapsama onlarda da denetlenmeli mi?
9. PR dışı birimler için hangi düzeltme penceresi (PR'lardaki gibi 30 gün mü, e-posta ve talepler için daha kısa mı) ve 30 alt sınırı ile veri yeterliliği eşikleri buraya taşınır mı?
10. İlk pilot hangi iç süreç olur (onay adımı ve değişiklik geçmişi olan) ve o kurumda ajanın sahibi kim?

## Aksiyonlar ve sahipleri

| Aksiyon | Sahip | Ne zaman |
|---|---|---|
| Bu notu öneri olarak birleştirerek kabul etmek ya da değişiklik istemek | Bakımcı | #49 ve #52 karara bağlandıktan sonra, çünkü ikisinin üzerine kurulu |
| Kök neden listesini, tetiği ve başlangıç kuralını (E2 bitene kadar yalnız kendi repolar) onaylamak ya da değiştirmek | Bakımcı | aynı birleştirmede |
| Listeyi denemek için ikinci reponun onaylı doğrulanmış temerrütlerini kodlamak | Bağımsız etiketçi (#52'ye göre 17 Ocak 2027'ye kadar belirlenecek); Claude vaka sayfasını kodsuz hazırlar | etiketçi belli olduktan ve E2 etiketleme işi izin verdikten sonra |
| Ders kaydı dosyası ve AGENT-INSTRUCTIONS'a `Root-cause:` satırı (yalnız belgelenir) | Claude ayrı PR'da taslak yazar; bakımcı birleştirir | bu not kabul edildikten sonra |
| 4. adım ve dört oyun sinyali için rapor satırları (motor değil, yalnız rapor) | Claude, testleriyle ayrı PR | ilk ders yazıldıktan sonra |
| Açık soru 4'e karar (talimat dosyaları R4 olsun mu) | Bakımcı | INC-0001 önerileriyle birlikte |
| E2 kanalına ilk ders | Bakımcı | E2 bitmeden değil (en geç 30 Nisan 2027) |
| PR kapsamasını veri yeterliliği kontrolü yapmak ve rapora "varsayılan dal korunuyor" satırını eklemek | Claude ayrı PR'da testleriyle taslak yazar, COLLECTOR.md, RISK-ENGINE.md ve DATA-BOUNDARY.md aynı değişiklikte; bakımcı eşiği onaylar ve birleştirir | bu not kabul edildikten sonra; ilk dış pilottan önce |
| Ölçümden önce her pilotun planını, varsayılan dal korumasını ve yayına çıkan dallarını okumak | Pilotun sorumlu kişisi, Claude'un kontrol listesiyle | pilot başlangıcında |
| Ajan haritasında beyan edilen alan (`repository` / `outside`) | Bakımcı karar verir; Claude şema değişikliğini taslak yazar | bir sonraki ajan haritası değişikliğinde |
| PR dışı birimler için ilk iç pilotu seçmek (tek ajan, onay adımı olan tek süreç) | Bakımcı, pilot kurumun süreç sahibiyle | ilk repo pilotlarından sonra |
| Defter şeması (dört alan, kimlik, "düzeltir" bağlantısı) ile araç kayıtları ve değişiklik geçmişi için çıkarım tanımı, veri sınırı kurallarıyla | Claude ayrı PR'da taslak yazar; bakımcı birleştirir | o pilot başlamadan önce |
| Pilota, ajanın araç kaydını ve sistemin değişiklik geçmişini kurum içinde okuma erişimi vermek | Pilot kurumun süreç sahibi (ajanın kefili) | pilot başlangıcında |

## Bu repodaki kaynaklar

- [RISK-ENGINE.md](RISK-ENGINE.md): kanal sayıları, Jeffreys önseli, EAD test cezası, R1-R4 yolları, kararlar.
- [COLLECTOR.md](COLLECTOR.md): 7 gün geride tutmalı 90 günlük geriye bakış.
- [AGENT-MAP.md](AGENT-MAP.md): `owners`, her ajandan kimin sorumlu olduğu.
- [AGENT-INSTRUCTIONS.tr.md](AGENT-INSTRUCTIONS.tr.md): `Neden:` ve `Detected-by:` satırları; devam işlerine `Neden:` yazılmaz.
- [#49](https://github.com/reichani/kefil/pull/49): doğrulanmış temerrüt, 30 günlük pencere, 238 olgun birimde 2 doğrulanmış, Aralık 2026'daki kural değişikliği.
- [#50](https://github.com/reichani/kefil/pull/50): #49 etiketlerinin model denetimi (insan denetimi değil).
- [#52](https://github.com/reichani/kefil/pull/52): geçici derece, dondurulmuş hipotez, E1/E2, veri katmanları, 21 Aralık 2026'da kararlaştırılan onay modeli, 30 Nisan 2027 sınırı.
- [#54](https://github.com/reichani/kefil/pull/54): olay kaydı, dış kayıp olayı benzetmesi, INC-0001 önerileri.
- [#47](https://github.com/reichani/kefil/pull/47): gizlilik notu; commit yazarları kişisel veridir.
- GitHub API, 22 Aralık 2026'da okundu: `main` dalının ilk ebeveyn commit'leri ve bağlı PR'ları; bu reponun `main-protection` kural seti.
