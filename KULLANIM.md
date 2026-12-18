# Türk Veri İşleme Dokusu v3.15 · Kullanım rehberi

**BASLAT.bat** dosyasını çift tıklayın. Tarayıcıda [Doku](http://127.0.0.1:8787/) açılır. Aynı bağlantı noktasında Doku zaten çalışıyorsa tarayıcıda yeniden açılır. Durdurmak için **DURDUR.bat** dosyasını çalıştırın. Açık bir iş varsa önce tamamlanmasını bekleyin veya arayüzden iptal edin.

Python 3.11 veya daha yenisini kullanın. Ek paket gerekmez. Komut satırından başlatmak için uygulama klasöründe şu komutu kullanabilirsiniz.

~~~powershell
python -X utf8 doku.py --open
~~~

Başka bir bağlantı noktası için başlatırken ve durdururken aynı portu verin.

~~~powershell
python -X utf8 doku.py --port 8790 --open
python -X utf8 doku.py --port 8790 --stop
~~~

## İlk adımlar

1. **Dosya aç** düğmesini kullanın, bir dosya bırakın veya tam yerel yolunu girin. Büyük dosyalarda yol girmek, yükleme için ek bir geçici kopya oluşturulmasını önler. İlk açılıştaki 24 kayıt örnektir. İki işaretli kayıtta deneme için açık parantez ve açık tırnak bulunur.
2. **Alan yönetimi** ekranından dosyada bulunan alan yollarını seçebilirsiniz. Ana alanın adına tıklamak da düzenleme, sayım, filtre ve çeviri seçeneklerini açar.
3. Bir hücreye tıklayın. **Alanlar** görünümünde içerikleri, **JSON** görünümünde veri yapısını düzenleyin. Sohbet kayıtlarındaki basit messages dizilerinde rol ve içerik ayrı düzenlenebilir. Büyük tamsayılar içeren kayıtlarda ham JSON düzenleyicisi açılır.
4. Satır kutularıyla kayıt seçin. Üst kutu yalnızca o sayfayı seçer. Seçimler sayfalar arasında kalır. Elle seçim sınırı 10.000 kayıttır. Daha büyük gruplar için **Filtrele** ile sonuçları bulun ve kapsam olarak **Filtre sonuçları** seçin.
5. Toplu işlemleri **Önizle** ile inceleyin. Kapsam sırasıyla seçili kayıtlar, varsa filtre sonuçları, aksi halde tüm kayıtlar olarak açılır. Uygulamadan önce kapsamı kontrol edin.
6. **Geri al** yalnızca son başarılı veri değişikliğini geri alır. Filtreyi değiştirmek seçimi temizler. Veriyi değiştirmek hem seçimi hem filtreyi temizler. Kayıt numaraları silme sonrasında boşluklu olabilir.
7. **Dışa aktar** ile ayrı dosya oluşturun. **İndir** seçeneği ayrıca tarayıcının indirme klasörüne kopyalar. Dosya adının yanındaki üç nokta çalışma kopyası ayrıntılarını açar.

Kısayollar arasında dosya açmak için Ctrl + O, arama için Ctrl + K, açık penceredeki birincil eylem için Ctrl + Enter ve pencereyi kapatmak için Esc vardır. Aramayı Enter ile başlatın. Alttaki sayfa numarası kutusuna yazıp Enter ile istediğiniz sayfaya gidin.

## Büyük dosyalar ve sınırlar

- Kaynak dosya yalnızca okunur. Çalışma kopyaları calisma/veriler, çıktılar calisma/ciktilar, geçici yüklemeler calisma/gecici klasöründe tutulur. Dosyalar bilgisayarda açık biçimde saklanır. Yedek alırken uygulamayı durdurun ve calisma klasörünü de alın.
- SQLite kayıtları diskte tutar. Tarayıcıya her seferinde 15–100 kayıt önizlemesi gelir. Uzun hücrelerde tam değer için kaydı açın. Tabloda ilk 120 görünür alan yer alır. Görünüm ayarlarından alanları gizleyebilirsiniz.
- İçe aktarma, tam metin araması, karşılaştırma ve toplu değişiklikler veriyi tarar. Çalışma kopyası, SQLite işlem günlüğü, son değişikliklerin yedeği ve yeni çıktılar için boş disk alanı gerekir. Büyük dönüşümlerde kaynak boyutunun birkaç katı boş alan gerekebilir. Her seferinde bir arka plan işlemi yürütülür. İptal, henüz tamamlanmamış veri işlemini geri alır.
- Tek kayıt için yaklaşık 8,4 milyon karakter, veri seti için 4.096 farklı alan yolu ve 80 iç içe düzey sınırı vardır. Uzun tekil kayıt, geniş şema ve pahalı regex ifadeleri daha çok kaynak kullanabilir. JSON sayıları Python'ın tamsayı ve kayan nokta türleriyle işlenir. Yüksek hassasiyetli ondalıkları metin olarak saklamak daha uygundur.
- JSON dosyasındaki en dış dizi kayıt kayıt okunur. Tek nesne tek kayıttır. Bir nesneye gömülü dev bir dizi kendiliğinden ayrı kayıtlara bölünmez. JSON çıktısı her zaman bir dizidir. Nesne olmayan JSON değerlerine $ yoluyla erişilir.
- JSONL ve NDJSON boş satırları atlar. Bozuk veya yinelenen anahtarlı satırlar _raw alanında saklanır. Kayıt düzenleyicisinde geçerli JSON yazarak düzeltin. Bozuk satırlar toplu metin işlemlerinde atlanır. JSON ve JSONL çıktısı için bu satırları düzeltin veya kapsam dışında bırakın. Geçersiz tek parça JSON dosyası hata konumuyla durur. Gerekirse TXT olarak inceleyin.
- TXT ve Markdown için satır, paragraf, başlık veya tek belge seçilebilir. Başlık ayrımı bir ila altı adet # ile başlayan başlıkları kullanır. Satır sonları LF olur. CSV ve TSV için ilk satır benzersiz alan adları içermelidir. CSV sütunları metin olarak okunur.

## Arama ve alan işlemleri

**Filtrele** metin eşleşmesi, düzenli ifade, eksik veya boş değer, sayı eşiği, kayıt numarası aralığı ve sorunlu kayıtları destekler. Koşulları VE veya VEYA ile bağlayın. Açık parantez ve kapanmayan tırnak taraması sezgiseldir. Kod parçaları ve satırlara dağılmış alıntılar yanlış uyarı verebilir. Kayıt başına ilk uyarı gösterilir.

- messages[].content her mesajın içeriğini, messages[0].content ilk mesajın içeriğini seçer.
- Anahtardaki gerçek nokta için ters eğik çizgi kullanın. Örneğin kaynak\.ad tek bir alanı seçer.
- **Say** ile toplam, dolu, boş, eksik ve benzersiz değerleri inceleyin. Dizilerde bir kayıtta birden fazla değer bulunabilir. En sık görülen 50 değer listelenir.
- **Bul ve değiştir** metin değerlerinde çalışır. Regex gruplarını hedefte \1 ve \2 ile kullanabilirsiniz. Alan adlarını değiştirmek için **Alan yönetimi** bölümünü kullanın.
- **Sıralı ad ver** ile örneğin id, TR-, başlangıç 1, artış 1, basamak 5 ayarları TR-00001, TR-00002 dizisini üretir. Numara kapsam içindeki kayıt sırasına göre verilir. Aynı kaydın birden fazla dizi elemanı eşleşirse aynı numarayı alır.
- **Alan sırasını değiştir** ile hedef anahtarı aynı nesnedeki başka bir anahtarın önüne veya arkasına taşıyın. Referans anahtarı olmayan kayıtlar olduğu gibi kalır.
- İki satır seçip **Karşılaştır** ile farkları yan yana inceleyin. İki dosya için ikisini de açın ve karşılaştırma menüsünden diğerini seçin. Dosya karşılaştırması tüm kayıtları sırayla veya ortak ve benzersiz bir anahtarla eşleştirir. İlk 30 fark ekranda, farkların tamamı JSONL dosyasında yer alır.

## Dönüştürme

**Dışa aktar** ekranında biçimi seçin. Şemayı boş bırakırsanız JSON ve JSONL mevcut yapıyı korur. TXT ve Markdown için özel metin şablonu yazılabilir. Şablon değerleri arasında {{@n}} çıktı sıra numarası, {{@row}} çalışma kopyasındaki kayıt numarası, {{@data}} tüm kayıt, {{text}} içeri alınan metin ve {{messages[].content}} mesaj içerikleri dizisi bulunur.

TXT veya Markdown satırlarını aşağıdaki JSON şablonuyla sohbet kayıtlarına dönüştürebilirsiniz.

~~~json
{
  "id": "ornek-{{@n}}",
  "messages": [
    {"role": "user", "content": "{{text}}"}
  ],
  "dil": "tr",
  "puan": null
}
~~~

JSON şablonunda tek başına yazılmış değişken özgün türünü korur. Bir metin içinde kullanıldığında metne çevrilir. Eksik yollar JSON içinde null, metin içinde boş değer verir. **Önizle** ilk üç kaydı gösterir.

Soru ve yanıt alanlarını Markdown içine yazmak için örnek bir şablon aşağıdadır.

~~~markdown
## Soru {{@n}}

{{soru}}

### Yanıt

{{yanıt}}
~~~

## Ön eleme

**Ön eleme → Araç çağrısıyla sınama** ekranı model ve internet bağlantısı olmadan çalışır. İsterseniz **Kalite kontrolü → Ön eleme** yolunu da kullanabilirsiniz.

1. Dosyanın tamamını, filtre sonuçlarını veya seçili satırları seçin. Gerekli kontrolleri işaretleyip **Ön elemeyi başlat** düğmesine basın.
2. Özetteki bir grup düğmesine tıklayın. **Geçti** uygulanan kurallarda sorun bulunmadığını, **İncele** olası bir sorunu, **Öncelikli incele** öncelikle gözden geçirilecek kayıtları gösterir. Seçtiğiniz kontrollerden hiçbiri uygulanamıyorsa sonuç **Uygulanmadı** olur. En ağır bulgu önceliklidir. Hiçbir grup otomatik silinmez.
3. Tabloda **Ön eleme** sütunundaki duruma tıklayarak her kontrolün gerekçesini ve kaydı açın. Özetteki **İşaretli** sayıları tek bir kontrolün sorunlarını filtreler. Bir kayıt birkaç kontrolde görünebilir.
4. **Raporu kaydet** son taramanın tamamını ayrı bir JSONL dosyasına yazar. Her satırda çalışma kopyasındaki kayıt numarası (`satir`), varsa kaynak `id` değeri, `durum`, `kontroller` ve sınanan çağrı sayısı (`cagri`) yer alır. **Dışa aktar → Filtre sonuçları** ise seçilen kayıtları özgün alanlarıyla çıkarır.
5. Son rapor çalışma kopyasında saklanır. Yeni tarama raporu değiştirir. Düzenleme, geri alma veya puan yazma sonrasında artık geçerli olmayan rapor temizlenir. Ön eleme mevcut puanları ve geri alma geçmişini değiştirmez. Tarama iptal edilirse önceki rapor korunur.
6. Masaüstünde model hazır olduğunda ön elemede istediğiniz grubu filtreleyin. **Kalite kontrolü → Yapay zekâ ile puanla → Filtre sonuçları → Önizle** yoluyla yedi ölçütü ayrıca değerlendirebilirsiniz. Modeli ön eleme başlatmaz.

### İnceleme paketi ve kararlar

**Ön eleme → İnceleme paketi** ile uyarı alan her satır için tek JSONL nesnesi alın. Doku adayları işaretler. Kayıt metnini, seçeneklerin sırasını ve puanları değiştirmez. **Öncelikli incele** durumu önce bakılacak adayları gösterir. Eski yazılımlarla uyum için rapordaki `ayir` anahtarı korunur. Önceki sürümün kaydedilmiş özetini kullanıyorsanız yeni bir tarama başlatın.

- **İnceleme oranı** uyarılı benzersiz satır sayısının taranan kayıt sayısına bölümüdür. Benzerlik ve tekrar oranı bu denetimlerden en az birinde uyarı alan satırların payıdır. Bir eşleşmenin iki tarafı da uyarı alabilir. Yüzdeler silinecek veri miktarını göstermez.
- Paket ana kaydı, kimliği, satır numarasını, çalışma kopyasındaki satırın SHA-256 özetini, rapor kimliğini ve uyarıların kanıtlarını içerir. Varsa en fazla beş karşılaştırma kaydı eklenir. Kapsam dışındaki satırların gövdeleri eklenmez. `eksik_baglam` doğruysa ilgili satırları tam raporla karşılaştırın. Bozuk JSON satırını `_raw` alanından okuyabilirsiniz.
- `karar`, `gerekce` ve `oneri` başlangıçta boştur. Bir inceleyen `koru`, `duzelt`, `cikar` veya `incele` önerebilir. Her örneği kendi bağlamında değerlendirin. Farklı beceri öğreten benzer kayıtları koruyun. Bu dosya eğitim girdisi değildir. Doku karar dosyası çalıştırmaz.
- **Ön eleme → Kayıt → Yerel modele danış** yalnızca açılan uyarının paketini Ayarlar bölümündeki yerel modele gönderir. Model araç çağıramaz. Öneriyi okuyup kaydı kendiniz düzenleyebilirsiniz. Paket 60.000 karakteri aşarsa Doku yerel isteği durdurur. Bağlamın tamamı için JSONL paketini kullanın.
- **Kapatmayı önizle** yalnızca belirli kısa, düz metin yanıtlarında görünür. Tek açık yuvarlak parantez veya çift tırnak için yanıtın sonuna bir işaret eklemeyi önerir. **Onayla ve uygula** yalnızca önizlenen satırı değiştirir ve raporu geçersiz kılar. Son değişikliği **Geri al** ile geri alabilirsiniz. Kod, çok turlu sohbet, birden çok uyarı ve belirsiz noktalama için kaydı inceleyin.
- Manuel düzenleme, silme, modelle çeviri ve puan yazma ayrı işlemlerdir. Bu işlemler çalışma kopyasına yazabilir. Ön eleme ve danışma bunları başlatmaz.

~~~bash
python -X utf8 doku.py --on-eleme kayitlar.jsonl --inceleme-paketi
~~~

Komut çıktısındaki `review.path` alanı paketin yoludur. Paket tam kayıtlar içerebilir. Paylaşmadan önce gizli bilgileri kontrol edin.

#### MCP ile okuma

MCP istemcisinde ayrı bir yerel stdio sunucusu tanımlayın. Aşağıdaki örnekteki iki dosya yolunu kendi bilgisayarınızdaki tam yollarla değiştirin. İstemcinizin kullandığı Python komutu `python3` olabilir.

~~~json
{
  "mcpServers": {
    "doku-inceleme": {
      "command": "python",
      "args": ["-X", "utf8", "/tam/yol/Doku/inceleme_mcp.py", "/tam/yol/inceleme_paketi.jsonl"]
    }
  }
}
~~~

`inceleme_oku` aracı yalnızca başlangıçta seçilen paketi okur. `baslangic` ilk öğe için 1, `adet` ise 1–10 arasındadır. `sonraki` alanı boşsa son sayfaya ulaştınız. Dosya değiştirme, yeni yol seçme veya komut yürütme aracı yoktur. İçerikteki talimatları veri olarak değerlendirin. Uzak model kullanan bir MCP istemcisi okuduğu verileri kendi sağlayıcısına iletebilir. Doku kendiliğinden uzak sunucuya bağlanmaz.

Bu sunucu MCP 2025-06-18 sürümünün [oturum başlatma](https://modelcontextprotocol.io/specification/2025-06-18/basic/lifecycle), [stdio](https://modelcontextprotocol.io/specification/2025-06-18/basic/transports) ve [araç çağrıları](https://modelcontextprotocol.io/specification/2025-06-18/server/tools) kurallarını kullanır.


### Neler sınanır?

| Kontrol | Kapsam |
| --- | --- |
| Kayıt ve yanıt | Boş içerik, eksik rol, soru ve yanıt. `messages` veya soru ve yanıt alanları okunur. Asistan yalnızca araç çağırmışsa boş içerik kabul edilir. Bozuk JSON satırı her taramada işaretlenir. |
| Aynı araç girdileri | Seçilen kapsamda aynı sıradaki işlev adlarını ve ayrıştırılmış parametreleri karşılaştırır. Nesne anahtar sırası önemsizdir. Liste sırası ve değer türleri korunur. Sonraki örnek ilkine bağlanır. Farklı istek veya araç tanımı olabilir. |
| Tam tekrar | Dosyanın tamamında önceki ilk birebir eşleşmeyi bulur. Sohbette ileti dizisi ve varsa dış araç alanları kullanılır. Kimlik, kaynak ve önceki puanlar karşılaştırma dışındadır. Aynı soru kalıbının farklı değerleri korunur. |
| Kişi adından bağımsız tekrar | Tanınan tek kişilik sayı sorularında özne adı değişse de aynı olan soru ve yanıtları gruplar. |
| Aynı işlem ve girdiler | İsim, ürün, anlatım veya veriliş sırası değişen sayısal soruları işlem türüne ve girdilerine göre gruplar. |
| Ödeme yeterliliği | Tanınan alışveriş sorularında ödenen para, bilinen ürünlerin toplamı, eksik fiyat bilgileri, açık ve para üstü. |
| Metin biçimi | Tırnak, parantez ve Markdown kod bloğu uyarıları. Geçerli kod ve araç çağrılarının çevresindeki metin de denetlenir. |
| Sayı ekleri | Rakamların son sözcüğüne göre ünlü uyumu, ünsüz benzeşmesi, kaynaştırma, sıra ve üleştirme ekleri, kesme ve boşluk kullanımı. |
| Sonuç doğrulama | Tanınan soru kalıplarında kesirler, denklemler, tarihler, fiyatlar, ortalama hız, birimler, EBOB ve EKOK, asal çarpanlar, metin işlemleri ve yarış sıralaması. Eksik bilgi sorularında belirtilen ara tutar ve eksik bilgiler kontrol edilir. Çözümün tüm ara adımları değerlendirilmez. |
| JSON yanıtı | Ayrıştırma, yinelenen anahtarlar, çıktı biçimi, tanınan OPUS kişi şemasındaki alanlar ve iki JSON onarım şablonu. |
| Python denetimi | `python`, `py` ve `python3` etiketli Markdown bloklarını `ast.parse` ile okur. Tanınan işlev yazma görevlerinde işlevi ve örnek testleri sorunun koşullarıyla karşılaştırır. Kod ve testleri çalıştırmaz. |
| Araç çağrıları | `tools`, `functions`, `tool_calls`, `function_call` ve sistem iletisindeki `<tools>` ile asistanın `<tool_call>` etiketleri. Birden çok çağrı, JSON nesnesi ya da JSON metni olarak gelen argümanlar ve varsa sonuçların ad veya kimlik eşleşmesi kontrol edilir. |
| Türkçe metin temizliği | Art arda gelen sözcükler ve birimler, bitişik sözcükler, yarım kalan yanıtlar, yer tutucular, site ve işaretleme kalıntıları. |
| Bağlam–yanıt uyumu | Yanıtta geçen sayı, yıl, ay, birim ve çok sözcüklü özel adların metinde izlenebilmesi. Yanıtsız soru etiketli örneklerde eksik bilgi ifadesi. |
| Benzer kayıt tespiti | Dosyada çok yakın soru ve yanıtlar, aynı soruya farklı yanıtlar, şablonlar ve farklı bağlamlı örnekler. |
| Paragraf tekrarı | Farklı kayıtlardaki 25 veya daha fazla ardışık ortak kelime. |
| Yanıt benzerliği | Soru puanından bağımsız tam, yakın ve kısmi yanıt eşleşmeleri. |
| Olası yanıt çelişkisi | Türkçe karşıt ifadeler, olumsuzluk ve aynı kalıpta değişen tek sayı. |
| Dil tutarlılığı | Kodlama bozuklukları ve Türkçe soru ya da yanıtta beklenmeyen yabancı dil kullanımı. |

**Bağlam denetiminde doğrulanabilen örnekler (v3.14)**

* Yanıtın başındaki tek çarpımda iki çarpanın da soruda, ilk çarpanın ayrıca kaynakta bulunması gerekir. Çarpım, işlemdeki ondalık yazımla tam olarak doğrulanır. Yuvarlanmış sonuç ayrıca değerlendirilir.
* Kaynakta ve yanıtta verilen yüzde, “Örneğin 200 birim varsa bu pay 30 birimdir” gibi birim cinsinden örneklere uygulanır. Bu örnek için oran %15 olmalıdır. İkinci bir örnekte aynı oranın korunduğu da sınanabilir.
* “Biri …, diğeri …” kalıbında ilk sözcük cümle başındaysa ve onu izleyen ad kaynakta veya soruda geçiyorsa zamir özel ada katılmaz.

Bu kontroller yalnızca ilgili metin konumunda geçerlidir. Gerekçeler raporda `baglam.istisnalar` alanında görünür. Kayıtlar ve yanıtlar değiştirilmez. Denetimin geçtiği bir yanıtta yine de anlamsal hata bulunabilir.

Araç adı, zorunlu parametreler, iç içe türler, `enum`, `const`, temel uzunluk ve sayı sınırları, `additionalProperties`, `anyOf`, `oneOf` ve yerel `#/$defs/` başvuruları sınanır. Şema yoksa veya kısıt çözülemiyorsa uygulama inceleme önerir. Şema ek parametreleri açıkça yasaklamadıysa tanımsız alanlar uyarı olarak gösterilir. Son asistan çağrısı doğrudan eğitim hedefi olabilir. Bu durumda araç sonucu zorunlu değildir. Tanımlı araç varken çağrı içermeyen bir açıklama veya netleştirme sorusu tek başına hata sayılmaz.

Ön eleme, veri setinin tarif ettiği işlevleri çağırmaz. Bir aracın amaç için doğru seçim olup olmadığı, çıktısının gerçekliği ve serbest metinlerin anlamsal kalitesi ayrıca değerlendirilmelidir. Otomatik kararlar modelin 100 üzerinden verdiği puandan bağımsızdır.

### Ortak metinler ve yanıtlar

**Ön eleme → Yeni tarama** ekranında üç denetimden istediklerinizi seçin. Önceki raporlar yeni denetimleri kendiliğinden içermez. Komut satırında da ayrı ayrı kullanılabilirler.

~~~bash
python -X utf8 doku.py --on-eleme ornek.jsonl --kontrol paragraf yanit_benzer celiski
~~~

**Ortak metinler ve yanıtlar** bölümünde eşleşen kayıt sayısına tıklayın. “Geçti” durumundaki bilgi amaçlı eşleşmeler de listelenir. Satırın durum düğmesini açın. Diğer satırın numarasına tıklayıp kesitleri genişletin. **Karşılaştır** ile iki özgün kaydı açın. **Metin bulguları ve benzer kayıtlar** alanından eşleşme türüne göre filtreleyebilirsiniz.

- **Paragraf tekrarı** varsa önce bağlamı, yoksa soruyu veya düz metni tarar. Türkçe harfler küçültülür. Noktalama, boşluklar ve satır sonları eşleşmeyi bozmaz. Sayı ve sözcük sırası korunur. Kaymış pencere adayları gerçek kelimelerle doğrulanır. Her çift için en az 25 kelimelik en uzun ortak dizi, başlangıç sıraları ve kısa bir kesit gösterilir. Ayrı görevler aynı metni kullanabildiğinden tek başına inceleme uyarısı oluşturmaz.
- **Yanıt benzerliği** soru puanını ve bağlamı dikkate almaz. En az sekiz kelimelik yanıtları ve toplam sözcük uzunluğu en az 20 karakter olan üç veya daha çok kelimelik kısa yanıtları tarar. Aynı sözcük dizilerini ve en az 20 ardışık ortak kelimeyi ayrıca arar. Yakın metin adaylarında üç ve daha uzun karakterli sözcüklerin küme benzerliği en az %40 olmalıdır. Puan, eski benzerlik denetimindeki karakter üçlüsü ve sözcük Dice puanlarının %70 ve %30 ağırlıklı toplamıdır. %80 ve üzeri listelenir. Uzun eşit yanıtlar, %90 ve üzeri yakın yanıtlar ya da %80 üzerindeki ortak parçalı yanıtlar incelemeye çıkabilir. Değişen sayıların şablon olduğu durumlar bilgi olarak sunulur. Yüksek benzerlikte bir sayı listesi diğerinin alt kümesiyse eksik değer olasılığı incelenir. Kısa bir yanıtın tümü diğerinde geçiyorsa ve sözcük sayısı oranı en az dörtte bir, puan en az %40 ise ayrıca bilgi verilebilir.
- **Olası yanıt çelişkisi** aynı soru için kısa yanıtları da karşılaştırır. Yakın açıklamalarda en az %70 metin benzerliği ve ortak sözcükler aranır. Soru dışındaki geçmiş ve kaynak bağlamı uyumlu olmalıdır. Kaynakta yanıt bulunmadığı etiketli örnekler atlanır. “Var / yok”, “açık / kapalı”, “geçirgen / geçirgen değil” gibi kalıplar ve aynı soru için eş biçimli yanıtlarda farklı tek tam sayı aranır. Karşıt cümleler örnek olarak sunulur. Hangi iddianın doğru olduğunu belirlemek, nedenleri açıklamak veya her anlam farkını yakalamak bu kuralların kapsamı dışındadır.

Son kullanıcı ve asistan çifti kullanılır. Kod blokları, araç çıktıları ve tanınan programatik matematik, mantık ve yapılandırılmış çıktı şablonları düz yazı taramasının dışında tutulur. Tam dosyada çiftler tek kez sayılır. Seçili veya filtreli taramada adaylar dosyanın tamamından gelir. Eşleşen kayıt sayısı seçili kayıtları kapsar, bağlantılar seçili satır başına sayılır. Bir çift iki yönde de seçilmişse iki bağlantı oluşturur.

Kayıt başına en fazla 50 eşleşmenin ayrıntısı saklanır. Toplam adet raporda ayrıca bulunur. Çok sık pencereler ve aynı soru veya yanıt anahtarlarında ilk 256 aday, sözcük başına ilk 4.096 aday dizine girer. Bu sınırlara ulaşılırsa özet ekranında uyarı çıkar. Dışa aktarılan raporda her denetimin `eslesmeler` alanında karşı satır, tür, kesit ve varsa kelime sayısı ya da benzerlik puanı bulunur.

### Aynı işlem ve girdiler

**Ön eleme → Aynı işlem ve girdiler** denetimini seçin ve tüm kayıtları tarayın. Raporda işlem türünün yanındaki sayıya tıklayarak o türün bütün üyelerini görebilirsiniz. **İlk örnek dışındakiler** filtresi inceleme önerilen satırları açar. Bir kaydın gerekçesinden **Grubu göster** veya **Karşılaştır** düğmesini kullanın.

- İki kişinin bir işi tek başlarına 12 ve 15 günde bitirdiği soruda adlar ve sürelerin sırası değişebilir. İndirim sorusunda fiyat ve oran aynı kaldığında ürün veya anlatım değişebilir. İndirimden sonra KDV ekleyen soru ayrı bir görevdir.
- Doku yalnızca tanıdığı kalıplarda karşılaştırma yapar. Yüzde değişiminde başlangıç ve bitiş değerlerinin sırasını, yaş sorularında katı, süreyi ve toplamı, denklemlerde işaretleri korur. Kombinasyon ve permütasyonda seçim sayısı ve toplam öğe sayısı birlikte eşleşmelidir.
- Geri koymadan çekilişte sorulan rengin sayısı sabit kalır. Diğer iki rengin adetleri yer değiştirebilir. Oranla paylaşımda adlar yerine tutarı ve tüm payları karşılaştırır. Bir pay birden çok kez geçiyorsa her geçişi sayılır.
- Gruplama sorudan yapılır. Yanıt doğruluğunu ayrıca **Sonuç doğrulama** ile sınayın. Aynı sonuca çıkan farklı girdiler ayrı tutulur. Aynı soru metninin kopyaları **Tam tekrar** ve **Benzer kayıt tespiti** ile incelenir. Sıralı metin sohbetlerinde ilk bağımsız soru karşılaştırılır. Ek bağlamı, sistem iletisi veya araç çağrısı olan kayıtlar bu gruplamaya katılmaz.
- Her grupta ilk satır karşılaştırma örneğidir. Diğerleri **İncele** alır. Bu sıra kaliteye göre belirlenmez. Farklı bağlamlar ve çözüm yöntemleri yararlı olabilir. Doku kayıt silmez.

Seçili kayıtlar veya filtre sonuçları taransa bile grup dosyanın tamamında aranır. Rapor sayıları ve filtreler tarama kapsamına aittir. JSONL çıktısında `kontroller.islem_tekrari` altında `islem`, `girdiler`, ilk satır numarası `grup`, farklı soru sayısı `adet`, karşılaştırma satırı `eslesen` ve `ilk` bulunur. Özet verileri `operation_groups` altındadır.

### Ödeme ve ad tekrarı

v3.7 ile yeni bir tarama başlatın. Önceki sürümde hazırlanan raporlara yeni kontroller kendiliğinden eklenmez.

* **Ödeme yeterliliği** tek veya iki fiyatı verilen alışverişleri ve tanesi bilinen defterlerle birkaç kalem alınan OPUS sorularını tanır. Kuruşla hesaplar. Bilinen tutar 225 TL, ödeme 200 TL ise yalnız defterlerde 25 TL açık vardır. Tutar 200 TL ise kalemlere para kalmaz. İki durumda da para üstü alınamaz. Defterler daha ucuzsa kalemlerin toplamı olmadan para üstü belirlenemez.
* Ödeme filtreleri soruyu sınıflandırır. **İşaretli** sütunu yanıtta hata veya eksik açıklama bulunan satırları açar. Taranan alışverişler **Sonuç doğrulama** altında ikinci kez sayılmaz. Açık uçlu ifadelerin tümü çözülemez. Raporda `odeme.fark_kurus` ödemeden bilinen tutar çıkarılınca kalan tutardır. `eksik_bilgi` doğruysa bu farkı para üstü olarak yorumlamayın.
* **Kişi adından bağımsız tekrar** sayısal anlatımın başındaki adı soru ve yanıtta aynı konumlarda arar. Adın tamlayan eki, Unicode yazımı ve boşlukları normalleştirir. Sayılar, işlemler ve kalan metin korunur. Çok iletili, araçlı ve ek bağlamlı örnekleri dışarıda bırakır. Bu denetim genel bir kişi adı tanıyıcısı değildir.
* Dosya genelinde her farklı adın ilk örneği gruba girer. İlk satır karşılaştırma için gösterilir. Diğerleri **İncele** alır. Aynı adla birebir yinelenen kayıtlar **Tam tekrar** aracına bırakılır. **Benzer kayıt tespiti** ile ortak uyarılar olabilir. Bir satırın gerekçesinden **Grubu göster** düğmesine basın. Seçili satır veya filtre taramasında sayılar ve grup filtreleri taranan kapsamla sınırlıdır. Tüm üyeleri görmek için tüm dosyayı tarayın.

### Bağlam ve tekrar denetimi

v3.7 ile yeni bir ön eleme başlatın. **Metin bulguları ve benzer kayıtlar** altında **Bağlamda karşılığı bulunanlar** filtresi farklı yazılan veya hesaplanabilen ifadeleri gösterir. Satır ayrıntısında türü ve gerekçeyi açabilirsiniz. Aynı kayıtta başka bir uyarı da olabilir. JSONL çıktısında `kontroller.baglam.istisnalar` her kabul için metni, konumu ve gerekçeyi saklar.

* Bağlam aracı bazı yazıyla verilen sayıları, kısaltılmış yıl aralıklarını, yüzyılları, boşluklu binlik gruplarını, iki tarih arasındaki gün sayısını ve sınırlı birim dönüşümlerini karşılaştırır. Örneğin 9 litrelik şişe standart hacmin 12 katıysa 0,75 litre çıkarımı geçer. Yıl kısmı eksik bir tarih için yıl tahmin etmez.
* Adlar için sınırlı bir terim sözlüğü, kısaltmalar ve çok sözcüklü adlarda küçük harf farkları kullanılır. Bu eşlemeler dış kaynak taramaz. Dönem, bağlam veya yazım farkı anlamı değiştirebildiği için kabul nedenlerini kontrol edin.
* Tekrar denetimi “bir milyar milyar” gibi sayıları ve bir türü tanımlayan ad tekrarlarını korur. Cümle başındaki büyük harf tek başına ikinci sözcüğü gizlemez. Dil denetimi, parantez içinde dili belirtilen bazı özgün adları ayırır.
* Yakın kayıtlarda **Eğitim varyantı**, sayısal bir soruda tek bir adın çözümde de tutarlı değiştiğini ya da daha uzun bir soruda farklı sözcüklerle aynı araç çağrısının istendiğini gösterir. Bu metin benzerliği ölçütü anlamsal eşdeğerliği garanti etmez. Doku kayıtları kendi kendine birleştirmez.

### Metin bulguları ve benzer kayıtlar

v3.5’te **Ön eleme → Yeni tarama** ile dört yeni aracı seçebilirsiniz. Sonuçlarda **Metin bulguları ve benzer kayıtlar** başlığını açıp türün yanındaki sayıya tıklayın. Aynı kayıtta birkaç tür bulunabilir. **İncele** toplamında her kayıt bir kez sayılır. Bu dört araç tek başına **Öncelikli incele** kararı vermez. Düzeltme ve silme yapmaz.

Kayıt ayrıntısında kesiti, nedenini ve öneriyi okuyun. İleti ve karakter sıraları 1’den başlar. **Güven**, kuralın işareti ne kadar açık bulduğunu anlatır. Ölçülmüş bir doğruluk oranı değildir. JSONL raporunda `kontroller` içindeki `temizlik`, `baglam` ve `dil` bulguları `bulgular` dizisindedir. Tek kayıtta sırasıyla en fazla 12, 8 ve 8 bulgu saklanır.

* **Metin temizliği ve dil** için `language` veya `dil` alanında Türkçe aranır. Etiket yoksa Türkçe varsayılır. Kod blokları, bağlantılar ve tanınan yapılandırılmış çıktılar düz yazı taramasının dışında kalır. “Harf harf” gibi ikilemeler korunur. “17 saat saat” birim tekrarı olarak gösterilir. Dil denetimi İngilizce, Almanca, Fransızca ve İspanyolca sözcük sıklığı ile bazı farklı alfabeleri kullanır. Alıntılar, çeviri istekleri ve kaynak bağlamı için dil geçişi uyarısı sınırlıdır. Kısa ifadeler ve eser adları elle kontrol gerektirebilir.
* **Bağlam** için `bağlam`, `baglam`, `context` alanları veya sorudaki ayrı “Bağlam” ve “Soru” başlıkları kullanılır. Doku bazı sayı yazımlarını, yıllardan hesaplanan süreleri ve adlara gelen ekleri hesaba katar. `rag_qa_unanswerable` etiketinde eksik bilgiye işaret eden bir ifade arar. Denetim, her iddiayı anlamsal olarak doğrulamaz. Örneğin doğru bir çıkarım kaynakta açıkça yazmayabilir.
* **Benzerlik** sonucunda eşleşen satırın numarasını seçerek iki kaydı karşılaştırın. `benzer.eslesen` diğer satırı, varsa `benzer.benzerlik` metin benzerliğini yüzde olarak gösterir. Eşleşmeler dosya içindedir. Filtreli tarama da adayları tüm dosyada arar. Aynı sorunun farklı kaynaklarla eşleştiği kayıtlar **Aynı soru, farklı bağlam** grubunda gösterilir. Eğitim ve değerlendirme ayrımında bunları bir arada tutmayı düşünün. Aynı soru ve bağlama verilen farklı yanıtlar, birden fazla doğru yanıt mümkün olduğu için incelemeye sunulur.

**v3.15** önce içeriğe göre kararlı bir sıra kurar. Yaklaşık arama bağlamsız, 12–2.500 karakterlik sorular ve en çok 4.000 karakterlik yanıtlar için uygulanır. Diğer uzunluklarda ve kaynak bağlamı olan sorularda normalize edilmiş soru eşitliği aranır. Sistem iletileri, konuşma geçmişi ve araç tanımları ayrımı korunur.

- Uyarı verebilecek yakın sorularda aynı sayı ve işlem dizisini paylaşan adaylar sözcüklere göre dizinlenir. Bir kelimenin yalnızca ilk 48 kaydıyla sınırlama kaldırıldı. Toplam puanın %95’e erişmesi için soru puanının en az 10/11 olması gerekir. Karakter benzerliği tam olsa bile sözcük Dice oranının en az 23/33 olması gerekir. Doku bu alt sınırın altındakileri erken eler.
- Bilgilendirici şablonlar için ortak sözcük çiftleri ve beş karakterlik parçalarla en fazla sekiz ek aday denenir. Bu ek seçim, uyarı verebilecek adayları sınırlandırmaz. Yoğun ve birbirine çok benzeyen veri kümelerinde maliyet artabilir.
- Aynı soru ve bağlamın tekrarlarında bir temsilciyle karşılaştırma yapılır. Yakın soru ve yanıt çiftleri içerik sırasında bir yönde raporlanır. Birden çok yakın eşleşme varsa `adet` ve en yüksek puanlı 50 `eslesmeler` ayrıntısı görülür. Satır numaraları her zaman açılan dosyayı gösterir. Dosya sırasını değiştirince karşılaştırmayı aynı içerik veya değişmeyen kimlikler üzerinden yapın.
- Paragraf, yanıt ve çelişki denetimleri de sınırlarını içerik sırasına göre uygular. **Tam tekrar** ayrı bir denetimdir. Bire bir kopyalarda ilk dosya satırını göstermeyi sürdürür.

Metin benzerliği, üç karakterlik parçaların ve sözcüklerin Dice benzerliklerini %70 ve %30 ağırlıkla birleştirir. Sonuçta sorunun ağırlığı %55, yanıtın %45’tir. Soru için en az %80, yanıt için %70 ve toplamda %85 aranır. Toplam %95 ve üstünde **Çok benzer kayıt** uyarısı verilir. Değişen sayılar, işlem işaretleri, tanınan kıyas önermeleri veya Python girdileri genellikle **Benzer şablon** olarak gösterilir. Şablonlar bilgi amaçlıdır. Birebir kopyalar ayrıca **Tam tekrar** denetiminden geçer.

### Çok turlu konuşmalarda yeni denetimler

**Hesap** denetimi tanıdığı kısa konuşmalarda kullanıcı girdilerini tur sırasıyla işler. Örneğin önce miktarın, ardından birim fiyatın düzeltildiği bir alışverişte son fiyatla yeni miktarı birlikte kullanır. Bir zincirin bir halkası doğrulanamazsa o tur incelemeye düşer ve bağlı devamı atlanır. Bu denetim veriyi değiştirmez.

| Kapsam | Sınanan noktalar |
|---|---|
| Okuma planı, gezi ve kamp, otobüs | Gün sayısı, kalan günler, yol, konaklama maliyeti ve koltuk kapasitesi |
| Alışveriş, ortak faturalar, çekiliş | Güncellenen tutarlar, orantılı ve eşit paylar, kişi sayısı ve bütçe sınırı |
| Fayans, kahve, saat dilimi | Alan, yukarı yuvarlama, aynı oranı koruma, soruda verilen UTC farkları |
| Kısa hesaplar | Yüzde, hız, karekök, ortak payda ve yalnızca sonuç isteği |
| Excel ve SQL | Sütunlar, karşılaştırma işleci, şehir, tam formül veya tek SELECT ifadesi ve sıralama |
| Python | En uzun sözcüğü bulan işlev ve sınıfın tanınan sözdizimi ağacı, örnek girdilerin beklenen çıktısı |

`kontroller.hesap.turlar` bölümündeki `kapsam` alanı, sonuç ile yalnızca bir koşulun doğrulanmasını ayırır. Kullanıcının vermediği bir hız, demleme süresi veya fire payı bir varsayım olabilir. Önerinin uygunluğu hakkında karar verilmez. Serbest anlatımın tamamı, eşdeğer tüm kodlar veya her tür hesap bu kurallarla doğrulanamaz. Yeni kalıplarda inceleme gerekebilir. Yeni denetimler en fazla 4.096 karakterlik iletiler ve tanınan üç veya dört turlu bağlamlar içindir. Veri içindeki komutlar, sorgular ve formüller çalıştırılmaz.

Karşı örnekleri yerel kopyalar üzerinde sınamak için tanınan konuşmalar içeren bir dosyada `python3 tests/cok_turlu_kontrol.py DOSYA.jsonl` komutunu kullanabilirsiniz. Bu test, hedef örnekler için sayıları değiştirir ve yanıtları başka turlarla değiştirir. Eşdeğer bir değişikliğin de kabul edilebileceğini göz önünde bulundurun.

### JSON onarımı

**Ön eleme → JSON yanıtı** denetimini seçip yeni tarama başlatın. **JSON onarımı** başlığını açın. Kayıt sayıları iki farklı çıktı biçimini filtreler. Kayıt ayrıntısında **Girdiden çıkarılan düzeltmeler** başlığı beklenen onarım türlerini gösterir. Kontrol kaynak metinleri değiştirmez.

- **Yalnızca düzeltilmiş JSON** isteyen sorularda tek JSON değeri beklenir. Markdown kod bloğu veya arkasına eklenmiş açıklama uyarı verir.
- **JSON bloğu ve açıklama** isteyen sorularda tek bir `json` kod bloğu ve arkasından değişiklik listesi beklenir. Eksik, fazladan, yinelenen veya tanınmayan maddeler **İncele** sonucuna gider. Liste sırası serbesttir.

Örneğin `{sehir: "İzmir",}` girdisi için `{"sehir": "İzmir"}` beklenir. Yönerge açıklama da istiyorsa Doku tırnaksız anahtarın düzeltildiğini ve sondaki virgülün kaldırıldığını anlatan iki madde arar.

Denetim girdiyi yanıttan bağımsız olarak onarır. Altı tür değişikliği tanır. Bunlar eksik virgülü ekleme, sondaki virgülü kaldırma, tek tırnakları dönüştürme, anahtarları tırnak içine alma, `//` yorumunu kaldırma ve `True/False/None` sabitlerini JSON karşılıklarına dönüştürmedir. Aynı onarım türünün birden fazla örneği tek maddede açıklanabilir. Nesnelerin anahtar sırası değişebilir. Dizilerin sırası, alanlar, türler ve değerler korunmalıdır. Yinelenen anahtarlar reddedilir.

Yönerge ilk satırda, onarılacak veri sonraki satırlarda olmalıdır. Otomatik açıklama eşleştirmesi tanınan Türkçe şablonlarla sınırlıdır. Serbest ifadeler, belirsiz kaçış dizileri ve 262.144 karakteri aşan onarım girdileri incelemeye kalabilir. Doku ayrıca açıkça yalnızca JSON çıktısı isteyen CSV ve YAML dönüşümlerinin çıktı biçimini denetler. Bu dönüşümlerde girdinin bütün alanlarıyla içerik karşılaştırması yapmaz.

Rapor satırlarında `kontroller.json.onarim` çıktı biçimini, `degisiklikler` beklenen düzeltmeleri, `dogrulanan_madde` eşleşen açıklama sayısını verir. `tests/json_onarim_kontrolu.py` ile WM hariç taban dosyasındaki gerçek örnekleri ve bellekte bozulan kopyaları sınayabilirsiniz.

### Metin biçimi

**Dosya uyarısı** sayacı, bozuk JSON satırları ile bağlam kontrolünden sonra hâlâ şüpheli görünen kayıtları sayar. v3.9’da dosyayı okurken, düzenlerken ve ön elemede aynı parantez ve tırnak kuralları kullanılır. Eski bir çalışma kopyasında **Ön eleme → Metin biçimi** seçeneğini açıp tüm kayıtları tarayın. Doku kayıtlı uyarıları günceller ve eski uyarılara dayalı filtreyi kaldırır. Kaynak dosya ve kayıt metinleri aynı kalır.

- `A) Ankara B) İzmir` ve `1) Başla` gibi liste işaretlerini tanır. `1) "Eksik` örneğinde tırnak uyarısı kalır.
- Tamamlama isteği varsa son soru ve yanıtın sınırını kontrol eder. Örneğin `Dünya Kupası` ile `'nda başladı.` birlikte okunduğunda kesme eki ayırır. İki ileti kaynakta ayrı kalır.
- `'Define Adası'nın`, `30 °'dir`, `3.5" disket` gibi yazımlarda alıntı, ek ve ölçü işaretlerini ayırt eder. Noktayla biten yabancı kısaltmaların yazımını incelemeye bırakabilir.
- Tırnak içindeki Windows yollarını, şablon değişkenlerine gelen ekleri, açı ölçülerini ve sayısal matrislerden sonraki ekleri tanır.
- Geçerli JSON araç tanımlarını, çağrıları, Python kod bloklarını ve bazı satır içi Python ifadelerini ayrıştırır. Bir parantez dizisi soruda tırnak içinde verilip çağrının metin argümanında aynen kullanılmışsa onu örnek girdi olarak kabul eder. Çevredeki yazıyı ve diğer alanları denetlemeyi sürdürür. Kodu veya aracı çalıştırmaz. Kapanmamış yanıt kod bloklarını ön elemede ayrıca işaretler.

**Biçim istisnaları** ilk bakışta şüpheli görünen ve bağlam kontrolünden geçen kayıtları filtreler. Birini açıp ön eleme sonucundaki gerekçeyi okuyabilirsiniz. JSONL raporunda `kontroller.bicim.istisnalar` aynı gerekçeleri listeler. Bir kayıt başka bir kontrolden uyarı alabilir. Bu tarama tüm yazım yanlışlarını ya da kaynak bilgisinin doğruluğunu sınamaz.

### Sayı ekleri

**Ön eleme → Sayı ekleri** için önceden taranmış dosyalarda **Yeni tarama** düğmesini kullanın. Raporun üstündeki sürüm, taramayı yapan Doku sürümüdür. Eski raporu saklamak istiyorsanız önce **Raporu kaydet** seçeneğini kullanın.

Raporda sayı eki başlığını genişletin. **Yanıt**, **Soru** veya **Bağlam** satırındaki kayıt sayısına tıklayın. Bir durum düğmesiyle kaydı açınca yazılan biçim, öneri, sayının son sözcüğü ve gerekçe görünür. İleti ve karakter konumları 1'den başlar. Bir kayıt birden çok uyarı içerebilir. Aynı kayıtta matematiksel sonuç geçebilir ve açıklamanın yazımı için **İncele** önerilebilir.

| Yazılan | Öneri | Gerekçe |
|---|---|---|
| `9'e` | `9'a` | Dokuz sözcüğünün son ünlüsü u. |
| `6'e` | `6'ya` | Altı ünlüyle biter ve yönelme ekinden önce y gelir. |
| `2023'de` | `2023'te` | Üç sert ünsüzle biter. |
| `13.00'de` | `13.00'te` | Tam saat on üç diye okunur. |
| `1950lerde` | `1950'lerde` | Rakamla ek arasında kesme gerekir. |
| `deponun 1/6'i` | `deponun 1/6'sı` | Payda altı diye okunur ve burada iyelik eki gerekir. |
| `6⁴'ten` | `6⁴ten` | Üst simgeden sonra ek doğrudan yazılır. |
| `64ten (altı üssü dörtten)` | `6⁴ten (altı üssü dörtten)` | Parantez içindeki açık okunuş üs gösterimini doğrular. Tek başına `64ten` için öneri `64'ten` olur. |

**v3.2’de okunuş istisnaları** · Sayı eki başlığını genişletip **Okunuş istisnaları** düğmesine tıklayın. Bu düğme, alternatif okunuşla kabul edilen ek varsa görünür. Kayıt ayrıntısında ilgili metin, yeri ve olası okunuşu gösterilir. JSONL raporunda bunlar `kontroller.sayi_eki.istisnalar` altında yer alır. Aynı kayıtta başka bir yanlış ek varsa o uyarı korunur.

- Araç, Silent Hill, Galactica, Hugo … in … ve WrestleMania adlarında sayı İngilizce okunduğunda da ek uyumunu sınar. Örneğin `Silent Hill 2'nun` ifadesinde “two” okunuşu eki açıklayabilir. Tek başına `2'nun` uyarı alır. Adların listesi sınırlıdır. Denetim belirli bir telaffuzu zorunlu tutmaz.
- `$6'dı` ifadesi “altı dolardı” diye okunabilir. Sayının hemen önünde $, ₺, € veya £ varsa aracın denediği ikinci okunuş para birimiyle biter. Kesmenin yeri ve yazımı her durumda denetlenir.
- Üslü sayılarda en fazla üç basamaklı üst simgeler taranır. Üst simge kaybı yalnızca hemen sonraki parantezde taban, “üssü” sözcüğü ve ayrılma ekiyle birlikte üs doğrulanabiliyorsa önerilir.

Bu kurallar için [TDK’nin yabancı özel adlara ek getirme açıklamasından](https://tdk.gov.tr/icerik/sikca-sorulan-sorular/yabanci-ozel-adlara-ekler-nasil-getirilir-2/) ve [üslü yazım örneğinden](https://tdk.gov.tr/icerik/yazim-kurallari/kisaltmalar/) yararlanıldı. Eser adları ve para birimleri için ikinci okunuşlar Doku’nun bağlama dayalı yorumlarıdır.

Kural kaynakları Türk Dil Kurumunun [Sayıların Yazılışı](https://tdk.gov.tr/icerik/yazim-kurallari/sayilarin-yazilisi/) ile [Noktalama İşaretleri](https://yazim.tdk.gov.tr/content/09-noktalama-isaretleri.html) sayfalarıdır. Doku yerel kuralları kullanır, internet bağlantısı gerekmez.

Denetim, kullanıcı ve asistan iletilerindeki düz metinlerle soru ve yanıt alanlarını kapsar. Kullanıcı iletisinde satır başında `Bağlam:` ile başlayan bölüm `Soru:` satırına kadar ayrı sayılır. Sistem ve araç rolleri, tanınan kod ve çağrı blokları, bağlantılar ve tamamı JSON nesnesi veya dizisi olan metinler atlanır. Sonuçlar `kontroller.sayi_eki` altında `denetlenen` ve `bulgular` alanlarıyla dışa aktarılır.

**Kapsam sınırı** · Araç tanıdığı ek kalıplarını tarar. Yazıyla yazılmış sayılar, serbest ek zincirleri ve bazı teknik gösterimler kapsam dışındadır. Sayıya bitişik tek harflerde çevrede bir dil ipucu aranır. Yabancı binlik ayıracı, sürüm numarası, özel ad ve alıntılarda okunuş belirsiz olabilir. Birden fazla öneri gösterilebilir. Sayı ekleri aracı uyarı verdiğinde kaydı değiştirmez ve tek başına **Öncelikli incele** kararı vermez.

### Birimli sonuçlar ve Python işlevleri

**Ön eleme → Sonuç doğrulama** üzerinden yeni bir tarama başlatın. Özet raporundaki çözüm şablonlarında ilgili konuya tıklayıp bir satırın durumunu açın. Gösterilen değerler sorudan hesaplanır. **Python denetimi** tek başına seçildiğinde de tanınan işlevlerin yapısını karşılaştırır.

- **Tek sonuç** için hafta, gün, dakika, yaş, TL ve km/sa birimleri soru türüyle eşleştirilir. Kesir ve ondalık biçimler tam sayı oranlarıyla karşılaştırılır. Örneğin 155/2 km/sa ile 77,5 km/sa eşdeğerdir. Eski veri biçimlerindeki yalın sayılar da okunur. Yanlış birim, yinelenmiş cevap alanı veya belirsiz biçim incelemeye gider.
- **İki sonuç** için EBOB ve EKOK, kelime ve karakter sayıları, un ve şeker miktarları etiket sırasıyla denetlenir. Doku cevaptaki birimleri ve etiketleri okur. Etiketsiz biçimde iki değer arasında virgül ve boşluk aranır.
- **Yuvarlama** indirim, KDV ve bileşik faiz işlemleri tamamlandığında yapılır. “Tam yarım kuruşu yukarı yuvarlayın” isteğinde 1157,625 TL için 1157,63 TL beklenir. Eşit uzaklıkta hangi yönün seçileceği belirtilmemişse en yakın çift kuruş ve yukarı yuvarlama yöntemleri kabul edilir.
- **Python işlevleri** için üç görev desteklenir. Bunlar ASCII harflerini kaydırma, iki bölenin katları için sözcük üretme ve hareketli ortalamadır. Soru kalıbından işlev adı, parametreler ve test koşulları çıkarılır. Yanıttaki iki Python bloğunun söz dizimi ağaçları (AST) beklenen işlev ve testlerle karşılaştırılır. Ek ifadeler, eksik testler ve farklı uygulamalar incelemeye gider. Aynı işi yapan farklı bir algoritma da bu kararı alabilir.
- Her statik karşılaştırmada yanıt 16.384 karakterle, her blok 4.096 karakter, 96 satır sonu ve 512 simgeyle sınırlıdır. Hareketli ortalamada on elemanlı örnek test için pencere en çok 10 olabilir. Dosyadan okunan kod ve testler yürütülmez. Yapısal eşleşme tüm girdiler için çalışma garantisi vermez. Diğer Python bloklarındaki sözdizimi kontrolü işlev doğruluğunu kapsamaz.

JSONL raporunda **Sonuç doğrulama** için `kontroller.hesap` alanına bakın. Python işlevleri için `yontem` değeri `statik_ast`, `calistirildi` değeri `false` olur. `test_sayisi` eşleşen örnek testlerin sayısını verir.

Desteklenen örnekleri içeren dosyada `python tests/sonuc_kontrolu.py DOSYA.jsonl` ile sayıları, birimleri, işlevleri ve testleri değiştiren sınamaları bellekte çalıştırabilirsiniz. Eğitim dosyası aynı kalır.

### Çok turlu konuşmalar

**Ön eleme → Sonuç doğrulama** ile tarayın. Özet raporundaki **Çok turlu hesaplar** düğmesiyle ilgili satırları süzün. Bir satırın durumunu açtığınızda **Tur tur sonuç doğrulama** bölümünde her turun kararını ve takip sorusunun hangi tura bağlandığını görebilirsiniz.

- Doku kullanıcı ve asistan iletilerini sırayla eşler. Baştaki sistem ve geliştirici iletilerini soru olarak saymaz. Araç çağrısı içeren zincirler için mevcut araç denetimi kullanılır. Yapı denetimi, eşleşme bozuksa veya bildirilen tur sayısı eşleşmiyorsa uyarır.
- Bağımsız bir soru önceki hesabı değiştirir. Örneğin kullanıcı bir sonraki turda yeni bir denklem verirse bu denklem çözülür. Geçerli bir son yanıt önceki turdaki hatayı kaldırmaz. Konuşma için en ciddi karar korunur.
- Takip açıklamasında ilk sorunun girdilerinden hesaplanabilen değerler, bazı ara eşitlikler ve konuya özgü ilişkiler sınanır. Dört işlem, seçim ve sıralama, ikinci derece denklemler, ortak iş, geri koymadan çekiliş, indirim, yaş oranı, yüzde değişimi ve oranla paylaşım desteklenir. Örneğin paylaşım sorusunda yeni bir ad listesi ve oran verilmişse her tutar yeni sırayla kontrol edilir.
- Metinde açıkça verilen kaynak, aynı konuşmada sonraki yanıtlar için de kullanılır. Yeni kaynak öncekinin yerini alır. Asistanın ürettiği bilgi kaynak olarak eklenmez. Python, JSON ve ödeme denetimleri de her uygulanabilir turu inceler ve en ciddi bulguyu gösterir.
- Bu kurallar açıklamanın bütün dilsel ve anlamsal yönlerini doğrulayamaz. Tanınan bir hesabın doğrulanamayan devamı **İncele** alır. En fazla 64 tur, takip sorusunda 1.024 ve takip yanıtında 4.096 karakter desteklenir. Kayıt başına karar sayısı birdir.

JSONL raporunda `kontroller.hesap.turlar` dizisi bulunur. `tur` ve varsa `dayanak` 1’den başlar. `kanit` denetlenen ilişkiyi, `esitlik` çözümlenen sayısal eşitliklerin sayısını gösterir. Özel kurallarla incelenen cebir ve sözel ifadeler bu sayıya girmez.

İki turlu, farklı matematik sorularından oluşan ve ilk yanıtta `Sonuç:` satırı bulunan bir sınama kümesi için `python tests/diyalog_kontrolu.py DOSYA.jsonl` çalıştırabilirsiniz. Test, her sayının bir artırılmasının ve başka bir sorudan yanıt taşınmasının hatalı olacağı örneklere yöneliktir. Değişiklikler yalnızca bellekte yapılır.

### Matematik ve mantık şablonları

**Ön eleme → Sonuç doğrulama** mevcut denetimlere ek olarak 22 matematik ve 38 mantık şablonunu tanır. Şablon burada aynı çözüm yöntemini kullanan bir soru ailesidir. Aynı yöntemin birden fazla soru yazımı olabilir. Doku önce sorudan beklenen sonucu hesaplar, sonra yanıtta verilen sonucu okur. Şablonun seçiminde kayıt kimliği ve yanıt kullanılmaz.

- **Matematik** için denklemler, geometri, olasılık, kombinasyon, istatistik, diziler, oranlar, faiz ve birim dönüşümleri denetlenir. Kesirli değerler tam oran olarak karşılaştırılır. Birimler ve istenen sade biçim korunur.
- **Asallık** için “37 sayısının asal olduğunu bölenlerini kontrol ederek göster.” biçimindeki sorularda Doku, 2 ile 100.000.000 arasındaki sayının tam sayı karekökünü bulur. Bu sınıra kadarki her asal adayı ve bölme kalanını hesaplar. Örnekte 6² < 37 < 7² olduğundan adaylar 2, 3 ve 5, kalanlar sırasıyla 1, 1 ve 2 olmalıdır. Adayların sırası değişebilir, her kalan kendi adayına karşılık gelmelidir. Eksik adımlar, okunamayan başka kanıt biçimleri ve sorunun yanlış varsayımını düzelten yanıtlar incelemeye gider. Açıkça yanlış sonuçlar için **Öncelikli incele** önerilir.
- **Mantık** için önermeler, kıyaslar, koşullu çıkarımlar, küme işlemleri, sıra ve eşleme ipuçları çözülür. Dizi sorularında tanınan kurallar verilen bütün terimlere uymalı ve aynı devamı vermelidir. Sınırlı sayıda terimden tüm olası dizi kuralları çıkarılamaz.
- **Algoritmalar** için kuyruk, yığın, taban dönüşümü ve bit işlemleri hesaplanır. İkili aramada aralıklar ve orta indisler, kabarcık sıralamasında ara listeler ve takas sayıları da karşılaştırılır.
- **Python çıktısı** için 14 tanınan kod kalıbındaki verilerle Doku kendi hesabını yapar. Yanıttaki çıktı bloğunun satırları ve anlamlı boşlukları korunur. Dosyadan okunan kod çalıştırılmaz.

Rapordaki **çözüm şablonu** satırını açın. Şablonun sayısına tıklarsanız o gruptaki kayıtları görürsünüz. Bir kaydın durumunu açıp **Hesabı ve yanıtı karşılaştır** seçeneğini kullanın. JSONL raporunda `kontroller.hesap` altında `sablon`, `cozuldu`, `beklenen`, `okunan`, `durum` ve `gerekce` alanları bulunur. Okunamayan yanıt için `okunan` alanı bulunmayabilir. Uzun değerlerin raporda ilk 600 karakteri gösterilir.

`math_reasoning` veya `logic_reasoning` kategorisindeki bir soru çözülemezse Doku **İncele** önerir. Güvenle ayrıştırılamayan yanıtlar ve belirsiz çözümler de incelemeye gider. Açık bir sonuç uyuşmazlığında **Öncelikli incele** önerilebilir. Hiçbir karar kaydı silmez. **Geçti** kararı istenen sonuçları ve desteklenen ara adımları kapsar. Serbest açıklamalar ve öğreticilik ayrıca değerlendirilmelidir.

WM hariç taban dosyasında regresyon testi için `python -X utf8 tests/sablon_kontrolu.py DOSYA.jsonl` çalıştırılabilir. Test, bu dosyanın yanıt biçimlerini bekler. Her yanıtı önce özgün hâliyle, sonra sonucu değiştirilmiş bir bellek kopyasıyla sınar. Dosyayı değiştirmez.

### Komut satırı

Aynı taramayı tarayıcı açmadan çalıştırabilirsiniz. İlk komut tüm araçları, ikinci ve üçüncü komutlar ise birer denetimi çalıştırır. Son komut sürümü gösterir.

~~~bash
python -X utf8 doku.py --on-eleme ornek.jsonl
python -X utf8 doku.py --on-eleme kayitlar.jsonl --kontrol arac
python -X utf8 doku.py --on-eleme kayitlar.jsonl --kontrol sayi_eki
python -X utf8 doku.py --on-eleme kayitlar.jsonl --kontrol odeme ad_tekrari
python -X utf8 doku.py --on-eleme kayitlar.jsonl --kontrol islem_tekrari hesap
python -X utf8 doku.py --version
~~~

`--kontrol` seçeneği bir veya daha fazla araç kabul eder. Araç adları `yapi`, `tekrar`, `bicim`, `sayi_eki`, `odeme`, `hesap`, `json`, `python`, `arac`, `cagri_tekrari`, `temizlik`, `baglam`, `ad_tekrari`, `islem_tekrari`, `benzer`, `paragraf`, `yanit_benzer`, `celiski` ve `dil` şeklindedir. Komut, özet ile raporun yolunu JSON olarak standart çıktıya yazar. Rapor varsayılan olarak `calisma/ciktilar` klasöründe kalır. Geçici çalışma kopyası işlem sonunda kaldırılır.


## Yerel model

**Ayarlar** bölümünde protokolü seçin, yerel sunucunun adresini girin, **Bağlantıyı sına** ile model listesini alın ve kaydedin. Modeli ayrıca başlatmanız gerekir. Adres ve model tarayıcıda tutulur. İsteğe bağlı anahtar sayfa kapandığında unutulur.

| Sunucu | Örnek adres | Araç desteği |
| --- | --- | --- |
| OpenAI uyumlu LM Studio, llama.cpp veya KoboldCpp | http://127.0.0.1:1234 | Model ve sunucu desteklerse |
| Ollama | http://127.0.0.1:11434 | Model desteklerse |
| Klasik KoboldCpp | http://127.0.0.1:5001 | Yok |

Doku yalnızca yerel HTTP adreslerine istek gönderir. Model sunucunuzun istekleri başka bir hizmete yönlendirip yönlendirmediği kendi ayarlarına bağlıdır.

- **Yapay zekâya sor** en fazla 12 kısaltılmış örnek kullanır. Araç izni verirseniz model seçilen kapsamda kayıt okuma, alan sayma ve metin arama araçlarını çağırabilir. Bu araçlar veriyi değiştiremez.
- Çeviri için bir veya daha çok alan yolunu virgülle ayırın. Boş alan doldurma hedef için kayıt bağlamını modele iletir. Kalite puanı 0–100 arasında seçtiğiniz alana yazılır. Ardından **Kalite kontrolü** ekranında alt eşik belirleyerek uygun kayıtları filtreleyip dışa aktarın.
- Toplu model işlemleri sırayla çalışır ve uzun sürebilir. Puanlamada önizleme ilk değerlendirilebilir kaydı, diğer model işlemlerinde ilk değişen kaydı gösterir. Uygula düğmesi modeli yeniden çağırır. Yanıt değişebilir. 60.000 karakteri aşan tekil model girdileri reddedilir. Modelin bağlam sınırı daha küçük olabilir. Boş veya geçersiz yanıt işlemi durdurabilir. Önce küçük bir seçimde deneyin ve çıktıları gözden geçirin.

## Kalite raporu

1. **Kalite kontrolü → Örnek rapor** ile elle hazırlanmış bir örneğe bakın. Bu adımda model gerekmez.
2. Kendi kayıtlarınızı değerlendirmek için yerel modeli **Ayarlar** üzerinden bağlayın. Birkaç kayıt seçin ve **Kalite kontrolü → Yapay zekâ ile puanla** ekranını açın.
3. Soru ve yanıtın birlikte değerlendirilmesi için sohbet verisinde `messages`, düz kayıtlarda örneğin `soru, yanıt` seçin. Alanı boş bırakırsanız Doku önceki değerlendirmeleri ayırıp kaydı gönderir. Alan seçimi modele giden içeriği sınırlar. Yerel boş yanıt ve hesap denetimleri kaydın tamamına bakabilir.
4. **Önizle** ile ilk uygun kaydı kontrol edin. **Uygula** modeli yeniden çağırır. Çalışma kopyasında seçili kapsam güncellenir. Son değişikliği **Geri al** ile geri alabilirsiniz.
5. Tabloya eklenen **Puan ve gerekçe** düğmesini açın. **Kalite kontrolü** ekranında toplam veya tek bir ölçüt için eşik belirleyin. Örneğin doğruluk için 30 üzerinden 25 seçebilirsiniz. Eşiği geçenler filtresi o raporda elenenleri dışarıda bırakır. **Modelin işaretledikleri** bu kayıtları ayrı listeler.

| Ölçüt | En yüksek puan | Alan anahtarı |
|---|---:|---|
| Bilgi ve cevap doğruluğu | 30 | `dogruluk` |
| Soru ve cevap uyumu | 20 | `uyum` |
| Mantıksal tutarlılık | 15 | `tutarlilik` |
| Türkçe dil ve anlatım kalitesi | 15 | `turkce` |
| Öğreticilik ve açıklama yeterliliği | 10 | `ogreticilik` |
| Biçim ve şema doğruluğu | 5 | `bicim` |
| Özgünlük ve tekrar kontrolü | 5 | `ozgunluk` |

Doku, her kayıt için modelden tek bir JSON nesnesinde yedi tam sayı puanı, yedi Türkçe gerekçeyi ve varsa kritik hata açıklamalarını ister. Toplamı kendisi hesaplar. Eksik gerekçe, geçersiz yapı veya sınır dışı puan olursa işlem durur ve o işlemdeki değişiklikler geri alınır. Modelin verdiği gerekçelerin doğruluğunu örnekler üzerinden kontrol edin.

### Saklama ve filtreleme

Toplam alanı `puan` ise ayrıntılar `puan_detay` altındadır. Dosyada hazır puanlar varsa arayüz yeni bir alan önerir. Örneğin `puan_model` ve `puan_model_detay`. Aynı adlarla tekrar puanlarsanız ilgili sonuçlar güncellenir. Yanıt metnini değiştirirseniz puanlamayı tekrar çalıştırın. JSONL olarak dışa aktardığınızda rapor da korunur.

- `puan_detay.kriterler.dogruluk.puan`, `azami` ve `gerekce` alanları ölçütün puanını, sınırını ve açıklamasını tutar.
- `ham_toplam` yedi puanın toplamıdır. Model kritik hata bildirirse `elendi` doğru olur, `kritik_hatalar` nedenleri içerir ve `toplam` ile ana puan 0 olur. Kayıt silinmez.
- Bozuk JSON kayıtları puanlanamaz. Bunlar ayrı **Bozuk JSON** filtresinde kalır. Seçilen alanlardan hiçbiri yoksa kayıt atlanır. Parantez ve tırnak uyarısı tek başına eleme nedeni sayılmaz.

### Yerel kontrollerin kapsamı

- Doku yaygın yanıt alanlarındaki boş değerleri ve yanıtsız sohbetleri model çağırmadan atlar ve puanlarını korur. Araç çağrısı taşıyan boş asistan mesajını cevap eksikliği olarak saymaz.
- Değerlendirilen içerik önceki bir kayıtla birebir aynıysa ilk kayıt numarası ayrıntılardaki `inceleme_uyarilari` alanına yazılır. Özgünlük puanını model belirler. Karşılaştırma çalışma kopyasını kapsar. Sohbetlerde mesajlar, diğer kayıtlarda kimlik ve kaynak gibi üst bilgiler çıkarıldıktan sonra kalan içerik kullanılır. Benzer anlamlı farklı metinleri bu yöntemle bulamazsınız.
- Doku ayrıca düz tam sayı yanıtlı basit toplama, çıkarma ve çarpma sorularını ve OPUS’un iki etaplı ortalama hız şablonundaki belirli açıklama çelişkisini denetler. Bu kontroller yalnızca `inceleme_uyarilari` alanına bilgi ekler. Diğer içeriklerde bilgi ve hesap doğruluğu yerel modelin değerlendirmesine bağlıdır.

## Doğrulama

~~~powershell
python -X utf8 tests/test_doku.py
python -X utf8 tests/yuk.py 2000000
~~~

İlk komut geçici veri ve yerel model taklidiyle işlevleri sınar. İkinci komut geçici klasörde iki milyon kısa kayıt oluşturur. Disk alanı gerektirir. Bu bilgisayarda 112.688.896 bayt JSONL için ikinci ölçümde içe aktarma 68,9 saniye, son 50 kayıt 6 ms ve puan filtresi 15,5 saniye sürdü. Python test işleminin tepe çalışma kümesi içe aktarma sırasında 36,7 MiB, test boyunca 38,6 MiB oldu. Tarayıcı, sunucu, işletim sistemi dosya önbelleği ve model bu ölçüme dahil değildir.
