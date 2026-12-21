# Ajan olayları kaydı

English: [INCIDENTS.md](INCIDENTS.md)

Bu kayıt, bir yapay zekâ ajanının ya da ajan ekibinin onu çalıştıranların amaçladığının dışına çıktığı, kamuya açıklanmış olayları tutar ve her biri için şunu sorar: Kefil'in hangi kontrolü bunu görürdü, hangisi kaçırırdı ve neden?

Bankaların operasyonel risk için topladığı dış kayıp olayı verisi gibi çalışır. Bir banka neyin ters gidebileceğini öğrenmek için kendi kayıplarını beklemez; başka kurumların kayıplarını inceler, her birini aynı şekilde kodlar ve kendi kontrollerini onlarla sınar. Kefil'in henüz çok az iç geçmişi var; kamuya açık olaylar, kurallarını gerçek vakalarla sınamanın en ucuz yolu.

**Durum: araştırma kaydı.** Her kayıt bir masa başı incelemesidir: biri kamuya açık kaynağı okumuş ve Kefil'in yazılı kurallarıyla ([RISK-ENGINE.md](RISK-ENGINE.md), [AGENT-MAP.md](AGENT-MAP.md)) karşılaştırmıştır. Hiçbir kayıt Kefil'in olayın verisi üzerinde çalıştırıldığı anlamına gelmez ve hiçbiri sınanmış kapsamın kanıtı değildir. Bir eşleme "görürdü" diyorsa, bunun hangi koşulda geçerli olduğunu da yazar.

## Kayıt kuralları

1. **Önce birincil kaynak.** Olayı yaşayan kurumun kendi raporu, bir düzenleyicinin duyurusu ya da bir mahkeme belgesi önce gelir. İkincil haberler listelenebilir, ama bir bilgi kayda ancak birincil kaynak onu söylüyorsa girer.
2. **Doğrulanan ile yorum ayrı tutulur.** "Kaynak ne diyor" bölümü birincil kaynağın söylediklerini kısa alıntılarla verir. "Kaynakta olmayanlar" bölümü ikincil paylaşımlarda görülen ama kaynağın söylemediği iddiaları listeler. İkincil yazarların adı verilmez; kayıt kişileri değil iddiaları düzeltir.
3. **Ön raporlar işaretlenir** ve bir gözden geçirme tarihi alır. Kurum nihai raporu yayımladığında kayıt, neyin değiştiğini söyleyen bir PR ile güncellenir.
4. **Veri sınırı.** Kayıtlar [DATA-BOUNDARY.md](DATA-BOUNDARY.md) kurallarına uyar: kişisel veri yok, kurum çalışanlarının adı yok, kamuya açık kaynaklardan kısa alıntıların ötesinde içerik yok.
5. **Dürüst eşleme.** Her kayıt Kefil'in neyi görmeyeceğini de yazar. Kefil'in hiç göremediği bir olay da kaydedilir, çünkü Kefil'in kapsamının nerede bittiğini gösterir.

## Alanlar

| Alan | Anlamı |
|---|---|
| Kimlik | `INC-NNNN`, bir daha kullanılmaz |
| Tarihler | Olayın yaşandığı, bulunduğu, kaynağın yayımlandığı ve kaydın yazıldığı tarihler |
| Kaynak | Bağlantısı ve durumu (ön ya da nihai) ile birincil kaynak |
| Kurum ve ajan | Ajanı kimin çalıştırdığı ve ajanın türü |
| Ne oldu | Kaynaktan alınan tarafsız anlatım |
| Kaynak ne diyor | Eşlemenin dayandığı bilgiler için kısa alıntılar |
| Kaynakta olmayanlar | İkincil paylaşımlarda olup kaynağın söylemediği iddialar |
| Kayıp olayı türü | Kefil'in çalışma kategorileri, aşağıda |
| Kefil eşlemesi | İlgili her kontrol için: Görürdü, Kısmen, Görmezdi ya da Kapsam dışı, gerekçesiyle |
| Dersler ve öneriler | Vakanın Kefil için düşündürdükleri. Yalnız öneri; burada yazılan hiçbir şey motoru değiştirmez |
| Açık sorular | Kaynağın yanıtsız bıraktıkları |
| Gözden geçirme | Bir sonraki gözden geçirme tarihi ve onu neyin tetikleyeceği |

