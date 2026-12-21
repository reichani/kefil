# Ajanlarınıza verilecek talimat

English: [AGENT-INSTRUCTIONS.md](AGENT-INSTRUCTIONS.md)

Kefil bir ajanın işini ve kaçaklarını PR açıklamalarındaki iki satırdan sayar. Ajanlar bu satırları ancak talimatlarında istenirse düzenli yazar. Aşağıdaki metni ajanınızın okuduğu dosyaya (örneğin `CLAUDE.md`, `AGENTS.md` ya da `.github/copilot-instructions.md`) kopyalayın ve `<ajan-adınız>` kısmını değiştirin.

İlk günden başlayın. `Neden:` satırı olmadan birleşen bir düzeltme, onardığı işe sonradan bağlanamaz ve kaçak sayılmaz. Repoda birleşen düzeltmelerin yarısından azı nedenini yazıyorsa o repodaki hiçbir kanal derecelendirilmez (bkz. [veri yeterliliği](RISK-ENGINE.md#data-sufficiency)).

```text
Her PR açıklamasının sonuna şu satırı ekle:

Ajan: <ajan-adınız>

PR daha önce birleşmiş bir PR'daki bir hatayı düzeltiyor ya da onu geri alıyorsa,
onu anan bir satır ekle, örneğin:

Neden: #123

Bunu, sorunu bir insan fark edip senden düzeltmeni istediğinde de yap. Satırı
yazmadan önce sorunu getiren PR'ı bul (git log, git blame ya da PR geçmişi).
"Neden: bilinmiyor" yalnız bu aramadan sonra neden bulunamazsa yazılır; neye
baktığını açıklamada belirt. Düzeltme olmayan bir PR'a Neden satırı ekleme:
önceki işi yalnız sürdüren ya da genişleten bir PR düzeltme değildir; Neden
satırı onu o işin hatası olarak saydırır.

İstersen sorunun nasıl bulunduğunu da ekle:

Detected-by: person
(bir test, CI işi ya da izleme bulduysa "Detected-by: check")
```

## Her satır ne yapar

| Satır | Bugünkü etkisi |
|---|---|
| `Ajan: <ad>` (ya da `Agent:`, ya da `agent:<ad>` etiketi) | PR'ı o ajanın kanalına koyar. `Ajan: yok` bir insanın değişikliğini işaretler. |
| `Neden: #123` (ya da `Cause: #123`) | Bu PR'ı #123'ün düzeltmesi sayar. İkisi de birleştiğinde, önce #123 olmak üzere, #123'ün kanalında bir kaçak olur. Düzeltme olmayan bir PR'daki Neden satırı da böyle sayılır; yalnız gerçek düzeltmelerde kullanın. |
| `Neden: bilinmiyor` (ya da `Cause: unknown`) | Neden anmayan bir düzeltme sayılır. Bağlanmış düzeltme oranını düşürür, kaçak eklemez. |
| `Detected-by: person` ya da `check` | Yalnız belgelenmiştir. Kefil henüz okumaz; toplayıcı saymaya başladığında kaçakların nasıl bulunduğuna göre ayrılabilmesi için kaydedilir. |

Bu satırları gösteren bir PR şablonu `.github/pull_request_template.md` dosyasındadır. Kod blokları içindeki örnekler ve `Agent: <name>` ya da `Cause: <#number>` gibi doldurulmamış yer tutucular yok sayılır; ama arkasında hiçbir şey olmayan çıplak bir `Cause:` satırı düzeltme olarak okunur, bu yüzden şablonda çıplak satır değil yer tutucu durmalıdır. Bir ajan adını iki farklı biçimde yazdıysa ajan haritası ikisini tek ajan sayabilir ([AGENT-MAP.md](AGENT-MAP.md) içindeki `aliases`); `check` komutu da haritanın tanımadığı adlar için uyarır (`--require-agent` ile Agent satırı eksik olan ya da hâlâ `<name>` diyen PR'ı başarısız sayar).
