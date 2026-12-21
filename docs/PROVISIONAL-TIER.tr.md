# Geçici kademe: 10 kapanan PR'dan geçici derece, 30'dan karar

English: [PROVISIONAL-TIER.md](PROVISIONAL-TIER.md)

**Durum: 21 Aralık 2026 tarihli öneri, varsayılan olarak kapalı.** Kefil'in bugün verdiği hiçbir karar değişmez: `MIN_RATED` 30'da kalır, 30 olgun PR'ın altındaki her ajan için karar yine "her değişikliği bir kişi okusun" (HUMAN_REVIEW_REQUIRED), derece yine NR'dir. Kural bir hipotezdir; önceden yazılmış planla, Ocak 2027'den itibaren zaman sıralı bir testle ve en geç 30 Nisan 2027'de biten sıralı bir kontrolle sınanır; yalnız plan desteklerse varsayılan olarak açılır. Neden böyle bir yapı kurduğumuz: [decisions/0001-rating-eligibility.md](decisions/0001-rating-eligibility.md).

## Kural

| Ajanın olgun kapanmış PR sayısı | Kefil ne gösterir | Karar |
|---|---|---|
| 0-9 | İlk PR'dan itibaren erken sinyal ([#38](https://github.com/reichani/kefil/pull/38)), değişmedi | Her değişikliği bir kişi okur |
| 10-29, kademe açıksa | Erken sinyal ve %95 üst sınırıyla birlikte **geçici derece** (AAA-D) | Her değişikliği bir kişi okur; yükseltme açıksa BB ve altı geçici derecede sıkı insan kontrolü |
| 30 ve üstü | Bugünkü gibi derece | Bugünkü gibi dereceye göre |

Geçici derece, derecenin formülüyle hesaplanır (PD fail %95 üst sınırı × EAD × LGD); fark yalnız alt sınırdır. Veri yeterliliği kontrolünü geçemeyen ajan geçici derece de almaz.

## Asla yapmadıkları

İncelemeyi hafifletmez: geçici AAA da olsa her değişikliği bir kişi okur. BLOCK kararını (R4 yolları, CVSS 9 ve üstü bağımlılık) değiştirmez. Dereceyi, `rating` çıktısını, bantları ve veri yeterliliği kapılarını değiştirmez. Yalnız sıkılaştırabilir.

## Belirsizliğin genişliği

| Gözlenen hata | 10 PR | 20 PR | 30 PR |
|---:|---:|---:|---:|
| 0 | %17,1 | %9,0 | %6,2 |
| 1 | %33,1 | %18,0 | %12,3 |
| 2 | %45,2 | %25,0 | %17,3 |

## Önceden kaydedilen hipotez (özet)

Her ajanın kendi sayıları zaten her kapanan PR'da yeniden hesaplanıyor; burada sınanan ajanlar değil, kuralın kendisi.

E1 (kalibrasyon, tek analiz): AIDev'in zaman damgalı güncel sürümünde her PR açıldığı anda o ana kadar bilinenlerle değerlendirilir. 10-19 PR katmanında Jeffreys tahmini, kanal verisi kullanmayan taban oranından daha iyi tahmin ediyorsa (Brier beceri skorunun alt sınırı 0'ın üstünde) geçici derece 10'dan açılır; olmuyor ama 20-29 katmanında oluyorsa 20 önerilir; hiçbiri değilse kapalı kalır. En az 200 PR ve 30 repo gerekir.

E2 (yükseltme, sıralı): BB ve altı derecedeki PR'ların doğrulanmış temerrüt oranı diğerlerinden yüksek mi? Her 5 doğrulanmış temerrütte bir ara bakış yapılır; durma kuralı önceden yazıldı: açıkça daha iyi (z ≥ 4,333 / 2,963 / 2,359 / 2,014), açıkça daha kötü (ikinci bakıştan itibaren z ≤ 0) ya da devam. Sınırlar Lan-DeMets O'Brien-Fleming harcama fonksiyonuyla, tüm test için tek yönlü %2,5 yanlış pozitif oranıyla belirlendi; erken bakışlarda durmak için çok güçlü kanıt gerekir. Son karar 20 doğrulanmış temerrütte ya da 30 Nisan 2027'de, hangisi önce gelirse. Veri üç katmanlı: köprü olarak AIDev ve hedefli insan etiketi (bir kişi her vakayı değil, vekil ölçütün en çok yanılabileceği vakaları etiketler), uzun vadede önerilen federe pilot havuzu, ve yalnız etiket kontrolü için Merged While Red. Bir temerrüt durma kuralında ancak kuralları yazmamış bir kişi onayladıktan sonra sayılır. Yükseltme ancak E2 "açıkça daha iyi" biterse ve PR'ların en fazla %30'unu etkiliyorsa açılır.

Kanıt 30 Nisan 2027'de yetersizse 30 kuralı değişmez. Hiçbir sonuç `MIN_RATED`'i değiştirmez ve 30'un altında incelemeyi hafifletmez. Ayrıntı İngilizce belgede.

## Ajan kredi bürosu (uzun vadeli öneri)

Bugün var olan bir şey değil, önerilen bir yön. Her pilot kurum Kefil'i kendi reposunda çalıştırır, ham veri kurumdan çıkmaz; kurumun sorumlu kişisinin yazılı onayıyla yalnız kanal başına toplu sayılar ortak bir havuza gider (DATA-BOUNDARY.md bunu onaylı toplu tablolar için zaten izin veriyor). Havuzda 30 kuralı ve iki kademeli kural her çeyrek yan yana ölçülür; kural değişikliği yine karar kaydıyla yapılır. Riskler açık: havuz yönetimi, KVKK ve GDPR, geri alınabilir onay, küçük havuzlarda kurumun tanınması, hata gizleme teşviki. Var olmadan önce ayrı bir PR, avukat okumasından geçmiş onay şablonu, yönetişim notu ve en az iki rızalı pilot gerekir. Politika, onay koşulları ve ortak görüşmeleri ReyO'nun kararıdır; taslakları Claude hazırlar.

21 Aralık 2026 kararı (ReyO): açık veride (AIDev ve #49'un 78 vakası) doğrulanmış temerrüdü kuralları yazmamış ve geçici dereceyi görmeyen ücretli bağımsız bir etiketçi onaylar; pilotların kapalı verisinde kurumun kendi incelemecisi onaylar, bağımsız etiketçi bunların yüzde 20'sini kurum içinde yeniden kontrol eder. Etiketçi henüz belli değil. Pilot Faz 3 boyunca yeni havuz kurulmaz; repoya yalnız her katılımcının sorumlu kişisinin onayladığı tablolar girer. Birleşik tablo en az üç kurumun yazılı onayı ve onay şartlarının avukat okumasından sonra yayımlanır; hacim büyürse üçüncü taraf barındırması değerlendirilir. ReyO'nun elinde tutulan özel bir havuz planlanmıyor. Kappa eşiği ve onay şartları hâlâ açık.

## Dışarıda söylenenlerle tutarlılık

"Kefil 30 kapanan PR'dan sonra derece verir" cümlesi bu öneri kapalıyken doğrudur. Test bitene kadar kademe için doğru cümle: "10 kapanan PR'dan itibaren geçici derece, önceden kaydedilmiş bir planla test ediliyor."
