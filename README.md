<div align="center">
  <img src="web/logo.svg" alt="" width="68">
  <h1>Türk Veri İşleme Dokusu</h1>
  <p><strong>Türkçe Verileri Türk Halısı Dokur gibi İlmek ilmek dokuyun.</strong></p>
  <p>v3.15 &nbsp; · &nbsp; 19 yerel denetim &nbsp; · &nbsp; Python 3.11+ &nbsp; · &nbsp; Ek paket gerektirmez</p>
</div>

![Kilim desenli şerit](tanitim/dokuma.svg)

**[v3.15 ZIP paketini indir](paket/Turk-veri-isleme-dokusu-v3.15.zip?raw=1)** · [Kullanım rehberi](KULLANIM.md) · [Sürüm notları](SURUM-NOTLARI.md) · [Eski sürümler](Eski%20Sürümler/README.md)

Bir eğitim dosyasında aynı soru farklı kişi adlarıyla kaç kez sorulmuş? İkinci yanıtta verilen sayı ilk turdaki hesapla tutarlı mı? Kaynak metinde bulunmayan bir tarih yanıta nereden girmiş?

**Doku**, Türkçe metinleri ve sohbet verilerini bilgisayarınızda tarar. Şüpheli kayıtları gruplar, ilgili satırları yan yana incelemenizi sağlar ve bir kaydın neden işaretlendiğini gösterir. Ön eleme sırasında metinler, puanlar ve seçenek sırası korunur. Hangi örneğin kalacağına siz karar verirsiniz.

![Türk Veri İşleme Dokusu’nun örnek kayıtları gösteren veri tablosu](tanitim/tablo.jpg)

## v3.15’te neler değişti?

- **Karıştırınca aynı eşleşmeler.** Yakın soru ve yanıtlar içeriklerine göre karşılaştırılır. Özellikle kalabalık soru kalıplarında ilk sıraya gelen örnekler diğerlerini dışarıda bırakmaz.
- **Çok turlu denetim.** Fiyat, tarih, süre veya katılımcı sayısı değişirse Doku tanıdığı görevlerde ilgili değerleri yeniden hesaplar. Excel, SQL ve Python örneklerini çalıştırmadan inceler. Doğrulayamadığı turu ve gerekçeyi gösterir.
- **Sınanabilen kısmı görme.** Bir tarife önerilen kahve oranı seçimdir. Doku, sonraki iki kişilik ölçünün bu oranla tutarlı olup olmadığını kontrol eder. Raporda bu ayrımı görebilirsiniz.

## İlk taramanızı yapın

1. ZIP paketini çıkarın. Windows’ta **BASLAT.bat** dosyasına çift tıklayın. Linux veya macOS’ta proje klasöründen aşağıdaki komutu çalıştırın.

   ```bash
   python3 -X utf8 doku.py --open
   ```

