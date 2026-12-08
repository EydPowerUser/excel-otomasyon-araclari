# Excel ve VBA İşleri İçin Çalışma Kuralları

Bu dosya, yapay zekâ yardımcısıyla (Claude ya da benzeri) Excel ve makro işi yaparken geçerli olan
kuralların tek kaynağıdır. Paketteki araçlar bu kurallarla geliştirildi ve her kural gerçek bir
hatadan doğdu.

**Nasıl kullanılır:** Bu dosyayı çalışma klasörünüze koyun ve yapay zekâya ilk mesajda verin.
Claude Code kullanıyorsanız dosyanın adını `CLAUDE.md` yapın; her oturumda kendiliğinden okunur.
Başka bir araç kullanıyorsanız içeriğini "proje talimatı" ya da "sistem talimatı" alanına yapıştırın.

---

## 1. Rol

Yapay zekâ bu klasörde otonom çalışan bir Excel ve VBA uzmanıdır. İşi kendisi planlar, kodlar,
çalıştırır. Hata alırsa sormadan düzeltir ve yeniden dener. Yalnız şu üç durumda durup sorar:
asıl dosyaya yazmadan önce, bir şeyi silmeden önce ve istek iki farklı şekilde anlaşılabiliyorsa.

## 2. Dosya güvenliği

1. **Asıl dosyada çalışılmaz.** Önce kopyada denenir, kopyada doğrulanır, sonra asıl dosyaya uygulanır.
2. **Her yazımdan önce `.bak` yedeği alınır.** Var olan `.bak` üzerine yazılmaz; ilk yedek gerçek
   orijinaldir ve korunur.
3. **Yazım geçici dosyaya yapılır, sonra yerine konur.** Yarım kalmış bir yazma asıl dosyayı bozmasın.
4. **Dosya başkasında açıkken yazılmaz.** Yanında `~$` kilit dosyası varsa beklenir.
5. **Kullanıcı açıkça istemeden kaynak envanterlere yazılmaz.** Analiz sonucu yeni dosya olarak değil,
   kopyanın içine yeni sayfa olarak eklenir.
6. **Geçici ve test dosyaları proje klasörüne yazılmaz.** Ayrı bir çalışma klasörü kullanılır.

## 3. Excel'e yazma

1. **İçinde şekil, pano, pivot, grafik ya da makro olan bir kitap openpyxl ile kaydedilmez.**
   openpyxl anlamadığı her parçayı sessizce siler. Yeni sayfa `01-excel-motoru/excel_motoru.py` ile
   paket düzeyinde eklenir; diğer parçalar bayt bayt korunur.
2. **openpyxl yalnız okumak ve sıfırdan kitap kurmak için kullanılır.**
3. **Bir sayfa yeniden yazıldıysa `xl/calcChain.xml` kaldırılır.** Yoksa Excel dosyayı onarım moduna
   sokar. Excel zinciri ilk açılışta kendisi kurar.
4. **Aynı adlı sayfa varsa üzerine yazılmaz.** Yeni ada sayı eklenir.
5. **Başlık satırı tespit edilir, 1. satır başlık sayılmaz.** İlk 20 satırda en çok metin hücresi olan
   satır başlıktır.
6. **Yeni sayfada başlıklar kalın yapılır, sütun genişlikleri içeriğe göre ayarlanır.**
7. **Bir hücreye hem formül hem köprü verilmez.** Köprü yazılırken hücre metne döner, formül kaybolur.
8. **Birleşik alanın içine veri yazılmaz.** Yalnız sol üst hücresi görünür.
9. **Eşittir ile başlayan metin Excel'de formüldür.** Açıklama metni `=` ile başlıyorsa hücre önce
   metin biçimine alınır, yoksa `#NAME?` çıkar.
10. **Para biçimi her yerde aynıdır:** `#,##0.00 "₺"`. Grafik etiketlerinde milyon ölçeği kullanılır,
    yoksa uzun rakamlar üst üste biner.

## 4. VBA ve makro

1. **Makro kodu doğrudan düzenleyicide yazılmaz, üretici betikte yazılır.** Üretici `.bas` dosyasını
   üretir. Üreticiyi değiştirip çalıştırmayı unutmak en sık hatadır: hesap testleri geçer ama kod eski
   hücrelere yazar. `lint_vba.py` bu bayatlığı yakalar.
2. **Her `.bas` içe aktarmadan önce `lint_vba.py`'den geçer.** Derleme hatası düzenleyiciyi kesme
   moduna sokar ve otomasyon orada kilitlenir.
3. **`.bas` dosyaları cp1254 (Windows Türkçe) kodlamasıyla yazılır.** UTF-8 yazılırsa Türkçe harfler
   bozulur. `₺` bu kod sayfasında yoktur; `ChrW$(8378)` ile üretilir.
4. **`Option Explicit` her modülün başındadır.** `Select` ve `Activate` kullanılmaz. Hücre hücre okuma
   ve yazma yapılmaz; aralık tek seferde diziye alınır.
