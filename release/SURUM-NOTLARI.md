Doku, Türkçe veri setlerini kendi bilgisayarınızda inceleyip düzenleyebileceğiniz bir uygulamadır. Bu sürümle birlikte yerel model gerektirmeyen ön eleme araçlarının sayısı **14’e** çıktı.

## v3.7 ile gelen yenilikler

### Ödeme yeterliliği
Doku, tanıdığı alışveriş sorularında fiyatı bilinen ürünlerin toplamını kuruş cinsinden hesaplar ve ödenen tutarla karşılaştırır. Yanıtta yanlış para üstü verilirse veya ödemedeki açık gözden kaçarsa kaydı gerekçesiyle işaretler.

Örneğin tanesi 25 TL olan 9 defter 225 TL tutar. Müşteri 200 TL öderse yalnızca defterler için bile 25 TL eksik kalır. Kalemlerin fiyatı bilinmese de para üstü alınamayacağı açıktır.

### Kişi adından bağımsız tekrar tespiti
Doku, belirli sayısal sorularda yalnızca kişi adı değişen örnekleri gruplar. Sayılar, işlemler ve yanıtın geri kalanı aynı olmalıdır. **Grubu göster** ile tüm üyeleri açabilir, iki kaydı yan yana karşılaştırabilirsiniz. Doku hiçbir kaydı otomatik silmez.

### Rapor filtreleri
Ödeme tutarının düşük, eşit veya yüksek olduğu soruları ve eksik bilgi içerenleri ayrı ayrı filtreleyebilirsiniz. Tekrar gruplarında tüm üyeleri veya yalnızca ilk örnekten sonraki kayıtları görebilirsiniz.

## Kurulum ve ilk tarama

1. Aşağıdaki **Doku-v3.7.zip** dosyasını indirin ve ayrı bir klasöre çıkarın. Python 3.11 veya üzeri yeterlidir. Ek paket gerekmez.
2. Windows’ta `BASLAT.bat` dosyasını açın. Linux ve macOS’ta uygulama klasöründe `python3 -X utf8 doku.py --open` komutunu çalıştırın.
3. **Ön eleme → Yeni tarama** üzerinden yeni kontrolleri seçin ve **Ön elemeyi başlat** düğmesine basın. Önceki raporlar yeni denetimleri kendiliğinden içermez.

İsteğe bağlı yerel modelle yedi ölçütte gerekçeli puanlama desteği devam ediyor.

[Kullanım rehberi](https://github.com/ozelturktarkan/Doku/blob/v3.7/KULLANIM.md#ödeme-ve-ad-tekrarı) · [Eski sürümler](https://github.com/ozelturktarkan/Doku/tree/v3.7/Eski%20S%C3%BCr%C3%BCmler)

**Doğrulama** — ZIP’ten çıkarılan uygulamada 51 test geçti. Paket güncel uygulamayı, rehberleri, testleri ve 24 örnek kaydı içerir.

**Doku-v3.7.zip · SHA-256**  
`aa123ce996199c10b56b4d3fee6b3c3ffd8b8bb66f37832fa9d89a948ef8c075`
