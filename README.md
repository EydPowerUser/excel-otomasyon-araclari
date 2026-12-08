<p align="center">
  <img src="docs/banner.jpg" alt="Excel Otomasyon Araçları" width="860">
</p>

# Excel otomasyon araçları

[![Lisans: MIT](https://img.shields.io/badge/lisans-MIT-2e7d32.svg)](LICENSE)
![Platform: Windows](https://img.shields.io/badge/platform-Windows-555555.svg)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-555555.svg)
![PowerShell 7](https://img.shields.io/badge/powershell-7-555555.svg)

Excel kitaplarına içindekileri bozmadan yazan, sonucu gerçek Excel'de doğrulayan ve VBA modüllerini
güvenle yöneten küçük araçlar. Her biri gerçek bir işte, gerçek bir hatadan sonra yazıldı ve tek bir
sorunu çözer.

> English: small tools for writing to Excel workbooks without destroying what is already in them
> (shapes, pivot tables, charts, external links), verifying the result in real Excel, and handling VBA
> modules safely. Comments and messages are in Turkish. The verification scripts need Windows and
> desktop Excel.

## Sorun

openpyxl ile bir kitabı açıp kaydetmek, kitaplığın tanımadığı her şeyi siler: hücreye bağlı şekiller,
pivot tablolar, harita grafikleri, dış bağlantılar. Kitap hatasız açıldığı için kayıp çoğu zaman günler
sonra fark edilir.

Buradaki motor kitabı açıp yeniden yazmaz. Yeni sayfayı dosyanın zip paketine ekler; var olan sayfa,
şekil ve grafik parçalarına dokunmaz, yalnız kayıt parçalarını (`workbook.xml`, ilişkiler, içerik
türleri, stiller) günceller. Depodaki örnek kitapla ölçülen fark:

| | parça | sayfa | çizim | şekil | hücreye bağlı şekil |
|---|---:|---:|---:|---:|---:|
| Kaynak kitap | 14 | 2 | 1 | 2 | 1 |
| openpyxl ile aç ve kaydet | 10 | 2 | 0 | 0 | 0 |
| `excel_motoru.py` ile iki sayfa ekle | 16 | 4 | 1 | 2 | 1 |

Tabloyu kendi makinenizde yeniden üretebilirsiniz: `python ornekler/openpyxl_kayip_testi.py`

## Hızlı başlangıç

```
git clone https://github.com/EydPowerUser/excel-otomasyon-araclari.git
cd excel-otomasyon-araclari
python -m pip install -r requirements.txt

python ornekler/openpyxl_kayip_testi.py
copy ornekler\ornek_envanter.xlsx deneme.xlsx
python 01-excel-motoru/excel_motoru.py deneme.xlsx --task "profil"
pwsh -File 04-dogrulama/xlcalc.ps1 -File deneme.xlsx -Out deneme.json
```

Üçüncü komut `deneme.xlsx` içine `VERİ PROFİLİ` ve `YAPI ÖZETİ` sayfalarını ekler, yanına
`deneme.xlsx.bak` yedeğini bırakır. Dördüncü komut kitabı gerçek Excel'de açar, baştan hesaplatır ve
sonucu `deneme.json` dosyasına yazar; içinde `"opened": true` görmeli, `errors` altında her sayfanın karşısı boş olmalıdır.

Dosyaya yazmadan yalnız sonucu görmek için `--dry-run`, öteki görevler ve seçenekler için
`python 01-excel-motoru/excel_motoru.py --help`.

## Gerekenler

- Windows ve masaüstü Excel (`.ps1` betikleri Excel'i COM ile açar)
- Python 3.10 ya da üstü
- PowerShell 7 (`pwsh`)
- İş akışı betiklerini sınamak için Node.js

Python araçlarının çoğu Excel olmadan da çalışır; Excel yalnız doğrulama ve görünüm betikleri için gerekir.

## Araçlar

### 01-excel-motoru

| Araç | Ne yapar |
|---|---|
| `excel_motoru.py` | Kitabın profilini, istatistiğini, pivotunu ya da yapı özetini çıkarır ve sonucu kitabın içine yeni sayfa olarak ekler. |
| `sil_sayfa.py` | Bir sayfayı paketteki artıklarıyla birlikte siler. |
| `kosullu_temizle.py` | `#REF!` içeren ölü koşullu biçim kurallarını bulur. |
| `cache_dogrula.py` | Dosyaya yazılan değerleri Excel'in hesapladığı değerlerle hücre hücre karşılaştırır. |
| `tablolar.py` | Paket düzeyinde Excel Tablosu üretir. |
| `kartlar.py` | Köprülü kart şekilleri üretir. |

### 02-gorunum

| Araç | Ne yapar |
|---|---|
| `duzen.py` | Kutulu tablo kurar, sütun genişliğini içerikten hesaplar. |
| `tasma_kontrol.ps1` | Sığmayan sayıyı, taşan metni ve çakışan şekli gerçek Excel'e ölçtürerek bulur. |
| `sayfa_pdf.ps1` | Bir sayfanın verilen aralığını gözle kontrol için PDF'e döker. |
| `sunum_gorsel_kontrol.ps1` | Bir sunumun her slaytını gözle kontrol için PNG'ye çevirir (PowerPoint gerekir). |

### 03-vba

| Araç | Ne yapar |
|---|---|
| `lint_vba.py` | `.bas` dosyalarını içe aktarmadan önce derleme hatasına karşı denetler. Derleme hatası Excel'i kod düzenleyicide kilitlediği için bu denetim önce yapılır. |
| `turkce_sozluk.py` | ASCII yazılmış etiketleri doğru Türkçe harflere çevirir. |
| `sertifika_olustur.ps1`, `IMZALAMA.md` | Makro imzalamak için sertifika üretir ve adımları anlatır. |

### 04-dogrulama

| Araç | Ne yapar |
|---|---|
| `xlcalc.ps1` | Kitabı onarımsız açar, tam hesaplatır, sayfa başına formül hatalarını sayar, istenirse köprüleri tek tek tıklar. |
| `makro_egzersiz.ps1` | Parametresiz her makroyu kopya üzerinde çalıştırıp çalışma zamanı hatası arar. |
| `yazim_kontrol.py` | Harfi bozulmuş Türkçe sözcük arar (`turkce_kelimeler.json` ile). |
| `excel_kaydet.ps1` | Kitabı Excel'de açıp hesaplatarak kaydeder. |

### 05-pano-harita

| Araç | Ne yapar |
|---|---|
| `dashboard_cloner.py` | Bir panoyu şekilleri, grafikleri ve medyasıyla başka kitaba klonlar, başvuruları yeni kitaba yönlendirir. |
| `turkey_map.py` | İl sınırlarından çevrimdışı vektör Türkiye haritası çizer. |
| `pano_pptx_olc.py` | Üretilen sunumun panoyu gerçekten taşıyıp taşımadığını paket düzeyinde ölçer. |

### 07-ajan-panelleri

Claude Code `Workflow` aracı için çok ajanlı iş akışı betikleri: tasarım, denetim, kaynak analizi, model
yaması, belge üretimi, üret-denetle-onar. `wf_denetle.mjs` ve `wf_calistir.mjs` bu betikleri ajan
çağırmadan sınar:

```
cd 07-ajan-panelleri
node wf_denetle.mjs .
node wf_calistir.mjs
```

İki komut da `TOPLAM HATA: 0` ile bitmelidir.

### ornekler ve KURALLAR.md

`ornekler/` içinde sentetik 12 kayıtlı bir envanter kitabı, onu üreten betikler ve motorun çıktısı
vardır. `ornek_dosya_uret.py` kitabı sıfırdan üretir, hücreye bağlı şekli `ornek_sekil_ekle.ps1` ekler.
`KURALLAR.md`, yapay zekâ yardımcısıyla Excel ve VBA işi yaparken uyulan çalışma kurallarıdır.

## Tasarım ilkeleri

Araçların hepsi aynı birkaç kurala uyar.

1. Var olana dokunma. Yeni içerik pakete eklenir, kitap baştan yazılmaz.
2. Önce yedek. Yazmadan önce `.bak` alınır; var olan `.bak` üzerine yazılmaz, böylece ilk yedek gerçek
   özgün dosya olarak kalır. Yazım geçici dosyaya yapılır ve tek adımda yerine konur.
3. Üzerine yazma. Sayfa adı çakışırsa yeni sayfaya sayısal ek verilir; `--replace` yalnız açıkça
   istenince çalışır.
4. Excel'e sor. "Dosya açılıyor" kanıt değildir. Kanıt, kitabın gerçek Excel'de onarımsız açılması,
   baştan hesaplanması ve hata taramasından temiz çıkmasıdır.
5. Ölçülemeyen adım geçmiş sayılmaz. Bir denetim koşamadıysa sonuç "geçti" değil "ölçülmedi" olur.

## Bilinen sınırlar

- Araçlar Türkçe Excel ve Türkçe sayfa adlarıyla geliştirildi. Yorumlar ve çıktı iletileri Türkçedir.
- Birkaç dosyada ilk yazıldığı kitabın sayfa adları varsayılan değer olarak durur (`kartlar.py` içindeki
  kart listesi, `tasma_kontrol.ps1` içindeki pano adları). Kendi kitabınıza göre değiştirin.
- `turkey_map.py` il sınırlarını bir GeoJSON dosyasından okur; dosya bu depoda yoktur. 81 ilin sınırını
  içeren herhangi bir açık veri kümesi kullanılabilir.
- Otomatik test takımı yoktur. Her araç gerçek Excel'de elle doğrulandı.

## Katkı

Hata bildirimi ve düzeltme önerileri kabul edilir. En değerli katkı, örnek kitap üzerinde araç başına
test yazmaktır. Bir düzeltme gönderirken hangi Excel sürümünde denediğinizi ve dosyanın onarımsız
açıldığını belirtin.

## Lisans ve yazar

MIT lisansı; ayrıntı `LICENSE` dosyasındadır. Yazan: Emre Yasin Dündar ([emreyasin.com](https://emreyasin.com)).

Bu proje Microsoft ile bağlantılı değildir. Excel, Microsoft Corporation'ın tescilli markasıdır.
