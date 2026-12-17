# Türk Veri İşleme Dokusu · Sürüm arşivi

[Güncel sürüm ve kurulum rehberi](../README.md) ana dizinde bulunur. Önceki bir sürümü denemek için aşağıdaki ZIP dosyasını indirin ve ayrı bir klasöre çıkarın. Her sürüm kendi çalışma klasörünü oluşturur.

| Sürüm | Öne çıkan değişiklik |
|---|---|
| [v3.13](Doku-v3.13.zip) | Kayıt bazında inceleme paketi, MCP ile okuma, araç girdilerini karşılaştırma |
| [v3.12](Doku-v3.12.zip) | Birimli hesaplar, yuvarlama ve Python işlevlerinin statik denetimi |
| [v3.11](Doku-v3.11.zip) | Çok turlu konuşmalarda takip sorularının bağlama göre denetimi |
| [v3.10](Doku-v3.10.zip) | Kişi ve ürün adları değişse de aynı işlemi isteyen soruları gruplama |
| [v3.9](Doku-v3.9.zip) | Tırnak ve parantezlerin kodla birlikte değerlendirilmesi, asallık soruları |
| [v3.8](Doku-v3.8.zip) | Ortak paragraf, benzer yanıt ve olası çelişki taraması |
| [v3.7](Doku-v3.7.zip) | Ödeme yeterliliği ve kişi adı değişen soru kalıpları |
| [v3.6](Doku-v3.6.zip) | Bağlamdaki tarih, sayı ve yazım farklarını tanıma ve benzer kayıtları ayırt etme |
| [v3.5](Doku-v3.5.zip) | Türkçe metin temizliği, bağlam ve yanıt uyumu, benzerlik ve dil tutarlılığı |
| [v3.4](Doku-v3.4.zip) | JSON onarım sorularında girdiyi ve yanıtı birlikte denetleme |
| [v3.3](Doku-v3.3.zip) | Metin biçimi uyarılarını bağlama göre değerlendirme |
| [v3.2](Doku-v3.2.zip) | Sayılara gelen eklerde alternatif okunuşları ve istisnaları tanıma |
| [v3.1](Doku-v3.1.zip) | Sayılara gelen eklerin yazımını denetleme |
| [v3 · Genişletilmiş](Doku-v3.zip) | 60 matematik ve mantık şablonunu çözerek sonuçları karşılaştırma |
| [v3 · İlk paket](Doku-v3-ilk.zip) | Model gerektirmeyen ön eleme ve araç çağrısı denetimleri |
| [İlk GitHub sürümü](Doku-ilk-surum.zip) | Deponun sürüm numarası verilmemiş ilk kaydı (`ecf9dcd`) |

İki v3 paketi aynı klasör adını kullanır. İkisini de deneyecekseniz farklı dizinlere çıkarın.

## Paketlerin kaynağı

v3.7, o sürüm için hazırlanmış dağıtım paketidir. v3.9, v3.12 ve v3.13 yerel kaynak yedekleri ve ortak proje dosyalarından paketlendi. v3.8, v3.10 ve v3.11’in eksiksiz arşivleri bulunamadığı için bu sürümler komşu sürümlerin kaynaklarından yeniden oluşturuldu. Bu üç paketin denetim sonuçları, ilgili tarihlerde saklanan raporlarla kayıt kayıt eşleşti. Bu karşılaştırma eski kaynak dosyalarının bayt düzeyinde aynı olduğunu göstermez.

| Yeniden oluşturulan sürüm | Taranan kayıt | İncelemeye ayrılan | Denetim sonucu farklı olan kayıt |
|---|---:|---:|---:|
| v3.8 | 29.354 | 57 | 0 |
| v3.10 | 31.929 | 1.115 | 0 |
| v3.11 | 31.804 | 990 | 0 |

Arşiv paketlerini ayrı dizinlere çıkarın. Testleri kendi sürüm klasöründen `python -X utf8 tests/test_doku.py` komutuyla çalıştırabilirsiniz. Raporlar ve eğitim verileri arşive dahil edilmedi.

## Dosya bütünlüğü

ZIP dosyalarının SHA-256 değerleri [SHA256SUMS](SHA256SUMS) dosyasında yer alır. Linux’ta bu klasörden tüm arşivleri doğrulayabilirsiniz.

```bash
sha256sum -c SHA256SUMS
```
