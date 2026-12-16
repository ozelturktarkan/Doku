<img src="web/logo.svg" width="56" alt="Doku logosu">

# Doku v3.7 · Türkçe metin ve veri kalitesi denetimi

**[Doku v3.7’yi indir (ZIP)](https://github.com/ozelturktarkan/Doku/releases/download/v3.7/Doku-v3.7.zip)** · [Sürüm notları](https://github.com/ozelturktarkan/Doku/releases/tag/v3.7)

**Doku**, büyük veri setlerini kendi bilgisayarınızda inceleyip düzenleyebileceğiniz Türkçe bir web uygulamasıdır. JSONL dosyalarını satır satır, JSON dizilerini kayıt kayıt okur. Çalışma kopyasını SQLite'ta tutar ve tarayıcıya yalnızca görüntülediğiniz sayfayı gönderir.

**Python 3.11+** · **Ek paket gerektirmez** · **JSONL, NDJSON, JSON, TXT, Markdown, CSV ve TSV**

[Kullanım rehberi](KULLANIM.md) · [Örnek veri](ornek.jsonl) · [Testler](tests/test_doku.py) · [Eski sürümler](Eski%20Sürümler/README.md)

## Hızlı başlangıç

1. [Doku-v3.7.zip](https://github.com/ozelturktarkan/Doku/releases/download/v3.7/Doku-v3.7.zip) dosyasını indirin ve arşivi çıkarın. `doku.py` dosyasının bulunduğu `Doku-v3.7` klasörünü açın.
2. Windows'ta **BASLAT.bat** dosyasını çift tıklayın. Komut satırını tercih ediyorsanız proje klasöründe aşağıdaki komutu çalıştırın.
3. Tarayıcıda [127.0.0.1:8787](http://127.0.0.1:8787/) adresini açın. İlk açılışta 24 örnek kayıt gelir.

```bash
python -X utf8 doku.py --open
```

Durdurmak için Windows'ta **DURDUR.bat** dosyasını açın veya `python -X utf8 doku.py --stop` komutunu çalıştırın.

## İlk deneme

Örnek veri setinde **Kalite kontrolü → Sorunları göster** adımlarını izleyin. İki kayıtta bilerek açık bırakılmış bir parantez ve bir tırnak bulacaksınız. Kaydı açıp düzeltin, ardından **Geri al** ile son değişikliği geri alın.

| Yapmak istediğiniz işlem | Doku'da nasıl yapılır? |
| --- | --- |
| Bir alandaki değerleri saymak | **Alan yönetimi → Say** ile benzersiz değerleri, sıklıkları, boş ve eksik alanları inceleyin. |
| İç içe alanlarda aramak | **Filtrele** ekranında `messages[].content` yolunu seçin. Metin, regex ve sayı koşullarını VE veya VEYA ile birleştirin. |
| Toplu düzenleme yapmak | **Bul ve değiştir** ile seçili kayıtları, filtre sonuçlarını veya tüm dosyayı değiştirin. Önizlemede örnekleri karşılaştırın. |
| Alanları düzenlemek | Anahtarları taşıyın, yeniden adlandırın, kaldırın veya `TR-00001` biçiminde sıralı kimlikler üretin. |
| Farkları incelemek | İki satırı yan yana açın veya iki dosyayı sıra numarasına ya da benzersiz bir alana göre karşılaştırın. |
| Yerel model kullanmak | Seçili alanları Türkçeye çevirin, eksikleri doldurun veya yedi ölçütü ayrı puanlayıp her puanın gerekçesini inceleyin. |

## Modelsiz ön eleme

**v3.7’de [ödeme ve ad tekrarı](KULLANIM.md#ödeme-ve-ad-tekrarı)** denetimleri eklendi. Alışverişte ödenen paranın bilinen ürünlere yetip yetmediğini görebilirsiniz. Bir sayı sorusu ile yanıtında yalnızca kişi adı değiştiğinde Doku grubu birlikte gösterir. **Grubu göster** düğmesiyle üyeleri inceleyebilir veya iki satırı yan yana karşılaştırabilirsiniz. Hiçbir üye kendiliğinden silinmez.

**v3.6’da [bağlam ve tekrar denetimi](KULLANIM.md#bağlam-ve-tekrar-denetimi)** bazı tarih, sayı, çeviri ve yazım farklarını açıklar. **Metin bulguları ve benzer kayıtlar** bölümündeki **Bağlamda karşılığı bulunanlar** ve **Eğitim varyantı** gruplarını kullanabilirsiniz. Değişen kişi adlarını, farklı ifadelerle istenen aynı araç çağrısını ve yinelenen metinleri karşılaştırabilirsiniz.

**v3.5’te [Metin bulguları ve benzer kayıtlar](KULLANIM.md#metin-bulguları-ve-benzer-kayıtlar)** bölümünde Türkçe metin temizliği, bağlam–yanıt uyumu, benzer kayıt tespiti ve dil tutarlılığı sonuçlarını bulabilirsiniz. Uyarı türünü seçin, ilgili metni ve gerekçeyi okuyun. Benzer kayıtları yan yana karşılaştırabilirsiniz. Aynı sorunun farklı bağlamlarla kullanıldığı örnekleri ve benzer şablonları da ayrı gruplarda görebilirsiniz. Bu araçlar kayıtları değiştirmez.

**v3.4’te [JSON yanıtı](KULLANIM.md#json-onarımı)** iki onarım biçimini ayırt eder. Yalnızca düzeltilmiş JSON istendiğinde ek metni işaretler. Bir JSON kod bloğu ve ardından değişiklik listesi istendiğinde hem onarımı hem de açıklamayı sorudaki girdiyle karşılaştırır. Ön eleme raporundaki **JSON onarımı** bölümünden bu iki grubu ayrı ayrı filtreleyebilirsiniz.

**v3.3’te [Metin biçimi](KULLANIM.md#metin-biçimi)** liste işaretlerini, alıntılara gelen ekleri, ölçüleri ve iki iletiye bölünmüş devam metinlerini yeniden inceler. Raporda **Biçim istisnaları** düğmesiyle hangi uyarıların neden geçtiğini görebilirsiniz. Eski kayıtlar için yeni tarama başlatın.

**Ön eleme → Ön elemeyi başlat** ile on dört yerel denetim çalıştırabilirsiniz. Doku eksik yanıtları, tam tekrarları ve biçim hatalarını arar. Tanıdığı soruları yeniden hesaplar. JSON yanıtlarını, Python sözdizimini ve araç çağrılarının parametrelerini denetler. Verideki kod veya araçlar çalıştırılmaz.

**v3.2’de [Sayı ekleri](KULLANIM.md#sayı-ekleri)** bazı yabancı eser adlarında ve para tutarlarında ikinci bir okunuşu da sınar. **Okunuş istisnaları** filtresinde hangi ekin neden kabul edildiğini görebilirsiniz. Üslü sayılarda kesme işareti ve ek uyumu da denetlenir. Yanıt, soru ve bağlam uyarılarını ayrı ayrı filtreleyebilirsiniz. Doku’nun 60 çözüm şablonu ve isteğe bağlı yerel modelle puanlama özelliği korunur.

**Sonuç doğrulama** ile WM hariç taban verisindeki 60 matematik ve mantık şablonunu sınayabilirsiniz. Raporda **çözüm şablonu** satırını genişletin, bir şablonun kayıt sayısına tıklayın ve kayıt ayrıntısında **Hesabı ve yanıtı karşılaştır** bölümünü açın. Kapsam ve sınırlar [kullanım rehberinde](KULLANIM.md#matematik-ve-mantık-şablonları) açıklanmıştır.

**Geçti**, **İncele** veya **Ayır** düğmesiyle kayıtları filtreleyin. Durum sütunundaki gerekçeleri okuyun. **Raporu kaydet** ayrı bir JSONL dosyası üretir. Veriler ve model puanları korunur. Tarayıcısız kullanım için `python -X utf8 doku.py --on-eleme ornek.jsonl` komutunu deneyin. [Kapsam ve örnekler](KULLANIM.md#ön-eleme)

## Gerekçeli kalite raporu

**Kalite kontrolü → Örnek rapor** ile ölçütleri model bağlamadan görebilirsiniz. Kendi veriniz için bir yerel model bağlayıp **Yapay zekâ ile puanla → Önizle** adımlarını izleyin. Uygulama yedi puanı toplar. Kritik hata halinde kaydı silmeden eler ve ham puanı saklar. **Puan ve gerekçe** düğmesi kayıt raporunu açar. [Ölçütler, filtreler ve yerel denetimler](KULLANIM.md#kalite-raporu)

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

## Veriler ve yerel model

- Kaynak dosya korunur. Düzenlemeler `calisma/veriler/` altında, dışa aktarılan dosyalar `calisma/ciktilar/` altında tutulur. Bu klasörler Git kapsamı dışındadır.
- Çalışma kopyaları şifrelenmez. Büyük dosyalar için çalışma kopyasına, işlem günlüğüne ve çıktılara yetecek kadar boş disk alanı bırakın. Tam dosya yolunu girmek, tarayıcı yüklemesinin geçici kopyasını önler.
- Yerel model isteğe bağlıdır. **Ayarlar** ekranından Ollama, OpenAI uyumlu yerel sunucu veya KoboldCpp seçin. Model sunucusunu ayrıca başlatın. İzin verirseniz desteklenen modeller seçili kapsamda kayıt okuyabilir, metin arayabilir ve alan sayabilir.
- En dış JSON dizisi parça parça okunur. Tek bir nesne içine gömülü büyük bir dizi tek kayıt sayılır. Kayıt başına yaklaşık 8,4 milyon karakter ve veri seti başına 4.096 alan yolu sınırı vardır. Diğer sınırlar ve örnekler [kullanım rehberinde](KULLANIM.md) yer alır.

## Test ve performans

```bash
python -X utf8 tests/test_doku.py
python -X utf8 tests/yuk.py 2000000
```

İlk komut geçici verilerle işlevleri ve yerel model bağlantılarını sınar. İkinci komut isteğe bağlı bir yük testidir. İki milyon kısa sentetik JSONL kaydıyla yapılan bir Windows ölçümünde 112,7 MB dosya 68,9 saniyede içe aktarıldı. Son 50 kaydın okunması 6 ms sürdü. Python test işleminin tepe bellek kullanımı 38,6 MiB oldu.

Bu ölçüm tarayıcıyı, ayrı HTTP sunucusunu, model sürecini ve işletim sisteminin dosya önbelleğini kapsamaz. Sonuçlar donanıma, kayıt boyutuna ve şemaya göre değişir.
