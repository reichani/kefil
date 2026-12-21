# Geçici kademe: 10 kapanan PR'dan geçici derece, 30'dan karar

English: [PROVISIONAL-TIER.md](PROVISIONAL-TIER.md)

**Durum: 21 Aralık 2026 tarihli öneri, varsayılan olarak kapalı.** Kefil'in bugün verdiği hiçbir karar değişmez: `MIN_RATED` 30'da kalır, 30 olgun PR'ın altındaki her ajan için karar yine "her değişikliği bir kişi okusun" (HUMAN_REVIEW_REQUIRED), derece yine NR'dir. Kural bir hipotezdir; Ocak 2027'deki zaman sıralı testte, önceden yazılmış planla sınanır ve yalnız test desteklerse varsayılan olarak açılır. Neden böyle bir yapı kurduğumuz: [decisions/0001-rating-eligibility.md](decisions/0001-rating-eligibility.md).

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

AIDev'in zaman damgalı güncel sürümünde, her PR açıldığı anda o ana kadar bilinenlerle değerlendirilir. Birincil sonuç: birleşmeden kapanma veya 30 gün içinde geri alınma. Karar kuralı: 10-19 PR katmanında Jeffreys tahmini, kanal verisi kullanmayan taban oranından daha iyi tahmin ediyorsa (Brier beceri skorunun alt sınırı 0'ın üstünde) geçici derece 10'dan açılır; olmuyor ama 20-29 katmanında oluyorsa 20 önerilir; hiçbiri değilse kapalı kalır ve sonuç yayımlanır. Yükseltme ancak BB ve altı derecelerde hata oranı belirgin biçimde yüksekse (risk oranı alt sınırı 1'in üstünde) ve PR'ların en fazla %30'unu etkiliyorsa açılır. Hiçbir sonuç `MIN_RATED`'i değiştirmez ve 30'un altında incelemeyi hafifletmez. Ayrıntı ve tüm eşikler İngilizce belgede.

## Dışarıda söylenenlerle tutarlılık

"Kefil 30 kapanan PR'dan sonra derece verir" cümlesi bu öneri kapalıyken doğrudur. Test bitene kadar kademe için doğru cümle: "10 kapanan PR'dan itibaren geçici derece, önceden kaydedilmiş bir planla test ediliyor."
