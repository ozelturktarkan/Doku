<img src="web/logo.svg" width="56" alt="Doku logosu">

# Doku

**Doku**, büyük veri setlerini kendi bilgisayarınızda inceleyip düzenleyebileceğiniz Türkçe bir web uygulamasıdır. JSONL dosyalarını satır satır, JSON dizilerini kayıt kayıt okur. Çalışma kopyasını SQLite'ta tutar ve tarayıcıya yalnızca görüntülediğiniz sayfayı gönderir.

**Python 3.11+** · **Ek paket gerektirmez** · **JSONL, NDJSON, JSON, TXT, Markdown, CSV ve TSV**

[Kullanım rehberi](KULLANIM.md) · [Örnek veri](ornek.jsonl) · [Testler](tests/test_doku.py)

## Hızlı başlangıç

1. GitHub'da **Code → Download ZIP** seçeneğiyle projeyi indirin ve arşivi çıkarın.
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
| Yerel model kullanmak | Seçili alanları Türkçeye çevirin, eksikleri doldurun veya 0–100 arası puanlayıp eşik değerine göre filtreleyin. |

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
