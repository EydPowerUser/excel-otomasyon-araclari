# Excel otomasyon araçları

Excel kitaplarına bozmadan yazmak, yapılan işi gerçek Excel'de doğrulamak ve VBA modüllerini
güvenle yönetmek için yazılmış küçük araçlar. Hepsi gerçek bir işte, gerçek bir hatadan sonra
yazıldı; her biri tek bir sorunu çözer.

Çıkış noktası şu gözlemdir: openpyxl ile bir kitabı açıp kaydetmek, içindeki şekilleri, pivot
tabloları, harita grafiklerini ve dış bağlantıları siler. Buradaki motor, yeni sayfayı dosyanın
zip paketine doğrudan ekler ve var olan parçalara dokunmaz. `ornekler/openpyxl_kayip_testi.py`
farkı sayıyla gösterir.

## Gerekenler

- Windows ve masaüstü Excel (`.ps1` betikleri Excel'i COM ile açar)
- Python 3.10 ya da üstü: `python -m pip install -r requirements.txt`
- PowerShell 7 (`pwsh`)
- İş akışı betiklerini sınamak için Node.js

## Klasörler

| Klasör | İçindekiler |
|---|---|
| `01-excel-motoru/` | `excel_motoru.py` kitabın profilini çıkarır ve sonucu kitabın içine yeni sayfa olarak ekler. `sil_sayfa.py` bir sayfayı artıklarıyla siler. `kosullu_temizle.py` `#REF!` içeren ölü koşullu biçim kurallarını bulur. `cache_dogrula.py` yazılan değerleri Excel'in hesapladığıyla karşılaştırır. `tablolar.py` ve `kartlar.py` paket düzeyinde Excel Tablosu ve köprülü kart şekilleri üretir. |
| `02-gorunum/` | `duzen.py` kutulu tablo kurar ve sütun genişliğini içerikten hesaplar. `tasma_kontrol.ps1` sığmayan sayıyı, taşan metni ve çakışan şekli gerçek Excel'e ölçtürerek bulur. `sayfa_pdf.ps1` ve `sunum_gorsel_kontrol.ps1` gözle kontrol için PDF ve PNG üretir. |
| `03-vba/` | `lint_vba.py` `.bas` dosyalarını içe aktarmadan önce derleme hatasına karşı denetler. `turkce_sozluk.py` ASCII yazılmış etiketleri doğru Türkçe harflere çevirir. `sertifika_olustur.ps1` ve `IMZALAMA.md` makro imzalama içindir. |
| `04-dogrulama/` | `xlcalc.ps1` kitabı onarımsız açar, tam hesaplatır, hata sayar ve köprüleri tıklar. `makro_egzersiz.ps1` parametresiz her makroyu çalıştırıp çalışma zamanı hatası arar. `yazim_kontrol.py` harfi bozulmuş Türkçe sözcük arar. `excel_kaydet.ps1` kitabı Excel'de açıp hesaplatarak kaydeder. |
| `05-pano-harita/` | `dashboard_cloner.py` bir panoyu (şekil, grafik, medya) başka kitaba klonlar. `turkey_map.py` il sınırlarından çevrimdışı vektör Türkiye haritası çizer. `pano_pptx_olc.py` üretilen sunumun panoyu gerçekten taşıyıp taşımadığını ölçer. |
| `07-ajan-panelleri/` | Claude Code `Workflow` aracı için çok ajanlı iş akışı betikleri (tasarım, denetim, kaynak analizi, model yaması, belge üretimi, üret-denetle-onar). `wf_denetle.mjs` ve `wf_calistir.mjs` bu betikleri ajan çağırmadan sınar. |
| `ornekler/` | Sentetik 12 kayıtlı örnek envanter, onu üreten betik ve motorun çıktısı. |

`KURALLAR.md`, yapay zekâ yardımcısıyla Excel ve VBA işi yaparken uyulan çalışma kurallarıdır.

## İlk deneme

```
python ornekler/openpyxl_kayip_testi.py
copy ornekler\ornek_envanter.xlsx deneme.xlsx
python 01-excel-motoru/excel_motoru.py deneme.xlsx --task "profil"
pwsh -File 04-dogrulama/xlcalc.ps1 -File deneme.xlsx -Out deneme.json
```

Motor, verilen dosyanın içine yeni sayfa ekler ve yanına `.bak` yedeği bırakır; bu yüzden kopyada
deneyin. `ornekler/ornek_dosya_uret.py` örnek kitabı sıfırdan üretir, ama içindeki hücreye bağlı
şekli `ornek_sekil_ekle.ps1` ekler; yalnız ilkini çalıştırırsanız kayıp testinde şekil sayısı 0 görünür.

İş akışı betiklerini sınamak için:

```
cd 07-ajan-panelleri
node wf_denetle.mjs .
node wf_calistir.mjs
```

İki komut da `TOPLAM HATA: 0` ile bitmelidir.

## Bilinen sınırlar

- Araçlar Türkçe Excel ve Türkçe sayfa adlarıyla geliştirildi. Yorumlar ve çıktı iletileri Türkçedir.
- Birkaç dosyada ilk yazıldığı kitabın sayfa adları varsayılan değer olarak durur
  (`kartlar.py` içindeki kart listesi, `tasma_kontrol.ps1` içindeki pano adları). Kendi kitabınıza
  göre değiştirin.
- `turkey_map.py` il sınırlarını bir GeoJSON dosyasından okur; dosya bu depoda yoktur. 81 ilin
  sınırını içeren herhangi bir açık veri kümesi kullanılabilir.
- Otomatik test takımı yoktur. Her araç gerçek Excel'de elle doğrulandı; katkı için en değerli iş,
  örnek kitap üzerinde araç başına test yazmaktır.

## Katkı

Hata bildirimi ve düzeltme önerileri kabul edilir. Bir düzeltme gönderirken hangi Excel sürümünde
denediğinizi ve dosyanın onarımsız açıldığını belirtin.

## Lisans ve yazar

MIT lisansı; ayrıntı `LICENSE` dosyasındadır. Yazan: Emre Yasin Dündar ([emreyasin.com](https://emreyasin.com)).