2. [Yerel uygulamada](http://127.0.0.1:8787/) ilk açılışta gelen [24 örneği](ornek.jsonl) kullanın. Kendi verileriniz için **Dosya aç** düğmesine tıklayın.
3. **Ön eleme → Tüm kayıtlar → Ön elemeyi başlat** yolunu izleyin. Bir sonuç grubuna tıkladığınızda tablo yalnızca o gruptaki satırları gösterir.
4. Satırdaki **İncele** etiketini açın. Gerekçeyi okuduktan sonra **Kaydı aç** ile düzenlemeye geçebilir veya **İnceleme paketi** ile adayları dışa aktarabilirsiniz.

| Denetimleri seçin | Sonuçları filtreleyin |
|---|---|
| [![Kapsam ve denetim seçimi](tanitim/denetimler.jpg)](tanitim/denetimler.jpg) | [![24 kaydın gerçek tarama raporu](tanitim/rapor.jpg)](tanitim/rapor.jpg) |

## Bir uyarının izini sürün

Örnek dosyada **21 kayıt geçti**, **2 kayıt incelemeye** ve **1 kayıt öncelikli incelemeye** ayrıldı. Dosya açılışında görülen iki biçim uyarısına, tarama sırasında bir boş yanıt eklendi.

| Kayıt | Doku’nun bulduğu | İncelerken yapılabilecek işlem |
|---|---|---|
| `TR-006` | Işık yılı yanıtında 38. karakterde açılan parantez kapanmıyor. | Yaklaşık değerin nerede bittiğini kontrol edip parantezi kapatın. |
| `TR-016` | Minyatür sorusunun başındaki tırnak açık. | Alıntı amaçlanmadıysa baştaki işareti kaldırın. |
| `TR-021` | “Çiy nasıl oluşur?” sorusunun yanıt alanı boş. | Doğrulanmış bir yanıt ekleyin veya kaydı eğitimden ayırın. |

![Koyu temada altıncı kaydın gerekçesi ve her denetimin sonucu](tanitim/inceleme.jpg)

## Doku neyi karşılaştırıyor?

| Denetim alanı | Nasıl çalışır? |
|---|---|
| **Türkçe yazım ve yapı** | Bozuk satırları, eksik yanıtları, tırnakları, parantezleri ve sayı eklerini tarar. Kod blokları, ölçü işaretleri ve cümle tamamlama görevlerini bağlamıyla değerlendirir. |
| **Tekrar ve çeşitlilik** | Tam kopyaların yanında ortak paragrafları, farklı sorulara verilen aynı yanıtları ve kişi adı değişse de girdileri aynı kalan işlemleri gruplar. |
| **Kaynağa bağlılık** | Sayı, tarih, birim ve adların verilen belgede karşılığı olup olmadığını araştırır. Aynı soruya farklı kaynaklar verildiğinde iki örneğin de yararlı olabileceğini gözetir. |
| **Hesap ve çok turlu sohbet** | Tanıdığı işlemleri yeniden hesaplar. “Peki nasıl buldun?” gibi takip sorularında ilgili turun girdilerini kullanır. Desteklenmeyen işlemleri incelemeye bırakır. |
| **JSON, Python ve araç çağrıları** | JSON yapısını, araç adlarını ve parametreleri denetler. Desteklenen Python örneklerini sözdizimi ağacı üzerinden inceler. Veri içindeki kodu ve araçları çalıştırmaz. |

[19 denetimin kapsamı](KULLANIM.md#neler-sınanır) · [Benzerlik ölçütleri](KULLANIM.md#ortak-metinler-ve-yanıtlar) · [Çok turlu konuşmalar](KULLANIM.md#çok-turlu-konuşmalar)

### Kaynak metindeki hesabı doğrulama

Belgede bir payın **%15** olduğu yazıyor. Yanıt, “Örneğin 200 birim varsa bu pay 30 birimdir.” diyor. Doku bu örnekte 200 × 15 / 100 işlemini doğrular ve gerekçesini rapora ekler. Sonucu **31** olarak değiştirirseniz kayıt incelemeye düşer. Aynı yanıtın başka bir cümlesinde kaynaksız bir sayı bulunursa o sayı ayrıca değerlendirilir.

**Geçti**, uygulanan denetimlerin bir sorun bulmadığı anlamına gelir. Açık uçlu yanıtların doğruluğunu değerlendirmek için kaynak metni ve rapordaki kanıtları da okuyun.

## Terminalden kullanın

```bash
# Tüm denetimleri çalıştır ve inceleme paketini hazırla
python3 -X utf8 doku.py --on-eleme ornek.jsonl --inceleme-paketi

# Yalnızca tekrar, benzerlik ve olası çelişkileri tara
python3 -X utf8 doku.py --on-eleme ornek.jsonl --kontrol tekrar benzer paragraf yanit_benzer celiski
```

Komutun JSON çıktısındaki `report.path` tam raporu, `review.path` ise istenmişse inceleme paketini gösterir. [Komut satırı rehberinde](KULLANIM.md#komut-satırı) diğer denetim adlarını bulabilirsiniz.

## İnsan ve model incelemesi

- **İnceleme paketi** uyarı gerekçesini, asıl kaydı ve varsa ilgili örnekleri bir araya getirir. [Salt okunur MCP aracı](KULLANIM.md#mcp-ile-okuma) bu paketi sayfa sayfa sunar.
- **Yerel modele danış** seçtiğiniz örnek için bir görüş alır. Öneri, kayda kendiliğinden uygulanmaz. [Yerel model ayarları](KULLANIM.md#yerel-model) bölümünde Ollama, KoboldCpp ve OpenAI uyumlu yerel sunucular anlatılır.
- **Kapatmayı önizle** yalnızca uygun kısa yanıtlarda tek bir kapatma işareti önerir. Uygulamadan önce değişikliği görebilirsiniz.

## Dosyalarınız nerede kalır?

JSONL, NDJSON, JSON, TXT, Markdown, CSV ve TSV dosyalarını açabilirsiniz. Doku, kaynak dosyayı korur ve yerel SQLite kopyasında çalışır. Çalışma kopyaları `calisma/veriler/`, dışa aktarılan dosyalar `calisma/ciktilar/` altında tutulur. Çalışma kopyaları şifrelenmez. Raporlar tam kayıt içerebildiği için paylaşmadan önce içeriklerini kontrol edin.

Sunucuyu kapatmak için Windows’ta **DURDUR.bat**, terminalde `python3 -X utf8 doku.py --stop` kullanın.

<details>
<summary><strong>Dosya dönüşümü, testler ve performans ölçümleri</strong></summary>

## Örnek dönüşüm

Bir TXT dosyasını satırlara ayırarak açın. **Dışa aktar** ekranında JSONL seçin ve aşağıdaki şemayı kullanın. Her satır için bir sohbet kaydı üretilir.

```json
{
  "id": "tr-{{@n}}",
  "messages": [
    {"role": "user", "content": "{{text}}"}
  ]
}
```

Ters yönde dönüştürmek için TXT veya Markdown çıktısı seçip metin şablonuna `{{messages[0].content}}` yazın. İlk üç sonucu **Önizle** ile kontrol edebilirsiniz.

## Test ve performans

```bash
python -X utf8 tests/test_doku.py
python -X utf8 tests/yuk.py 2000000
```

İlk komut geçici verilerle işlevleri ve yerel model bağlantılarını sınar. İkinci komut isteğe bağlı bir yük testidir. İki milyon kısa sentetik JSONL kaydıyla yapılan bir Windows ölçümünde 112,7 MB dosya 68,9 saniyede içe aktarıldı. Son 50 kaydın okunması 6 ms sürdü. Python test işleminin tepe bellek kullanımı 38,6 MiB oldu.

Bu ölçüm tarayıcıyı, ayrı HTTP sunucusunu, model sürecini ve işletim sisteminin dosya önbelleğini kapsamaz. Sonuçlar donanıma, kayıt boyutuna ve şemaya göre değişir.

</details>
