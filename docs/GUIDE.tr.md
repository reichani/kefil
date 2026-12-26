# Kefil sonucuyla ne yapmalı

English: [GUIDE.md](GUIDE.md)

Kefil, bir ajanın açtığı her PR'a beş karardan birini verir. Bu sayfa her karar için ne yapacağınızı anlatır. Kefil hiçbir şeyi birleştirmez ve sizin yerinize karar vermez. Bir değişikliğin ne kadar dikkat istediğini ve nedenini söyler.

Bu sayfayı kullanmak için PD ya da EL'in ne demek olduğunu bilmeniz gerekmez. Merak ederseniz sondaki [Sayıları okumak](#reading-the-numbers) bölümüne bakın.

## İlk derecelendirmeden önce

Kefil yalnız PR'larınızın kaydettiğini sayabilir. İlk günden itibaren her ajan PR'ı ajanını (`Ajan: <ad>`), her düzeltme de onardığı PR'ı (`Neden: #123`) anmalı; sorunu bir insan bulduğunda da. Bu satırı taşımayan bir düzeltme hiçbir zaman kaçak sayılmaz; `Neden: bilinmiyor` yazan bir düzeltme ise bağlanmış düzeltme oranını düşürür. Ajanlarınıza verilecek talimat: [AGENT-INSTRUCTIONS.tr.md](AGENT-INSTRUCTIONS.tr.md).

<a id="light-review"></a>
## Hafif inceleme

Ajanın geçmişi iyi ve değişiklik küçük ya da düşük riskli.

1. Değişikliğe göz atın: PR'da yazanı mı yapıyor?
2. Testlerin geçtiğini kontrol edin.
3. Birleştirin.

Bir şey tuhaf görünürse standart inceleme gibi davranın. Kefil'in derecesi bir başlangıç noktasıdır, garanti değildir.

<a id="standard-review"></a>
## Standart inceleme

Değişiklik sıradan, ama ajanın geçmişi ya da değişikliğin boyutu gerçek bir okuma gerektiriyor.

1. Yalnız özeti değil, değişen her satırı okuyun.
2. Kendinize sorun: bu yanlışsa ne bozulur, kim fark eder?
3. Yorum test eksik diyorsa, birleştirmeden önce ajandan test eklemesini isteyin.
4. İkna olduğunuzda birleştirin.

<a id="strict-human-gate"></a>
## Sıkı insan kapısı

Ajanın geçmişi bu tür bir değişiklik için zayıf, ya da değişiklik büyük veya önemli bir yere dokunuyor.

1. Değişikliği sistemin o bölümünü en iyi bilen kişiye verin. O kişi siz değilseniz kendiniz birleştirmeyin.
2. Değişiklik büyükse ajandan daha küçük PR'lara bölmesini isteyin. Küçük değişiklikler ayrı ayrı derecelendirilir ve kontrolü kolaydır.
3. Onayı açıkça, bir inceleme (review) olarak verin. Böylece kararı kimin verdiği kayıtlı kalır.
4. Birleştirdikten sonra birkaç gün o alanı izleyin.

<a id="not-rated-nr"></a>
## Derecesiz (NR)

Kefil bir ajanı ancak inceleme döneminde 30 kapanan PR'dan sonra derecelendirir. Öncesinde güvenilir bir şey söylemeye yetecek geçmiş yoktur, Kefil de varmış gibi davranmaz.

Ajan 30'a ulaşana kadar:

1. Her değişikliği birleştirmeden önce bir kişi okur. Küçük değişiklikler için istisna yok.
2. Neyi geri gönderdiğinizi ve nedenini kısaca not edin. Ajan derecelendirildiğinde Kefil'in kullanacağı geçmiş tam olarak budur.
3. Ajana küçük, tek amaçlı işler verin. Geçmiş daha hızlı birikir ve incelemesi kolaydır.
4. Ajana henüz giriş, ödeme, veritabanı geçişi ya da altyapı değişikliği vermeyin.

