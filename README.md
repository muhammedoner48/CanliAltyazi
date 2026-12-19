# Canlı Altyazı · v0.2

Windows’ta İngilizce videoları Türkçe altyazıyla izle. **Canlı çeviri** bilgisayarında çalan sesi dinler. **Video linki** altyazıyı önceden hazırlar, tarayıcıdaki oynatmayı takip eder ve Türkçe SRT dosyası oluşturur.

Konuşma tanıma ve çeviri bilgisayarında çalışır. İlk kurulum, model indirmeleri ve video bağlantılarına erişim için internet gerekir.

## Son güncellemeler

- **Yapay zekâ ile ikinci kontrol** — Video bağlantılarında model, komşu satırları da okuyarak çeviriyi tekrar değerlendirir. Değişiklikleri tek tek inceleyip ilk çeviriyi geri alabilirsin.
- **Çeviri kontrolü** — Video altyazılarını İngilizce kaynakla karşılaştırıp düzeltebilirsin. Terim sözlüğü hem canlı çeviride hem video bağlantılarında kullanılabilir.
- **Türkçe dublaj** — Video bağlantısından hazırlanan çeviriyi Piper veya Windows sesiyle dinleyebilirsin. Canlı çeviri yalnızca altyazı gösterir.
- **Video bağlantısından çeviri** — Yayıncının İngilizce altyazısına öncelik verilir. Hazır bir metin bulunduğunda konuşma tanıma adımı atlanır.
- **Zaman çubuğu ve önizleme** — Hazırlanan altyazı sayısını ve toplam süreyi görebilirsin. Duraklatıp kaydırıcıyı sürükleyerek Türkçe çeviriyi İngilizce kaynakla karşılaştırabilirsin.
- **Uzun cümleler için okuma süresi** — Canlı çeviride yeni cümleler sıraya girer. Okuma hızını değiştirebilir veya **Canlıya dön** ile en son cümleye geçebilirsin.
- **Kişisel görünüm ve teknik terimler** — Altyazının görünümünü kaydedebilir, özel adlar için ipucu verebilir ve yazılım komutlarını çeviride koruyabilirsin.
- **Daha hızlı işlem** — NVIDIA GPU ile konuşma tanıma ve CPU’da önbelleğe alınan OPUS INT8 çevirisi birlikte çalışır. GTX 1650 testinde kayıt başına ortalama işlem süresi 925 ms’den 299 ms’ye indi.

## EXE ile tek tıkla açma

**`CanliAltyazi.exe`** dosyasını çift tıkla. Başka bir klasöre veya Windows bilgisayarına taşımak için bu dosya yeterli. Python ve kütüphaneler EXE’nin içinde sıkıştırılmış olarak gelir.

İlk açılışta uygulama, çalışma dosyalarını `%LOCALAPPDATA%\CanliAltyazi\runtime` altında bu derlemeye özgü bir klasöre çıkarır. Sonraki açılışlarda aynı klasörü kullanır. Hata günlüğü bu klasördeki `hata.log` dosyasına yazılır. Uygulama kapalıyken eski derlemelerin klasörlerini silebilirsin.

Model dosyaları ayrıca indirilir. Aynı Windows hesabında daha önce indirdiğin modeller tekrar kullanılır. NVIDIA hızlandırması için uyumlu bir ekran kartı ve sürücü gerekir.

### Kaynak koddan EXE oluşturma

GitHub’daki kaynak kodu indirdiysen aşağıdaki kurulumu tamamla. GPU desteğini pakete eklemek için derlemeden önce `GPU_KUR.bat` çalıştır. Proje için ayrılmış sanal ortamda kurulu paketler EXE ile birlikte kopyalanır.

```powershell
.\.venv\Scripts\python.exe build_exe.py
```

Derleme `dist\CanliAltyazi.exe` oluşturur. Kaynak kod değiştiğinde uygulamayı kapatıp yeniden derle. Windows eski EXE’nin üzerine yazılmasına izin vermezse yeni dosya numaralı bir adla kaydedilir.

