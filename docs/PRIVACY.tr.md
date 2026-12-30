# KVKK ve GDPR notu

[English](PRIVACY.md)

Bu not, Kefil'i kendi reposunda çalıştıran bir kurumun 6698 sayılı Kişisel Verilerin Korunması Kanunu (KVKK) ve AB Genel Veri Koruma Tüzüğü (GDPR) değerlendirmesi için hazırlanmıştır. Hukuki görüş değildir. Kefil'in kodundan ve belgelerinden çıkan teknik durumu anlatır; kurumunuzun avukatı veya veri koruma sorumlusu tarafından incelenmelidir. Her iddianın yanında kaynağı vardır. "Doğrulanmadı" yazan yerler kodda veya belgede görülmemiştir. Durum: 19 Aralık 2026 tarihli `main` (79335cd).

## Roller

Kefil bir hizmet değil, kurumun kendi GitHub reposunda veya bilgisayarında çalışan açık kaynak bir araçtır. Veri, Kefil'in geliştiricisine gitmez (docs/DATA-BOUNDARY.md, "automatic inside, approved outside"; Kefil kimin çalıştırdığını ve ne sıklıkta çalıştığını toplamaz). Bu yüzden veri sorumlusu Kefil'i çalıştıran kurumdur (KVKK m.3, GDPR m.4/7). Kefil'in geliştiricisi veri işleyen değildir. GitHub, kurumun zaten kullandığı hizmet sağlayıcıdır; Kefil yeni bir GitHub ilişkisi kurmaz.

## Kefil hangi veriye dokunuyor

| Veri | Ne yapılıyor | Kaynak |
|---|---|---|
| PR'ı açan hesabın adı | İnsan hesaplarının adı okunup hemen atılıyor; yalnız bot hesapların adı (GitHub türü `Bot`) tutuluyor | src/collector.py `_norm`, src/agent_map.py, src/kefil_cli.py |
| PR başlığı ve açıklaması | Bellekte okunuyor, yalnız `Agent:` ve `Cause:` satırları için; çıktıya yazılmıyor | src/collector.py başlık yorumu, docs/COLLECTOR.md |
| Dosya yolları ve değişen satır sayısı | Değerlendirilen PR'ın risk sınıfı için okunuyor | docs/COLLECTOR.md, "Rating a pull request" |
| Kod ve diff | `pr` komutu okumuyor; `scan` yalnız dosya adlarını ve workflow dosyalarını okuyor | src/scan.py, docs/AGENT-MAP.md |
| Dal adı öneki (ör. `content/`) | Haftalık raporda haritalanmamış dal öneki olarak listelenebiliyor | src/agent_map.py `analyse`, src/report.py |
| Ajan sahibi (`owners`) | Harita dosyasına "bir isim veya rol" olarak yazılıyor, raporda gösteriliyor | docs/AGENT-MAP.md, src/report.py |
| Ajan ve kanal adları, sayılar, oranlar | PR yorumunda ve haftalık rapor issue'sunda yayımlanıyor | docs/COLLECTOR.md, src/report.py |

Ajan hesapları ile insan hesaplarının ayrımı: bot hesapların adı ajanı tanımak için tutulur; insan hesaplarının adı hiçbir çıktıya girmez. Ancak küçük bir ekipte bir ajan kanalı fiilen tek bir kişinin oturumlarına karşılık geliyorsa, o kanalın derecesi dolaylı olarak o kişiyle ilişkilendirilebilir. Bu durumda derece kişisel veri sayılabilir ve çalışan performans izlemesi gibi değerlendirilmelidir (KVKK m.3/d, GDPR m.4/1 ve m.88). Kefil bunu kendisi engellemez.

## Nerede tutuluyor, ne kadar süre

Kefil kendi veri deposu tutmaz; dosyaya yalnız GitHub Actions iş özetine ve çıktısına yazar (src/kefil_cli.py, `GITHUB_STEP_SUMMARY`, `GITHUB_OUTPUT`). Sonuçlar kurumun reposunda kalır: PR yorumu (aynı yorum güncellenir), haftalık rapor issue'su (aynı issue güncellenir) ve iş özetleri. Saklama süresi kurumun GitHub ayarlarına ve GitHub'ın log saklama kuralına bağlıdır; Kefil bir süre belirlemez. Repo herkese açıksa yorum ve rapor da herkese açıktır.

## Yurt dışına ne çıkıyor