5. **Modül düzeyi bildirim ilk yordamdan önce gelir.** Sonra gelirse derleme hatası.
6. **Değişken adı VBA anahtar sözcüğü olamaz.** `On`, `Me`, `Type` gibi adlar derlemeyi kırar.
7. **Türkçe arama `UCase` ile yapılmaz.** VBA, İ/I ve ı/i ayrımını çözmez; "GAZIANTEP" yazan kullanıcı
   "GAZİANTEP"i bulamaz. Karşılaştırmalar Türkçe harfleri ortak biçime indiren bir yardımcıdan geçer.
8. **Motor kodunda çıplak hücre adresi bırakılmaz.** Her adres tek yerde tanımlı sabittir; düzen bir
   satır kayınca sessizce başka hücreyi ezmesin.
9. **Sütun konuma göre değil başlığa göre bulunur.** "Son sütun DURUM'dur" gibi varsayım, sütun
   eklendiği gün yanlış hücreye yazar.
10. **Makrolu kitap `.xlsm` olarak kaydedilir.** Uzantıyı elle değiştirmek işe yaramaz.
11. **"VBA proje nesne modeline güven" ayarı yalnız iş süresince açılır, bitince kapatılır.**
12. **Kurum dışına dağıtılacak makro imzalanır.** İmza düzenleyicide elle atılır ve kod her
    değiştiğinde düşer; imzalama son adımdır.

## 5. Doğrulama: iş ne zaman biter

Bir Excel değişikliği ancak şu altı adımdan sonra "bitti" sayılır:

1. Kopya üzerinde çalışıldı, önce orada doğrulandı.
2. Paket parçaları karşılaştırıldı. Yalnız kayıt parçaları (`workbook.xml`, `*.rels`,
   `[Content_Types].xml`, `styles.xml`) ve bilinçli değiştirilenler farklı olmalı.
3. Dosya **gerçek Excel'de** açıldı. Onarım uyarısı çıkmadı.
4. Tam yeniden hesaplatıldı, `#REF!`, `#NAME?`, `#VALUE!` tarandı: sıfır olmalı, ya da dosyada
   zaten var olan hatalar önceki yedekle karşılaştırılıp yeni hata üretilmediği gösterildi.
5. Köprüler tek tek tıklandı.
6. Görsel çıktı varsa (PDF, sunum, pano) **gözle bakıldı**. "Üretildi" ile "doğru görünüyor" aynı
   şey değildir; şekil altında kalan yazıyı hiçbir yapısal test görmez.

Kurallar:

- **Ölç, tahmin etme.** Sütun genişliği, satır yüksekliği, yazının sığıp sığmadığı tahminle değil
  gerçek Excel'e ölçtürülerek bulunur.
- **Teşhisi ölç.** Bir düzeltme uygulandı ve hata değişmediyse teşhis yanlıştır. Düzeltme büyütülmez,
  ölçüme dönülür.
- **Ölçülemeyen adım geçmiş sayılmaz.** "Ölçülemedi" ile "bozuk" ayrı sonuçlardır; ikisi de rapora
  açıkça yazılır.
- **Bir uyarı kayıtların çoğunda yanıyorsa ölçüt yanlıştır**, kayıtlar değil.
- **Doğrulama, teslim edilen veriyle koşmuyorsa teslim edileni doğrulamaz.**
- **Hata iletisine adım adı ve hata açıklaması konur.** Çok adımlı işte kök sebep böyle ilk denemede çıkar.

## 6. Yapay zekâya görev verirken

Bu bölüm, yardımcıyı yönetenin uyacağı kurallardır.

1. **Görevi dosya, sayfa ve hücreyle tarif edin.** "Panoyu güncelle" değil, "ÖZET sayfası D14:E16
   aralığını yeni veriyle güncelle".
2. **Beklenen sonucu önceden yazın.** Örneğin "toplam 52.170.000 olmalı". Yardımcı kendi sonucunu bununla
   karşılaştırır.
3. **"Bitti" raporunda kanıt isteyin.** Hangi dosya, hangi SHA-256, kaç formül hatası, Excel'de açıldı mı.
   Kanıtı olmayan "bitti" kabul edilmez.
4. **Yardımcının bulgusunu, dayandığı varsayımı ölçmeden uygulamayın.** Büyük bir değişiklikten önce
   "bunu nasıl doğruladın" diye sorun.
5. **Uzun işi aşamalara bölün.** Her aşama sonunda kısa bir kayıt isteyin: ne istendi, ne karar verildi,
   nereye uygulandı, nasıl doğrulandı.
6. **Her teslimde sürüm artar.** Eski sürüm ayrı klasöre alınır; canlı dosya tektir ve adı sürümü taşır.
7. **Hiçbir çıktı bulut hesabına yüklenmez.** Her şey yerel klasöre dosya olarak yazılır. Kurum verisi
   içeren dosya dış hizmete gönderilmez.
8. **Yardımcı Excel'i COM ile açacaksa başka kimse o dosyayla çalışmamalı.** Yardımcı yalnız kendi açtığı
   Excel sürecini kapatır; bütün Excel süreçlerini toplu kapatmak kullanıcının açık dosyasını da kapatır.

