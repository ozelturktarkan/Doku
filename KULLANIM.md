# Doku • Yerel veri atölyesi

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
- Toplu model işlemleri sırayla çalışır ve uzun sürebilir. Önizleme ilk değişen kaydı gösterir. Uygula düğmesi modeli yeniden çağırır. Yanıt değişebilir. 60.000 karakteri aşan tekil model girdileri reddedilir. Modelin bağlam sınırı daha küçük olabilir. Boş veya geçersiz yanıt işlemi durdurabilir. Önce küçük bir seçimde deneyin ve çıktıları gözden geçirin.

## Doğrulama

~~~powershell
python -X utf8 tests/test_doku.py
python -X utf8 tests/yuk.py 2000000
~~~

İlk komut geçici veri ve yerel model taklidiyle işlevleri sınar. İkinci komut geçici klasörde iki milyon kısa kayıt oluşturur. Disk alanı gerektirir. Bu bilgisayarda 112.688.896 bayt JSONL için ikinci ölçümde içe aktarma 68,9 saniye, son 50 kayıt 6 ms ve puan filtresi 15,5 saniye sürdü. Python test işleminin tepe çalışma kümesi içe aktarma sırasında 36,7 MiB, test boyunca 38,6 MiB oldu. Tarayıcı, sunucu, işletim sistemi dosya önbelleği ve model bu ölçüme dahil değildir.