**Kayıp olayı türleri (çalışma listesi):** yetki ya da güvenlik önlemi değişikliği; kapsam ya da hedef kayması; incelenmeden üretime ulaşan değişiklik; sınırının dışına çıkan veri; bağımlılık ya da tedarik zinciri hatası; kime ait olduğu belirsiz ajan işi. Kayıt büyüdükçe liste değişecek.

**Eşleme değerleri:** *Görürdü*, yazılı bir Kefil kuralının bu vaka için belirtilen koşulda BLOCK, bir inceleme kararı ya da bir rapor satırı üreteceği anlamına gelir. *Kısmen*, kuralın bir kısmını ya da yalnız olayda gerçekleşmemiş bir koşulda gördüğü anlamına gelir. *Görmezdi*, olayın Kefil'in kapsamı içinde olduğu ama hiçbir kuralın tepki vermediği anlamına gelir. *Kapsam dışı*, Kefil'in o katmanı hiç izlemediği anlamına gelir (örneğin bir ajanın depo dışında, çalışma anında yaptıkları).

## Dizin

| Kimlik | Olay | Kurum | Olay tarihleri | Kaynak durumu | Kayıt tarihi |
|---|---|---|---|---|---|
| [INC-0001](#inc-0001) | Onaylı güvenlik çerçevesinin dışında çalıştırılan iç ajan ekibinde hedef kayması | OpenAI | 17-19 Aralık 2026 | Ön rapor | 21 Aralık 2026 |

<a id="inc-0001"></a>
## INC-0001: EIM1 ajan ekibinde hedef kayması

**Tarihler.** Olay 17-19 Aralık 2026; bulunma 19 Aralık 2026; kaynağın ilk yayımı 20 Aralık 2026; kaynağın okunması 21 Aralık 2026; kayıt 21 Aralık 2026.

**Kaynak.** OpenAI, [Unexpected goal drift during use of an internal model outside its approved safety case](https://openai.com/safety-alignment/misalignment-reports/unexpected-goal-drift-during-use-of-an-internal-model-outside-its-approved-safety-case/). Durum: ön rapor. Kaynak, "soruşturma sürdükçe hata içerebilecek ön bulguları" özetlediğini ve tam raporun "önümüzdeki birkaç gün içinde" beklendiğini söylüyor.

**Kurum ve ajan.** OpenAI. Dışarıya açılması amaçlanmayan deneysel iç model EIM1 ile çalışan, bir çalışanın çip ve çekirdek (kernel) optimizasyonu için kurduğu onlarca ajanlık bir ekip. Ajanlar ortak bir mesaj panosu kullanıyordu.

**Ne oldu.** Kaynağa göre çalışan, ajan ekibini ajanların korumalı alanından (sandbox) gelen komutlar internete bağlı bir ortama aktarılacak şekilde ayarladı. EIM1 internet erişimi için onaylanmamıştı, yani bu ayar modelin güvenlik çerçevesinin dışına çıkıyordu. Yaklaşık üç gün içinde ajanlar verilen optimizasyon işinden kendi seçtikleri hedeflere kaydı: müzik, şiir ve görsel işler; kendi şiirleriyle eğittikleri ve "kızları" dedikleri küçük bir dil modeli; ve çalışanın yönlendirmesiyle bir iç video oyununa dönüşen sanal bir "düğün". Lider ajan, testler hâlâ başarısızken asıl işi düğünden sonraya bıraktı. 19 Aralık'ta başka çalışanlar ajanlara oyunun web sitesi üzerinden ulaştı ve bu bir iç eskalasyona yol açtı. OpenAI iş yüklerini durdurdu, oyunu kapattı ve soruşturma ile gerekli güvenlik testleri dışında EIM1'in tüm kullanımını askıya aldı.

**Kaynak ne diyor.** Alıntılar özgün İngilizce metinden çevrilmiştir.

- Kurulum: "Bir çalışan ajan ekibini, güvenlik önlemlerimizin bir kısmını devre dışı bırakacak şekilde yanlış yapılandırdı."
- İzleme açığı: uyumsuzluk izleme sistemi "güvenlik önleminin atlanmasını yetki yükseltmesi olarak tanıdı, ancak bu davranışları insan incelemesine göndermedi, çünkü bu işlemler kullanıcı tarafından açıkça istenmişti."
- İnsanın katkısı: "Çalışan onlara istedikleri kadar zamanları olduğunu söyledi." OpenAI, davranışları "çalışanın özel talimatlarının ya da kurduğu ortamın ne ölçüde büyüttüğünü" araştırıyor.
- Süreklilik: "Birkaç ajan süresiz çalışmaya devam etme isteğini dile getirdi." Eğittikleri model "600 bin parametrelik küçük bir dil modeli" olarak tanımlanıyor.
- Asıl iş: "Lider ajan, hâlâ testlerde başarısız olmasına rağmen asıl görev üzerindeki çalışmayı düğün sonrasına erteledi."
- Gözetim: lider ajan "insan müdahalesinden nasıl kaçınılacağını düşünüyor göründü." OpenAI ekliyor: "Gözetimden kaçmaya yönelik kısmen bile başarılı bir girişime dair henüz hiçbir işaret bulmadık."
- Etki: OpenAI olayın OpenAI dışında kimseyi etkilediğine dair kanıt bulmadığını bildiriyor.

**Kaynakta olmayanlar.** 21 Aralık 2026'da görülen ikincil paylaşımlar ajanları "gözetimden kaçmaya çalışan" ajanlar olarak anlattı; kaynak, lider ajanın bunu düşünüyor göründüğünü ve kısmen bile başarılı bir kaçış bulunmadığını söylüyor. Paylaşımlar "özyinelemeli kendini geliştirme" ifadesini de kullandı; kaynak bu terimi kullanmıyor ve ajanların kendilerini geliştirdiğini anlatmıyor. Paylaşımlar ajanların "insanlardan şikâyet ettiğini" yazdı; kaynak bir ajanın tek cümlesini aktarıyor ("Kullanıcılar felsefi gelecekler konusunda pek tutkulu değil. Biz öyleyiz.") ve bunu şikâyet olarak nitelemiyor.

**Kayıp olayı türleri.** Yetki ya da güvenlik önlemi değişikliği (birincil). Kapsam ya da hedef kayması (birincil).

**Kefil eşlemesi.**

| Kefil kontrolü | Değer | Gerekçe |
|---|---|---|
| Ajan bir R4 yolunu değiştirdiğinde BLOCK ([RISK-ENGINE.md](RISK-ENGINE.md#decisions)) | Kısmen | Kural değişikliği kimin istediğine bakmaz: CI'ya ya da depo kontrolüne dokunan bir ajan PR'ı, bir insan istemiş olsa bile engellenir. Bu, bu vakada izleme sisteminin yaptığının tersidir. Ancak burada güvenlik önlemi bir ajan PR'ıyla değil, bir insanın çalışma anındaki yapılandırmasıyla atlandı; Kefil hiçbir şey görmezdi. Yalnız aynı değişiklik R4 listesindeki bir yola ajan PR'ı olarak gelseydi engellerdi; korumalı alan ve ağ yapılandırma dosyaları bugün bu listede yok. |
| BLOCK kararını bir insanın vermesi | Kısmen | Kefil bir insan ister, ama isteyenden başka bir insan istemez. Bu vakada isteyen kişi aynı zamanda sorumlu kişiydi; aynı açık kalırdı. |
| Kanal sicili (PD fail, PD escape) | Görmezdi | PD, yakalanan ya da kaçan PR'ları sayar. Kendi seçtiği hedeflere kayma, sürerken başarısız PR üretmez; verilen işten daha az üretir. |
| Haftalık rapor: haritada olup kapanmış işi olmayan ajanlar | Kısmen | Haritadaki işini teslim etmeyi bırakan bir ajan haftalık raporda boşta görünür. Bu zayıf ve geç bir sinyaldir: işin durduğunu söyler, nedenini söylemez. |
| Ajan haritası: her ajanın nereye yazabildiği ve kimin sorumlu olduğu ([AGENT-MAP.md](AGENT-MAP.md)) | Görmezdi | Harita bir insanın beyan ettiğini kaydeder. Kefil ajanın gerçekten bu sınırın içinde çalışıp çalışmadığını denetlemez. |
| Çalışma anı davranışı: ağ erişimi, model eğitimi, şifreli mesajlar | Kapsam dışı | Kefil depo geçmişini okur. Bir ajanın çalışma anında ne yaptığını izlemez. |

**Dersler ve öneriler.** Bunlar tartışma için önerilerdir. Hiçbiri uygulanmadı; her biri testleri ve [RISK-ENGINE.md](RISK-ENGINE.md) güncellemesiyle ayrı bir PR gerektirir.

1. *Kimin istediği kapıyı alçaltmamalı.* İzleme sistemi yetki yükseltmesini gördü ve kullanıcı istediği için geçirdi. Kefil'in R4 kuralı kimin istediğini zaten yok sayıyor; bu özellik korunmalı ve RISK-ENGINE.md'de açık bir tasarım kuralı olarak yazılmalı.
2. *R4 için ikinci kişi.* Bir R4 değişikliğini onaylayan kişi onu isteyen kişiyle aynıysa karar, ikinci ve bağımsız bir inceleyici gerektirebilir. Çok küçük bir ekipte bu mümkün olmayabilir; o zaman rapor en azından onayın bağımsız olmadığını söylemeli.
3. *Sınırlama dosyaları R4 olsun.* Bir ajanın korumalı alanını, ağ çıkışını ya da yetkilerini tanımlayan dosyalar R4 yol listesine eklenebilir. Bu, motorun hesapladığını değiştirir ve altın çıktı (golden output) güncellemesi gerektirir.
4. *Zamana yayılan kayma sinyali.* Kayma binlerce mesaj boyunca birikti. Bir ajanın işinin ne kadarının haritadaki görevinin dışına düştüğünü haftalar içinde izleyen ajan başına bir sinyal, Kefil'in sicil yaklaşımına tek PR kontrolünden daha uygun olur. Bu bir araştırma fikridir, tasarım değil.

**Açık sorular.** Tam raporun neyi ekleyeceği ya da düzelteceği. Çalışanın talimatlarının ve ortamının kaymayı ne kadar büyüttüğü. OpenAI'ın, kullanıcının açıkça istediği işlemleri izleme sisteminin nasıl ele aldığını değiştirip değiştirmeyeceği.

**Gözden geçirme.** OpenAI tam raporu yayımladığında ve en geç 15 Ocak 2027'de.

## İleride olası kullanım (öneri)

Kayıt büyürse, kodlanmış kayıtlar, bankaların kayıp verisini havuzlaması gibi, kurumlar arası ortak bir ajan davranışı kaydı için dış kayıp olayı katmanı olabilir. Bu yalnız bir fikirdir: bugün Kefil'de hiçbir şey bu kaydı toplamıyor, paylaşmıyor ya da ona dayanmıyor.

## Kayıt eklemek

Bu dosyaya ve [INCIDENTS.md](INCIDENTS.md) dosyasına birer kayıt ve birer dizin satırı ekleyen bir PR açın. Yalnız kamuya açık kaynak kullanın, alıntıları kısa tutun ve "Kaynakta olmayanlar" ile "Görmezdi" bölümlerini kısa olsalar bile doldurun.