## Kurulum

1. Windows’a **64 bit Python 3.11 veya 3.12** kur. Projeyi ZIP olarak indirdiysen klasöre çıkar.
2. **`KUR.bat`** dosyasını çalıştır. Kurulum, proje klasöründe `.venv` oluşturur ve gerekli paketleri indirir.
3. NVIDIA ekran kartın varsa isteğe bağlı olarak **`GPU_KUR.bat`** çalıştır. Güncel NVIDIA sürücüsü, 1 GB’tan fazla indirme ve birkaç GB boş alan gerekebilir. CUDA kütüphaneleri proje ortamına kurulur.
4. **`BASLAT.bat`** ile uygulamayı aç. Seçtiğin modeller ilk kullanımda indirilir.

<details>
<summary>Mevcut kurulumu güncelleme</summary>

Uygulamayı ve terminalini kapat. Git ile kurduysan `git pull --ff-only` çalıştır. ZIP kullanıyorsan güncel dosyaları mevcut proje klasörüne kopyala. `.venv` klasörünü koru.

Proje klasöründe PowerShell açıp bağımlılıkları güncelle.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Ardından `BASLAT.bat` ile uygulamayı yeniden aç.

</details>

## Nasıl kullanılır?

### YouTube veya video bağlantısı

1. **Çeviri ayarları** sekmesinden konuyu ve çeviri modelini seç. Yazılım dışındaki videolarda **Genel** seçeneğini kullan.
2. **Video linki** sekmesine bir YouTube bağlantısı veya doğrudan video adresi yapıştır. **Hazırla**’ya bas.
3. Hazırlık bitince **Videoyu aç** ile tarayıcıda oynatmayı başlat ve uygulamada **Eşleştir**’e bas. Uygulama, Windows’un aynı başlıkla bildirdiği medya oturumunun zamanını izler.
4. Tarayıcı oynatma konumunu paylaşmıyorsa kaydırıcıyı videodaki zamana getir ve **Elle başlat**’a bas.

**SRT kaydet** ile oynatmaya başlamadan da dosyayı alabilirsin. Altyazılar bellekte tutulur. Bağlantıyı değiştirmeden veya uygulamayı kapatmadan önce saklamak istediğin çeviriyi kaydet.

**Çeviriyi düzelt** ile seçili konumdaki İngilizce cümleyi ve Türkçesini aç. **Önceki** ve **Sonraki** ile satırlar arasında geçiş yap. **Uygula** tüm düzenlemeleri oynatmaya, dublaja ve SRT çıktısına aktarır. **Vazgeç** açık pencerede yaptığın değişiklikleri iptal eder. Yeniden **Hazırla** işlemi düzenlemeleri değiştirebilir. Kalıcı bir kopya için **SRT kaydet**’i kullan.

### İkinci çeviri kontrolü

**Video linki** sekmesinde **Yapay zekâ ile ikinci kontrol** başlangıçta açıktır. Hızlı bir deneme için **Hazırla**’ya basmadan önce kapatabilirsin. Canlı çeviri bu ayardan etkilenmez.

Uygulama ilk çeviriden sonra seçtiğin yerel modeli tekrar kullanır. Yakın zamanlı önceki ve sonraki İngilizce satırlarla birlikte yeni bir çeviri üretir. İki Türkçe seçeneği aynı bağlamda puanlar. Daha yüksek puan alan metin de hatalı olabilir. Satır ayrımı kaybolursa, sayılar değişirse veya puanlar birbirine çok yakınsa ilk çeviri korunur. Komutlar, sözlükle belirlenen terimler ve bazı olumsuz cümleler için otomatik değişiklik yapılmaz.

Hazırlık bitince **Çeviriyi düzelt → Değişiklikleri gez** ile ilk metinle yeni metni karşılaştır. Gerekirse **İlk çeviriyi kullan** ve ardından **Uygula**’ya bas. Kontrol ek süre alır. Ayrı bir model indirmen veya altyazıları bir çevrimiçi çeviri servisine göndermen gerekmez.

