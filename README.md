# Canlı Altyazı · v0.2

İngilizce videoları gerçek zamanlı Türkçe altyazıya dönüştüren Windows masaüstü uygulaması. Mikrofon yerine varsayılan Windows ses çıkışını dinler. Çeviri yerelde yapılır.

## v0.1'den güncelleme

1. Eski uygulamayı ve terminalini kapat.
2. ZIP'in içindeki CanliAltyazi klasöründeki tüm dosyaları eski CanliAltyazi klasörüne kopyala. Windows sorarsa mevcut dosyaları değiştir. Mevcut .venv klasörünü silme.
3. `GPU_KUR.bat` dosyasını çalıştır (isteğe bağlı ama GTX 1650 için önerilir). İnternet gerektirir; yaklaşık 1 GB veya daha fazla paket indirebilir, diskte birkaç GB boş alan gerekir. NVIDIA sürücüsünün güncel olması gerekir. Sistem sürücülerini değiştirmez, CUDA kütüphanelerini proje ortamına kurar.
4. `BASLAT.bat` ile aç ve pencere başlığından v0.2 olduğuna bak.

İlk kez kuruyorsan ZIP'i çıkart, **Python 3.11 veya 3.12 64 bit** kur, `KUR.bat` çalıştır ve sonra yukarıdaki 3. adımdan devam et.

## Önerilen ayarlar (GTX 1650 / 16 GB RAM)

| Ayar | GPU çalışıyorsa | CPU ile hızlı deneme |
| --- | --- | --- |
| Konuşma modeli | small.en | base.en |
| İşlem aygıtı | Otomatik | CPU |
| Ses bloğu | 2.5 sn | 2.5 sn |
| Ses hassasiyeti | Normal | Normal |
| Çeviri modeli | OPUS (önce dene) | OPUS |
| Konuşma konusu | Yazılım (teknik video) | Yazılım (teknik video) |

Önce GPU'yu doğrula: uygulamada "Konuşma: NVIDIA GPU" yazmalı. GPU kütüphanesi veya sürücü eksikse açıklama ekranda gösterilir. GPU kullanılamazsa CPU'ya dönülür. "GPU kontrolü başarılı" yalnızca kütüphane/aygıt kontrolünün geçtiğini ifade eder; gerçek çıkarım hızı ilk videoda ölçülür.

**OPUS ile hızlı çeviri** için çeviri modeli olarak OPUS seç. Uygulama ilk kullanımda modeli CPU için 8 bit biçimine dönüştürür ve yaklaşık 240 MB ek disk alanı kullanır. Sonraki açılışlarda hazır modeli kullanır. Kontrol penceresinde `OPUS INT8 (CPU)` yazdığında hızlandırma etkindir. Dönüşüm veya yükleme başarısız olursa uygulama standart OPUS modeline döner.

## Video bağlantısından Türkçe altyazı

1. **Çeviri ayarları** sekmesinde konuşma konusunu ve çeviri modelini seç. Teknik olmayan videolar için **Genel** seçeneğini kullan.
2. **Video linki** sekmesine bir YouTube bağlantısı veya doğrudan video adresi yapıştır ve **Hazırla**’ya bas. Uygulama önce yayıncının İngilizce altyazısını, sonra varsa otomatik İngilizce altyazıyı dener. Okunabilir altyazı bulamazsa geçici olarak ses dosyasını veya ses içeren videoyu indirir ve Whisper ile işler.
3. **Videoyu aç** ile videoyu tarayıcıda oynat ve **Eşleştir**’e bas. Uygulama Windows’ta aynı başlığı taşıyan medya oturumunun zamanını izler. Tarayıcı zaman bilgisini paylaşmıyorsa **Elle başlat**’ı ve kaydırıcıyı kullan.
4. Dosyayı saklamak için **SRT kaydet**’e bas. Hazırlanan altyazı pencere kapanana veya bağlantı değişene kadar bellekte tutulur.

Video modunda altyazılar zaman kodlarına göre değişir. Canlı ses modundaki okuma sırası burada devreye girmez. Bağlantı erişimi için internet gerekir. Site kısıtlamaları, oturum gerektiren içerikler ve canlı yayınlar işlemeyi engelleyebilir. YouTube için güncel Node.js veya Deno gerekebilir.

Mevcut kurulumunu güncelliyorsan proje klasöründe `.venv\Scripts\python.exe -m pip install -r requirements.txt` çalıştır.

## Altyazıyı özelleştirme

**Altyazı görünümü** sekmesinden yazı tipini, boyutunu, renkleri, opaklığı, genişliği ve konumu değiştirebilirsin. **İngilizceyi de göster** seçeneği kaynak metni ikinci satıra ekler. Dinlemeye başlamadan önce **Ekranda dene** ile örnek altyazıyı açıp sürükleyebilirsin. Görünüm ayarları canlı yayında da uygulanır ve pencere kapatıldığında kaydedilir.