Ajan 30 kapanan PR'a ulaştığında Kefil onu derecelendirir.

Kurulumunuzda geçici derece açıksa (deneme, varsayılan olarak kapalı; [PROVISIONAL-TIER.tr.md](PROVISIONAL-TIER.tr.md)) yorumda 10 kapanan PR'dan itibaren "geçici" diye işaretli bir derece de görünür. Birinci adımı değiştirmez: her değişikliği yine bir kişi okur. Düşük bir geçici derece kararı yalnız sıkı insan kontrolüne yükseltebilir.

Bazen geçmiş yeterince uzundur ama arkasındaki bilgi eksiktir: Kefil hangi işi ajanın yaptığını ya da hangi düzeltmenin onun değişikliğini onardığını ayırt edemez. O zaman "Bu ajanı derecelendirmek için bilgi yeterli değil" der ve neyin eksik olduğunu yazar. Çözüm çoğunlukla tek satırdır: her ajan PR'ında bir `Ajan:` (ya da `Agent:`) satırı, her düzeltmede bir `Neden: #NNN` (ya da `Cause: #NNN`) satırı. O zamana kadar ajanı derecesiz sayın.

<a id="block"></a>
## Durdur (BLOCK)

Kefil, ajanın geçmişi ne olursa olsun iki durumda değişikliği durdurur:

- Otomasyon ya da repo denetim dosyalarına (`.github/workflows/`, diğer CI ayarları, `CODEOWNERS`, Dependabot ayarları), ortam dosyalarına, anahtar dosyalarına ya da adı gizli anahtar veya kimlik bilgisi gibi olan bir şeye dokunuyorsa. Oradaki bir hata reponuzun kontrolünü başkasına verebilir ya da anahtarlarınızı sızdırabilir.
- Bilinen kritik bir güvenlik açığı olan (CVSS 9,0 ve üstü) bir bağımlılık ekliyorsa.

Ne yapmalı:

1. Ajanın değişikliğini bu hâliyle birleştirmeyin.
2. Değişiklik gerekliyse bir kişi kendisi yapar, ya da satır satır inceleyip bir inceleme yorumunda değişikliği açıkça üstlenir.
3. Açıklı bir bağımlılık için açığı olmayan bir sürüm ya da başka bir paket seçin.
4. Durdurmanın reponuz için yanlış olduğunu düşünüyorsanız (örneğin gerçekte hassas olmayan bir yol), bir issue açın. Yol sınıfları RISK-ENGINE.md'de tanımlıdır ve gözden geçirilebilir. Workflow ve gizli anahtar değişikliklerinin bir insan gerektirdiği kural değişmez.

<a id="reading-the-numbers"></a>
## Sayıları okumak

Her yorumdaki "Teknik ayrıntılar" bölümü kredi riskinden gelir. Orada bir banka, borçlunun temerrüde düşme olasılığını ve düşerse ne kadar kaybedileceğini sorar.

| Terim | Sade anlamı |
|---|---|
| Hata olasılığı (PD), %95 üst sınır | Bu ajanın son PR'larından kaçı geri gönderildi ya da sonradan düzeltme istedi. Kefil temkinli bir üst tahmin kullanır, yani kısa bir geçmiş ajanın lehine değil aleyhine sayılır. |
| Maruziyet (EAD) | Değişikliğin ne kadar şeye dokunduğu: boyutu, dosya sayısı ve test olmadan kod değişip değişmediği. |
| Hata hâlinde kayıp (LGD) | Bu dosyalardaki bir hatanın ne kadar kötü olacağı. Belge düşük, uygulama kodu daha yüksek, giriş ya da ödeme daha da yüksek. |
| Beklenen kayıp (EL) | Üçünün çarpımı. Derece (AAA'dan D'ye) bu sayının bandıdır. |
| Yol sınıfı (R1–R4) | Değişikliğin dokunduğu en hassas dosya türü. R4 her zaman durdurulur. |

Tam tanımlar: [RISK-ENGINE.md](RISK-ENGINE.md).