Uygulama önce yayıncının, ardından varsa otomatik oluşturulmuş İngilizce altyazıyı dener. Okunabilir metin bulamazsa sesi veya ses içeren videoyu geçici bir klasöre indirip Whisper ile işler. Bu modda altyazılar videonun zaman kodlarını izler.

### Türkçe dublajı deneme

1. **Video linki** sekmesinde **Türkçe dublaj** kutusunu işaretle ve **Piper AI** seçeneğini kullan. Dublaj başlangıçta kapalıdır.
2. Bağlantıyı yapıştırıp **Hazırla**’ya bas. Çeviri hazır olduğunda yalnızca dublajı dinlemek için **Elle başlat**’ı kullanabilirsin.
3. Görüntüyle birlikte dinlemek için **Videoyu aç**’a bas. Tarayıcıdaki oynatıcının sesini kıs ve **Eşleştir**’i seç. Dublajın da duyulması için Windows’un genel sesini açık bırak.

[Piper](https://github.com/OHF-Voice/piper1-gpl) ilk kullanımda yaklaşık 63 MB’lık [Türkçe DFKI modelini](https://huggingface.co/rhasspy/piper-voices/tree/main/tr/tr_TR/dfki/medium) indirir. Seslendirme bilgisayarında yapılır. Piper açılamazsa uygulama Windows’ta yüklü Türkçe sese geçmeyi dener. İstersen listeden **Windows** seçerek bu sesi doğrudan kullanabilirsin.

Yeni altyazı geldiğinde dublaj çalan cümlenin bitmesini bekler. Yoğun konuşmalarda ses görüntünün gerisinde kalabilir. İleri veya geri sardığında bekleyen cümleler temizlenir. Tarayıcıyla eşleştirme için oynatıcının konum ve duraklatma bilgilerini Windows ile paylaşması gerekir.

Dublaj oynatma sırasında duyulur. Orijinal videonun ses kanalı değişmez. **SRT kaydet** yalnızca zaman kodlu metni kaydeder.

### Canlı çeviri

1. **Çeviri ayarları** sekmesinde **Başlat**’a bas. **Dinleniyor** yazısını bekle.
2. Videoyu oynat. Uygulama varsayılan Windows ses çıkışını dinlediği için diğer uygulamaların sesi de çeviriye karışabilir.
3. **Altyazı görünümü** sekmesinden yazı tipini, boyutu, renkleri, opaklığı, genişliği ve konumu ayarla. **İngilizceyi de göster** kaynak metni ikinci satıra ekler.

Görünümü önceden kontrol etmek için dinlemeye başlamadan **Ekranda dene**’ye bas. Altyazıyı fareyle sürükleyebilirsin. Görünüm değişiklikleri anında uygulanır ve pencereyi kapattığında kaydedilir.

**Okuma hızı** metnin ekranda kalacağı en kısa süreyi belirler. Örneğin 102 karakterlik bir çeviri **Normal** hızda 6 saniye, **Yavaş** hızda yaklaşık 8 saniye görünür. **Sessizlikte gizle** bu süre dolana kadar bekler.

## Önerilen ayarlar

| Ayar | İlk deneme | Ne zaman değiştirmeli? |
| --- | --- | --- |
| Konuşma modeli | `base.en` | İngilizce metinde sık hata varsa özellikle GPU ile `small.en` dene. |
| İşlem aygıtı | Otomatik | GPU ile sorun yaşarsan CPU’yu seç. |
| Ses bloğu | 4 sn | Canlı çeviride daha düşük gecikme için 2,5 sn, sık bölünen cümleler için 5 sn dene. |
| Ses hassasiyeti | Normal | Kısık konuşmalar kaçıyorsa Yüksek’i dene. |
| Çeviri modeli | OPUS | İngilizce doğru ama çeviri zayıfsa NLLB ile karşılaştır. |
| Konuşma konusu | Genel | Yazılım eğitimlerinde Yazılım’ı seç. |

**Terim ipuçları ve çeviri sözlüğü** alanına `GitHub, cache=önbellek, pull request=birleştirme isteği` gibi ifadeleri virgülle ayırarak yaz. İngilizce taraf Whisper’a ipucu verir. Eşittir işaretinden sonra yazdığın Türkçe karşılıklar çeviriye uygulanır. Model işaretleri kaybederse uygulama özgün metni tekrar çevirir. Türkçe ekleri ve bağlama göre değişen terimleri kontrol et. Yazılım modunda uygulama `git status` ve `pip install requests` gibi komutları korumaya çalışır.

Canlı çeviride kısa duraklar ve önceki sözcükler cümle sınırlarını bulmaya yardımcı olur. Kesintisiz konuşmada ses blokları 0,4 saniye örtüşür. Uygulama, yarım kalan bazı cümleleri devamı geldiğinde birleştirip yeniden çevirir.

<details>
<summary>GPU kullanımı ve çeviri modelleri</summary>

- **NVIDIA GPU** — Kurulumdaki kontrol aygıtı ve kütüphaneleri sınar. Canlı çeviride `Konuşma: NVIDIA GPU` yazısını görmen Whisper’ın GPU kullandığını gösterir. GPU kullanılamazsa uygulama CPU’ya döner.
- **OPUS** — İlk kullanımda CPU için 8 bit biçimine dönüştürülür. Önbellek yaklaşık 240 MB ek alan kullanır. `OPUS INT8 (CPU)` yazısı hızlandırmanın etkin olduğunu gösterir. Dönüşüm veya yükleme başarısız olursa standart OPUS kullanılır.
- **NLLB** — İlk kullanımda yaklaşık 2,5 GB indirme ve 8 bit dönüşüm gerekebilir. Sonraki kullanımlarda model önbellekten yüklenir. Hata durumunda uygulama OPUS’a döner. NLLB ticari olmayan kullanım için lisanslıdır.

</details>

## Performans

Windows’ta altı sentetik İngilizce kaydı, modeller ısındıktan sonra üçer tur işledik. `base.en` ve **Genel** ayarlarıyla CPU ve Otomatik modlarını dönüşümlü olarak ölçtük. OPUS INT8 her iki modda da CPU’da çalıştı.

| Kayıt başına ortalama | CPU | Otomatik (GTX 1650) |
| --- | ---: | ---: |
| Konuşma tanıma | 818 ms | 186 ms |
| Türkçeye çeviri | 107 ms | 113 ms |
| **Toplam işlem** | **925 ms** | **299 ms** |

18 karşılaştırmanın tamamında iki mod aynı İngilizce ve Türkçe metinleri üretti. Bu süreler ses bloğunun dolmasını ve ekrana çizimi kapsamıyor. Uygulama canlı kullanımda blok başından ve son sesten itibaren geçen süreleri ayrı gösterir.

**Video bağlantısı denemesinde** yayıncının İngilizce altyazısı bulunan 25 dakika 24 saniyelik bir video için OPUS INT8 ile 432 Türkçe altyazı yaklaşık 95 saniyede hazırlandı. Ses tanıma gerektiren videolarda süre değişir.

## Sorun giderme

| Sorun | Öneri |
| --- | --- |
| Ses gelmiyor | Windows’un varsayılan çıkışını kontrol et. Aygıt değiştiyse dinlemeyi durdurup yeniden başlat. |
| Altyazı görünmüyor | Pencereli veya kenarlıksız tam ekran modunu dene. |
| Çeviri geride kalıyor | **Canlıya dön** ile bekleyenleri geç. İşlem yetişmiyorsa `base.en` veya `tiny.en` dene. Eski ses blokları yoğunlukta atlanabilir. |
| Video açılamıyor | Tek bir kayıtlı video bağlantısı kullan. Canlı yayınlar, oturum gereksinimleri ve site kısıtlamaları erişimi engelleyebilir. YouTube için güncel Node.js veya Deno gerekebilir. |
| Uygulama hata veriyor | Proje klasöründeki `hata.log` dosyasını kontrol et. |

### Yerel dil modeliyle deneysel ikinci kontrol

`benchmark_llm.py` aynı videonun ilk OPUS çevirisini ve yerel dil modeliyle gözden geçirilmiş sürümünü ayrı SRT dosyalarına kaydeder. Bu deneme masaüstü uygulamasının ayarlarını değiştirmez.

Denemede [Qwen3 1.7B Q4_K_M](https://huggingface.co/unsloth/Qwen3-1.7B-GGUF) ve [llama.cpp b13468](https://github.com/ggml-org/llama.cpp/releases/tag/b13468) Windows Vulkan paketi kullanıldı. Modeli `dist/llm/Qwen3-1.7B-Q4_K_M.gguf` konumuna, sunucuyu DLL dosyalarıyla birlikte `dist/llm/bin/` klasörüne yerleştir. Başka konumlar için `--model` ve `--server` kullanabilirsin.

```powershell
.\.venv\Scripts\python.exe benchmark_llm.py "VIDEO_BAGLANTISI"
```

Betik modeli yalnızca yerel bilgisayarda geçici olarak çalıştırır. Yedişer satırı birlikte değerlendirir. Satır sayısı veya sırası bozulursa grubun ilk çevirisini korur. Sonuç klasöründeki `sureler.json` süreleri saniye olarak verir. Değişen satır sayısı kaliteyi ölçmez. İngilizce kaynak ve iki Türkçe metin birlikte incelenmelidir.

### Gemini API ile deneysel ikinci kontrol

`benchmark_gemini.py` daha önce kaydedilmiş İngilizce ve Türkçe altyazıları Google’a gönderir. Video, ses ve zaman kodları bilgisayarında kalır. Bu deneme için [Google AI Studio](https://aistudio.google.com/apikey) anahtarı gerekir. [Kota ve ücretler](https://ai.google.dev/gemini-api/docs/pricing) seçtiğin projeye ve modele bağlıdır.

Girdi dosyası UTF-8 kodlu bir JSON dizisidir. Her satırda `start` ve `end` milisaniye cinsindendir. `source` İngilizce metni, `text` ilk Türkçe çeviriyi içerir.

```powershell
.\.venv\Scripts\python.exe benchmark_gemini.py dist\ornek\kapali.json
```

Betik önce `GEMINI_API_KEY`, ardından `GOOGLE_API_KEY` ortam değişkenini kontrol eder. İkisi de boşsa maskeli bir giriş penceresi açar. Anahtarı kaynak koduna veya komut satırına yazma. Anahtarı dosyaya kaydetmez.

Varsayılan model `gemini-3.5-flash-lite` olarak ayarlanmıştır. Farklı bir model için `--model` kullan. Betik girdi klasöründe `gemini.srt`, `gemini.json` ve `gemini-time.json` oluşturur. Aynı klasördeki önceki Gemini sonuçları güncellenir. Ölçüm yalnızca ikinci kontrolü kapsar ve ağ beklemelerini içerir.

## Testleri çalıştırma

Kurulumdan sonra proje klasöründe PowerShell ile çalıştırabilirsin.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Kullanılan araçlar ve modeller

- [faster-whisper](https://github.com/SYSTRAN/faster-whisper) ve [CTranslate2](https://opennmt.net/CTranslate2/guides/transformers.html)
- [OPUS İngilizce-Türkçe](https://huggingface.co/Helsinki-NLP/opus-mt-tc-big-en-tr) — CC BY 4.0
- [NLLB-200 600M](https://huggingface.co/facebook/nllb-200-distilled-600M) — CC BY-NC 4.0
- [PyAudioWPatch](https://github.com/s0d3s/PyAudioWPatch) ve [yt-dlp](https://github.com/yt-dlp/yt-dlp)
- [NVIDIA CUDA kütüphaneleri](https://pypi.org/project/nvidia-cudnn-cu12/)