1. OSV.dev: PR'a eklenen paketlerin ekosistemi, adı ve sürümü, bilinen açıkları sorgulamak için gönderilir. Kod, açıklama, repo adı gönderilmez; özel kayıt defterinden gelen ve yerel paketler gönderilmez (src/osv.py, docs/DATA-BOUNDARY.md). Bu veri kural olarak kişisel veri değildir. İstisna: npm'de bir kullanıcı adıyla kapsamlanmış paket (`@kullanici/paket`) bir kişinin herkese açık kullanıcı adını içerebilir. Kapatmak için `osv: false` (action.yml).
2. GitHub: Kefil, kurumun reposundaki veriyi GitHub API'si üzerinden okur ve yazar (src/collector.py). Verinin GitHub'da hangi ülkede tutulduğu ve hangi aktarım güvencesine dayandığı kurumun GitHub sözleşmesine bağlıdır; Kefil bunu değiştirmez. Doğrulanmadı.

KVKK m.9 (7499 sayılı Kanun ile değişik) ve GDPR Bölüm V değerlendirmesi kurumundur; Kefil'in kendisi yeni bir kişisel veri aktarımı başlatmaz.

## Veri minimizasyonu

Kod, ölçüm için gereken en az veriyi tutacak şekilde yazılmış: insan hesap adları atılıyor, başlık ve açıklama çıktıya girmiyor, kanal adları temizleniyor ve bir kişiyi etiketleyemiyor (docs/COLLECTOR.md, "Channel names are cleaned"). Kurum dışına yalnız sorumlu kişinin onayladığı toplu tablo çıkabilir (docs/DATA-BOUNDARY.md). Bu kuralları otomatik denetleyen bir CI kontrolü şu an yok; uyum yazılı kurala ve insan incelemesine dayanıyor.

## İlgili kişi hakları

Kefil kişi bazında kayıt tutmadığı için erişim, düzeltme ve silme talepleri (KVKK m.11, GDPR m.15-17) kurumun GitHub'daki verisi üzerinden karşılanır: ilgili PR yorumunu, rapor issue'sunu veya harita dosyasındaki ismi silmek yeterlidir. Silinen veri geçmiş commit'lerde kalabilir.

## Kurumun kendisinin yapması gerekenler

1. İşleme amacını ve hukuki sebebini belirleyin (ör. KVKK m.5/2-f, GDPR m.6/1-f meşru menfaat) ve gerekirse menfaat dengesi testini yazın.
2. Ekibinizi aydınlatın (KVKK m.10, GDPR m.13): PR'ların ajan riski için okunduğunu, insan hesap adlarının tutulmadığını, ajan derecelerinin kime gösterildiğini söyleyin.
3. Harita dosyasında `owners` alanına kişi adı yerine rol yazın (ör. "Kurucu").
4. Dal adlarında kişi adı kullanıyorsanız, raporun herkese açık olup olmadığını kontrol edin.
5. Bir ajan kanalı tek kişiye denk geliyorsa, dereceyi çalışan değerlendirmesinde kullanmayın veya bunu iş hukuku ve veri koruma açısından ayrıca değerlendirin (gerekirse GDPR m.35 etki değerlendirmesi).
6. VERBİS kaydı yükümlülüğünüzü Kurul'un güncel istisna kararlarındaki çalışan sayısı ve mali bilanço eşiklerine göre değerlendirin (KVKK m.16). Kefil tek başına bir kayıt yükümlülüğü yaratmaz.
7. Kurum dışına tablo paylaşmadan önce sorumlu kişinin onayını yazılı alın (docs/DATA-BOUNDARY.md).

## Bu repo için açık konular

1. `.github/workflows/gemini-review.yml`, bu repodaki PR'ların başlığını, açıklamasını ve en fazla 60.000 karakterlik diff'ini Google Gemini API'sine gönderiyor. Kurumların kurduğu Kefil Action'ı bunu yapmaz, bu yalnız Kefil reposunun kendi geliştirme süreci. Katkıcıların PR metni bu yolla yurt dışına çıkıyor; Google'ın bu veriyi saklama ve kullanma koşulları doğrulanmadı.
2. docs/COLLECTOR.md, son bölümde "Nothing is sent anywhere else" diyor; aynı belgenin OSV.dev bölümüyle çelişiyor. Düzeltilmeli.
3. `benchmarks/aidev/precision_check_2026Q1*.csv` dosyaları, herkese açık AIDev veri setinden (CC BY 4.0) PR başlıkları ve kısa alıntılar içeriyor; birkaç alıntıda GitHub kullanıcı adı olabilecek `@` ifadeleri var. Kişisel veri olup olmadığı tek tek doğrulanmadı.
4. `docs/` klasörü GitHub Pages ile yayımlanıyor. Hesaplayıcı sayfa tarayıcıda çalışıyor ve veri göndermiyor (docs/calculator.js, docs/kefil-intake.js; `fetch` yok). Ziyaretçi kayıtları GitHub Pages'in kendi koşullarına tabi; doğrulanmadı.