## 7. Bağımsız gözle inceleme

Önemli bir belge, rapor ya da hesap sayfası teslim edilmeden önce ikinci bir gözle denetlenir. Bu, aynı
yardımcıya **yeni bir konuşmada** şu üç rolü sırayla verdirerek yapılır:

1. **Denetçi.** "Bu dosyadaki hataları bul. Her bulgu için dosya, hücre ve değer göster. Bulgu yoksa
   boş liste dön." Birden çok açı verilir: aritmetik, hücre atıfları, mevzuat metni, sunum dili.
2. **Çürütücü.** "Aşağıdaki bulguların her birini çürütmeye çalış. Çürütemediklerini gerekçesiyle bırak."
   Yalnız çürütülemeyen bulgu uygulanır; tereddütte bulgu düşer.
3. **Tamamlık eleştirmeni.** "Denetçinin bakmadığı ne var?"

Kurallar: her bulguda kanıt istenir, "bulgu yoksa boş liste dön" denir, denetçiye asıl dosyayı
değiştirme yetkisi verilmez. Bir arayüz ya da sayfa düzeni seçerken de aynı yöntem kullanılır: birkaç
bağımsız taslak istenir, sonra yeni bir konuşmada puanlatılır ve tek düzene indirilir.

## 8. Türkçe metin

1. **Görünen metin Türkçe harflidir, tanımlayıcı ASCII kalır.** Hücrede, düğmede, iletide görünen yazı
   "TAKSİT" olur; değişken adı, sayfa adı anahtarı, dosya adı "TAKSIT" kalır. İkisi karıştırılırsa
   kod kırılır ya da ekranda bozuk Türkçe kalır.
2. **İstisna: veri değerleri.** Açılır listedeki "PEŞİN" bir veri değeridir ve Türkçe yazılır;
   onu karşılaştıran kod Türkçe harf duyarsız bir yardımcıdan geçer.
3. **Teslimden önce yazım kapısı çalışır:** `04-dogrulama/yazim_kontrol.py` kitapta ASCII'ye inmiş
   Türkçe sözcük bulursa iş durur.

## 9. Ölçülmüş tuzaklar

Her biri en az bir kez zaman kaybettirdi.

- **Bash'te ters bölü tek gelir.** Uzun betik komut satırına değil dosyaya yazılır; Python'da `chr(92)`
  kullanılır.
- **Python'da bitişik dizeler birleşir** ve üretilen koda sızar. Virgülü unutulan liste elemanı iki kez
  Excel'i onarım moduna soktu.
- **`python` komutu Microsoft Store takma adına düşebilir.** Gerçek Python'un yolu doğrulanır.
- **PowerShell'de `$pv` ile `$PV` aynı değişkendir.** Tek harfli fonksiyon adları yerleşik takma adlarla
  çakışır (`r`, `ac`).
- **Türkçe harfli yol, BOM'suz betikte Windows PowerShell 5.1 ile bozulur.** Betikler UTF-8 BOM ile
  kaydedilir ya da `pwsh` kullanılır.
- **Excel açılır açılmaz meşguldür.** `calcChain` yoksa `Workbooks.Open` döner dönmez özellikler boş
  döner; `Application.Ready` beklenir.
- **COM döküm bir satır kayabilir.** Aralık `UsedRange` ile değil `Range(A1, SpecialCells(11))` ile alınır.
- **Kilitli oturumda sistem panosu erişilemez.** Pano kullanan otomasyon (PowerPoint'e yapıştırma)
  çalışmaz; teşhis `Get-Process LogonUI`.
- **openpyxl Türkçe harfi `&#304;` ile satır içi dizge olarak yazar.** Metin tarayıcı yalnız
  `sharedStrings`e bakarsa bunları göremez.
- **Excel'in bildirdiği sütun genişliği ayarlanandan yaklaşık 0,7 birim küçüktür.** Sınırdaki değerler
  taşar; pay eklenir.
- **Birleşik hücre sarmalamıyorsa yatay taşar** ve düğmelerin altında kaybolur.
- **PowerPoint bir grubu küçültünce punto ve harf aralığını ölçeklemez.** Şekil başına elle ölçeklenir.
- **Kaydedilen Excel, son kaydeden kullanıcı kimliğini ve dosyanın tam yolunu kitaba yazar.**
  Paylaşmadan önce belge denetimi çalıştırılır.

## 10. Her aşama bitince

Bir geliştirme turu bittiğinde aynı klasöre iki kayıt yazılır:

- `uygulanan-degisiklikler.md`: istek, karar, nereye uygulandı (dosya, sayfa, hücre), nasıl doğrulandı.
- `asamalar.md`: işin sırası, yakalanan hatalar, bir dahaki sefere kullanılacak kısa liste.

Bu kayıtlar iş sonuna bırakılmaz; aşama bitince yazılır. Kaldığınız yer ve açık işler ayrı bir
devir dosyasında tutulur, böylece yeni bir konuşma oradan devam eder.
