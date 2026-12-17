# Türk Veri İşleme Dokusu v3.14

**Türkçe Verileri Türk Halısı Dokur gibi İlmek ilmek dokuyun.**

Doku, Türkçe eğitim verilerini bilgisayarınızda tarar. Birbirine çok benzeyen soruları, kaynaksız iddiaları ve biçim sorunlarını gerekçeleriyle birlikte gösterir. Ön eleme için model, API anahtarı veya ek Python paketi gerekmez.

## Bu sürümde

- **Hesap bağlamı** — Doku, soruda verilen çarpanları ve kaynakta bulunan ilk değeri kullanarak yanıtın başındaki açık çarpımı doğrular. Ondalık ara sonucu işlemde yazıldığı biçimde değerlendirir.
- **Yüzde örnekleri** — Belgede ve yanıtta verilen oranı örnekteki tutarlara uygular. Kaynak %15 diyorsa 200 birimin 30 birime karşılık geldiğini doğrular. Sonuç 31 olursa örneği incelemeye bırakır.
- **Özel adlar** — “Biri Endonezya, diğeri Japonya” gibi cümlelerde zamiri ayırır ve izleyen adı kaynakta veya soruda arar.

Doğrulama yalnızca ilgili metin konumunda geçerlidir. Rapor sonuçları kayıtları veya puanları değiştirmez.

## v3.7’den bu yana

19 yerel denetim, ortak paragraf ve yanıt karşılaştırması, çok turlu hesap denetimi, Python kodunun çalıştırılmadan incelenmesi, yerel model görüşü ve salt okunur MCP inceleme aracı bu dağıtımda bir arada. Önceki sürümler depodaki **Eski Sürümler** klasöründe bulunur.

## İlk tarama

ZIP paketini çıkarın. Python 3.11 veya daha yeni bir sürümle Windows’ta **BASLAT.bat** dosyasını açın. Linux ve macOS’ta proje klasöründen şu komutu çalıştırın.

```bash
python3 -X utf8 doku.py --open
```

Örnek dosyada **Ön eleme → Ön elemeyi başlat** seçeneğini kullanın. 24 kayıt içinde iki biçim uyarısı ve bir boş yanıt göreceksiniz. Gerekçeyi görmek için altıncı satırın **İncele** etiketine tıklayın.