**Okuma hızı** her altyazının en az ne kadar görüneceğini belirler. Örneğin 102 karakterlik bir metne Normal hızda 6 saniye, Yavaş hızda yaklaşık 8 saniye ayrılır. Bu sırada gelen çeviriler sırayla gösterilir. **Canlıya dön** bekleyenleri atlayıp en yeni çeviriyi açar. **Sessizlikte gizle** son altyazıyı okuma süresi dolduktan sonra gizleyebilir.

## Çeviri kalitesini artırmak

- Yazılım konusunu seçersen Whisper'a Bash, Git, terminal, array, function gibi terimler için ipucu verilir. Uygulama `git status` ve `npm install` gibi yaygın komutları Türkçe çeviride korumaya çalışır. Diğer videolarda Genel seç.
- **Çeviri ayarları → Terim ipuçları** alanına videoda geçen özel adları ve teknik terimleri virgülle ayırarak yazabilirsin. Bu ipuçları İngilizce konuşma tanımaya yardımcı olur.
- Kontrol penceresinde algılanan İngilizce cümleyi görebilirsin. İngilizce yanlışsa small.en dene. İngilizce doğru ama Türkçe hatalıysa çeviri modelini NLLB ile karşılaştır.
- NLLB, alternatif bir yerel çeviri modeli. İlk seçildiğinde yaklaşık 2.5 GB model indirilebilir ve 8-bit biçimine dönüştürülür. Bu biraz zaman ve RAM gerektirir. Daha sonra önbellekten kullanılır. Hata olursa OPUS'a geri dönülür.
- NLLB her cümlede OPUS'tan daha iyi olmak zorunda değildir; özellikle teknik cümlelerde ikisini karşılaştır. NLLB'nin lisansı CC BY-NC 4.0 (ticari olmayan kullanım).
- Bloklar kısaltıldı; kısa duraklarda konuşma daha erken işlenir. Sürekli konuşma kesilirse 0.4 saniye ses örtüşmesi ve önceki sözcükler tanımaya yardımcı olur. Kesilen bazı cümleler devamı geldiğinde yeniden birleştirilip çevrilir.
- Gecikme yüksekse model base.en veya blok 2 saniye seçilebilir. Ancak çok kısa bloklar çeviri bağlamını azaltabilir; anlam kalitesi kötüyse 3–4 saniye deneyebilirsin.
- Yeni ekranda blok başından itibaren ve son sesten itibaren geçen süre ayrı gösterilir. Bunlar ses yakalama zamanına dayanan yaklaşık ölçümlerdir; tüm cümlenin başından gecikmeyi kapsamayabilir.

## Sınırlamalar

Sıfır gecikme mümkün değildir. İşlem hızı donanıma bağlıdır; eski bloklar geride kalırsa atlanabilir. Kısa bloklar cümleleri kesebilir, otomatik çeviride teknik terimler hâlâ hatalı olabilir. Yalnızca varsayılan ses çıkışı dinlenir, diğer uygulamaların sesi de karışabilir. Ses aygıtı değişirse uygulamayı durdurup tekrar başlat. Bazı özel tam ekran uygulamalarda altyazı gözükmeyebilir; tarayıcı pencereli veya kenarlıksız tam ekran kullan.

NLLB performansı henüz ölçülmedi. Hata alırsan ekran görüntüsü ve `hata.log` içeriği ile sorunu teşhis edebilirsin.

## GTX 1650 ile performans testi

Windows'ta `base.en` ve Genel konu ayarıyla altı sentetik İngilizce kaydı üçer tur işledik. Modeller ısındıktan sonra aynı kayıtları CPU ve Otomatik modlarında dönüşümlü olarak ölçtük. Otomatik modda Whisper GTX 1650'yi kullandı. OPUS INT8 her iki modda da CPU'da çalıştı.

| Kayıt başına ortalama süre | CPU | Otomatik (GTX 1650) |
| --- | ---: | ---: |
| Konuşma tanıma | 818 ms | 186 ms |
| Türkçeye çeviri | 107 ms | 113 ms |
| Toplam işlem | 925 ms | 299 ms |

18 karşılaştırmanın tümünde İngilizce ve Türkçe metinler iki modda da aynıydı. Canlı videoda ses bloğunun dolması ve altyazının ekrana çizilmesi ayrıca zaman alır.

## Kaynaklar

- [Faster Whisper](https://github.com/SYSTRAN/faster-whisper)
- [CTranslate2](https://opennmt.net/CTranslate2/guides/transformers.html)
- [OPUS İngilizce-Türkçe](https://huggingface.co/Helsinki-NLP/opus-mt-tc-big-en-tr) — CC BY 4.0
- [NLLB-200 600M](https://huggingface.co/facebook/nllb-200-distilled-600M) — CC BY-NC 4.0
- [PyAudioWPatch](https://github.com/s0d3s/PyAudioWPatch)
- [NVIDIA CUDA kütüphaneleri](https://pypi.org/project/nvidia-cudnn-cu12/)

Model ağırlıkları ve Python kütüphaneleri ZIP'e dahil değildir. İlk kurulumda indirilir.
