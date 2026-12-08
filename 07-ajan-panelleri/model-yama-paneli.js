export const meta = {
  name: 'model-yama-paneli',
  description: 'Büyük bir JSON içerik modelini paralel yama ajanları, tek birleştirici, dosya başına takip ajanları, mercek denetçileri ve çürütücü-onarıcı ile güncelleme',
  whenToUse: 'Birden çok JSON dosyasından oluşan bir içerik/veri modelinde (veri sözlüğü, durum makinesi, kural motoru, soru kataloğu) aynı anda çok bölüm değişecek ve atıf bütünlüğü bir denetim aracıyla sıfırlanacaksa',
  phases: [
    { title: 'Yama', detail: 'N yama ajanı paralel; her biri kendi anahtarlarının sahibi (yama dosyası ya da tek sahibi olduğu dosya)' },
    { title: 'Birleştirme', detail: 'tek birleştirici: yamaları uygular, eksik alan taleplerini ve kod eşleştirmelerini işler, atıf denetimini sıfırlar' },
    { title: 'Takip', detail: 'dosya başına tek yazarlı takip ajanları paralel (soru kataloğu, terim süpürmesi)' },
    { title: 'Denetim', detail: 'mercek başına bağımsız salt okuma denetçi' },
    { title: 'Onarım', detail: 'tek çürütücü-onarıcı: her bulguyu önce çürütmeye çalışır, yalnız doğrulananı uygular' },
  ],
}

/*
 * MODEL YAMA PANELİ — büyük bir JSON içerik modelini çakışmasız paralel güncelleme kalıbı.
 *
 * NE ZAMAN KULLANILIR
 *   - Belgeleri üreten betiklerin okuduğu bir içerik modeli (ör. veri_modeli.json, surec_ve_mimari.json, kural_motoru.json,
 *     sorular.json) bir sürüm atlıyor ve değişiklik tek ajanın bağlamına sığmıyor.
 *   - Modelin kendi atıf denetim aracı var (her "Tablo.alan" atfı tanımlı mı, durum/geçiş/rol hizası, kod çakışması,
 *     terim kapısı …) ve iş, o aracın TOPLAM HATA 0 demesiyle biter.
 *   Tek dosyalık küçük bir düzeltme için bu panel gereksizdir; uret-denetle-onar.js ya da elle düzeltme yeter.
 *
 * AŞAMALAR
 *   (a) Yama — N ajan paralel. Her ajan yalnız kendi anahtarlarının sahibidir. Varsayılan 'yama' kipinde model dosyasına
 *       DOKUNMAZ, kendi yama dosyasını yazar (biçimi birleştirme betiğinde); deneme birleşimini kendi deneme klasörüne
 *       yapıp KENDİ bölümündeki atıf hatalarını sıfırlar. 'dogrudan' kipindeki ajan tek sahibi olduğu dosyaya yazar.
 *       Ajanlar ayrıca döndürür: onerilen_sorular (modele yazılmaz, takip aşamasına gider), eksik_alan_talepleri (sahibi
 *       olmadığı yapıda ihtiyaç duyduğu alan), kod_eslestirmeleri ("ESKİ → YENİ" / "ESKİ → kaldırıldı").
 *   (b) Birleştirme — tek ajan, bu aşamada modelin tek yazarı: birleştirme betiğini çalıştırır, eksik alan taleplerini
 *       ve kod eşleştirmelerini işler, atıf denetimini sıfırlar.
 *   (c) Takip — paralel; her takip ajanı TEK BİR dosyanın tek yazarıdır (ör. soru kataloğu; dosya başına terim süpürmesi).
 *   (d) Denetim — mercek başına bağımsız denetçi, salt okuma, yalnız kanıtlı bulgu.
 *   (e) Onarım — tek çürütücü-onarıcı (yazma çakışması olmasın diye tek): her bulguyu önce çürütmeye çalışır.
 *
 * NASIL ÇAĞRILIR
 *   Workflow({ name: 'model-yama-paneli', args: {...} })
 *   Workflow({ scriptPath: '<proje kökü>/Tasarim/workflows/model-yama-paneli.js', args: {...} })
 *
 * ARGS ŞEMASI
 *   {
 *     ortak: string,               // bütün ajanlara giden bağlam: model dosyaları, json.dump biçimi, denetim aracı ve
 *                                  //   kontrolleri, deneme birleşimi komutu, Python yolu, dil ve terim kuralları
 *     yama_notu: string,           // 'yama' kipindeki ajanlara eklenen protokol; {KEY} = ajanın anahtarı
 *                                  //   (ör. "çıktın scratch/yama/{KEY}.json; biçim birlestir.py içinde")
 *     gorevler: [                  // ZORUNLU; key benzersiz
 *       { key: string, prompt: string,
 *         mod?: 'yama' | 'dogrudan', // varsayılan 'yama'
 *         dosya?: string }         //   'dogrudan' kipinde ZORUNLU: ajanın tek sahibi olduğu dosya (iki ajan aynı dosyayı alamaz)
 *     ],
 *     birlestirici_prompt: string, // ZORUNLU. Yer tutucular: {YAMA_OZETLERI} {EKSIK_ALAN_TALEPLERI} {KOD_ESLESTIRMELERI}
 *                                  //   {YANITSIZ_YAMALAR}. Kullanılmayanlar istemin sonuna kendiliğinden eklenir.
 *     takipler?: [                 // paralel; her biri bir dosyanın tek yazarı
 *       { key: string, prompt: string, dosya?: string }  // aynı 'dosya' iki takipte olamaz
 *     ],                           //   Yer tutucular: {ONERILEN_SORULAR} {KOD_ESLESTIRMELERI} {EKSIK_ALAN_TALEPLERI}
 *                                  //   {BIRLESTIRME_OZETI} (bunlar kendiliğinden EKLENMEZ: hangi takibin neye ihtiyacı varsa yazın)
 *     lensler?: [ { key: string, odak: string } ],   // boşsa Denetim ve Onarım atlanır (log'a yazılır)
 *     onarim_notu?: string,        // onarıcıya: yedek yeri, hangi denetim 0 kalmalı
 *     denetim_notu?: string,       // denetçilere: hangi dosyalar okunacak, hangi araçla taranacak
 *     soru_notu?: string,          // yama ajanlarına soru biçimi (varsayılan genel metin)
 *     onarim_cap?: number,         // onarıcıya gidecek en çok bulgu (önem sırasıyla); atılanlar dönüşte ve log'da
 *     sozlesme?: string, gecici?: string, kurallar?: string, dil?: string   // kaynak-analizi-paneli ile aynı anlam
 *   }
 *   Bütün istemlerde ayrıca: {KEY} ajanın anahtarı · {GECICI} ajanın geçici klasörü.
 *
 * ÖRNEK ARGS (bir içerik modeli v2 güncellemesinden kısaltılmış; yollar ve adlar sentetiktir)
 *   {
 *     ortak: "BAĞLAM: İçerik modeli v2 güncellemesi (belgeleri üreten betikler bu JSON'ları okur). ÖNCE OKU: istem
 *             scratch/istem.md, terim sözlüğü _uretim/icerik_modeli/terim_sozlugu.json, şube kararları kararlar.json.
 *             Model: _uretim/icerik_modeli/{veri_modeli, surec_ve_mimari, kural_motoru, sorular}.json —
 *             json.dump(..., ensure_ascii=False, indent=1). Denetim aracı: python _uretim/atif_denetimi.py [klasör] --ayrinti
 *             (12 kontrol: Tablo.alan atıfları, durum/geçiş hizası, rol matrisi, kural kodu çakışması, soru bağları,
 *             yasak ifadeler, veri sözlüğü satırları, terim kapısı). Deneme birleşimi: python scratch/birlestir.py
 *             --hedef scratch/deneme/{KEY}. Python: C:/Python/python.exe, PYTHONIOENCODING=utf-8.",
 *     sozlesme: "C:/Proje/scratch/sozlesme.md",
 *     gecici: "C:/Proje/scratch/model_gecici",
 *     yama_notu: "YAMA PROTOKOLÜ: model dosyasına DOĞRUDAN YAZMA. Çıktın scratch/yama/{KEY}.json (biçimi birlestir.py
 *                 içinde; betiği oku). Bitince deneme birleşimini çalıştır, KENDİ bölümündeki atıf hatalarını sıfırla;
 *                 başka ajanın bölümüne ait hatayı yalnız raporla.",
 *     gorevler: [
 *       { key: "vm_yapi", prompt: "veri_modeli.json yapısal güncellemesi: sözleşme §5'teki yeni tabloları mevcut tablo
 *                                  şemasıyla birebir kur; her alana veri sözlüğü satırı; güncellenen tablolara alan ekleri." },
 *       { key: "sm_durum", prompt: "surec_ve_mimari.json durum makinesi: sözleşmedeki durum kodları sırasıyla; geçişler TAM
 *                                   liste (kod, kaynak, hedef, tetikleyici, koruma koşulu, rol, tür). Anlamı aynı kalan geçiş
 *                                   kodunu KORU; kaldırılanı kod_eslestirmeleri'ne 'GC-xx → GC-yy / kaldırıldı' yaz.
 *                                   Emin olmadığın yeni alanı eksik_alan_talepleri'ne yaz (vm_yapi paralel çalışıyor)." },
 *       { key: "kural_motoru", mod: "dogrudan", dosya: "C:/Proje/_uretim/icerik_modeli/kural_motoru.json",
 *         prompt: "kural_motoru.json: sözleşme aralığından yeni kural ailesi ve parametreler; her kuralda formül, girdi
 *                  alanları, kaynak atfı. Bu dosyanın tek yazarı sensin." }
 *     ],
 *     birlestirici_prompt: "1. python scratch/birlestir.py --uygula (yedek alınır); raporunu oku, reddedilen değişimleri
 *                           incele. 2. atif_denetimi.py --ayrinti → 1-11. kontrollerdeki BÜTÜN hataları sıfırla. 3. Sözleşme
 *                           uyumunu betikle doğrula: durum sayısı ve sırası, yeni tablolar, kod aralıkları. Model dosyalarına
 *                           doğrudan yazabilirsin. {YAMA_OZETLERI}",
 *     takipler: [
 *       { key: "sorular", dosya: "C:/Proje/_uretim/icerik_modeli/sorular.json",
 *         prompt: "Soru kataloğunu v2'ye güncelle (önce yedek). Yama ajanlarının önerdiği sorular: {ONERILEN_SORULAR}.
 *                  Yinelenenleri birleştir, mevcut şemaya uy; atif_denetimi 8. ve 10. kontrolleri sıfırla." },
 *       { key: "terim_veri_modeli", dosya: "C:/Proje/_uretim/icerik_modeli/veri_modeli.json",
 *         prompt: "Terim süpürmesi — veri_modeli.json: terim kapısı ihlalleri ve kaldırılan kodlara yapılan atıflar
 *                  ({KOD_ESLESTIRMELERI}); kaynak alıntı alanlarına dokunma; 12. kontrol bu dosyada 0." },
 *       { key: "terim_surec", dosya: "C:/Proje/_uretim/icerik_modeli/surec_ve_mimari.json",
 *         prompt: "Terim süpürmesi — surec_ve_mimari.json (aynı kurallar). {KOD_ESLESTIRMELERI}" }
 *     ],
 *     lensler: [
 *       { key: "yapisal", odak: "YAPISAL TUTARLILIK: ulaşılamayan durum, çıkışı olmayan aktif durum, karar üçlüsünün her
 *                                aktif durumda bulunması, rol/yetki hizası, sözleşmeyle birebir uyum." },
 *       { key: "mesleki", odak: "MESLEKİ DOĞRULUK: terimlerin doğru kullanımı, uydurma madde numarası, kaynak belgedeki
 *                                rakam ve kuralların AYNEN aktarılması." },
 *       { key: "gereksinim", odak: "GEREKSİNİM KAPSAMI: gereksinim izleme listesinde model alanına düşen her gereksinimin
 *                                   modelde karşılığı; kararların korunması." }
 *     ],
 *     denetim_notu: "Model dosyalarını (_uretim/icerik_modeli/*.json) oku, betiklerle tara.",
 *     onarim_notu: "Model dosyalarına doğrudan yaz; önce scratch/yama/_yedek_onarim/ altına kopya. Her düzeltmeden sonra
 *                   atif_denetimi TOPLAM HATA 0 kalmalı."
 *   }
 *
 * AJAN SAYISI VE MALİYET
 *   gorevler + 1 birleştirici + takipler + lensler + (bulgu varsa 1 onarıcı). Örnekteki düzen: 3 + 1 + 3 + 3 + 1 = 11 ajan.
 *   ÖLÇÜLMÜŞ TABAN: önceki panellerde 10-15 ajanlık bir tur ≈ 1,3-1,5 milyon simge ve 15-25 dakika (ajan başına
 *   ortalama ~100 bin). Aşağıdaki rakamlar bu tabana göre TAHMİNDİR; ilk gerçek çalıştırmadan sonra güncelleyin.
 *   Yama ajanı ve birleştirici tabanın birkaç katıdır (büyük JSON'u okur, deneme birleşimini tekrar tekrar koşar);
 *   takip ve denetçi tabana yakındır. 6 yama + 4 takip + 3 mercek için tahmin ≈ 2,5-4 milyon simge ve birkaç saat.
 *   En uzun aşama birleştirmedir: kalan atıf hatalarının hepsi orada kapanır.
 *
 * DÖNÜŞ
 *   { durum, yamalar: [{ key, mod, yazilan, sayimlar, kalan, kod_eslestirmeleri }], yanitsiz_yamalar, birlesim, takipler,
 *     onerilen_sorular, eksik_alan_talepleri, kod_eslestirmeleri, bulgu_sayisi, bulgular, onarima_gitmeyen, onarim,
 *     olculemeyen_adimlar }
 *   durum: TAMAM | KALAN_SORUN_VAR (birleştirici/takip/onarıcı kalanı ya da onarıma gitmeyen bulgu) | OLCULEMEYEN_VAR |
 *          DENETIM_YOK (mercek verilmedi). Onarıcı işin sonunda denetim aracını yeniden çalıştırır (denetim_sonucu).
 *
 * DERSLER
 *   1. Kod adları sözleşmede sabitlenir (durum, tablo, kural, parametre, soru kodları ve aralıkları). Yama ajanları
 *      paralel çalıştığı için biri öbürünün eklediği alanı göremez: emin olmadığı alanı uydurmaz, eksik_alan_talepleri'ne
 *      yazar; birleştirici ekler. Kaldırılan/yeniden adlanan kod kod_eslestirmeleri'ne yazılmazsa eski koda yapılan
 *      atıflar sessizce kırık kalır.
 *   2. Yama protokolü yazma çakışmasını önler: N ajan aynı JSON'a yazarsa son yazan öbürlerini ezer. Doğrudan yazma
 *      yalnız tek sahipli dosyada ve atomik (geçici dosya + yerine taşıma) olur; paralel ajanlar o dosyayı okuyor olabilir.
 *      Betik, aynı dosyanın iki 'dogrudan' ajana ya da iki takibe verilmesini reddeder.
 *   3. Deneme birleşimi her ajanın kendi klasörüne yapılır; ajan yalnız KENDİ bölümündeki hatayı sıfırlar. Başkasının
 *      bölümündeki hatayı düzeltmeye kalkan ajan, o ajanın yamasıyla çakışır.
 *   4. Açık sorular modele yama ajanlarınca yazılmaz; onerilen_sorular olarak toplanır ve soru kataloğunun TEK yazarı olan
 *      takip ajanına {ONERILEN_SORULAR} ile verilir. Hiçbir takip bu yer tutucuyu kullanmıyorsa betik uyarır.
 *   5. Her bulgu önce çürütülür: denetçi salt okur ve kanıt verir; onarıcı aynı yolu açıp değeri kendisi ölçer, tereddütte
 *      düşürür. "Bulgu yoksa boş liste" açıkça yazılır.
 *   6. Ölçülemeyen adım geçmiş sayılmaz: yanıt vermeyen denetçi, çalışmayan denetim aracı 'olculemeyen_adimlar'a girer.
 *   7. Ajanlara Office COM ile açtırılmaz; model JSON olduğu için gerek de yoktur. Uzun betikler Write ile yazılır.
 *   8. Kota dolarsa: journal.jsonl'de tamamlanan yamalar durur; aynı args ve resumeFromRunId ile birleştirmeden sürdürülür.
 */

const A = args || {}
const GOREVLER = Array.isArray(A.gorevler) ? A.gorevler : []
const TAKIPLER = Array.isArray(A.takipler) ? A.takipler : []
const LENSLER = Array.isArray(A.lensler) ? A.lensler : []
const DIL = A.dil || 'Türkçe'

function listeDenetle(liste, ad, alan) {
  const gorulen = new Set()
  liste.forEach((x, i) => {
    if (!x || !x.key) throw new Error(`args.${ad}[${i}]: key eksik`)
    if (!x[alan]) throw new Error(`args.${ad}[${i}] (${x.key}): ${alan} eksik`)
    if (gorulen.has(x.key)) throw new Error(`args.${ad}: '${x.key}' anahtarı iki kez geçiyor`)
    gorulen.add(x.key)
  })
}
function yolNormal(p) { return String(p || '').trim().replace(/\//g, '\\').toLowerCase() }
function tekSahipDenetle(liste, ad) {
  const sahip = {}
  for (const x of liste) {
    if (!x.dosya) continue
    const n = yolNormal(x.dosya)
    if (sahip[n]) throw new Error(`args.${ad}: '${x.dosya}' dosyası hem '${sahip[n]}' hem '${x.key}' ajanına verilmiş — her dosyanın tek yazarı olmalı`)
    sahip[n] = x.key
  }
}

if (!GOREVLER.length) throw new Error('args.gorevler boş: en az bir {key, prompt} verin')
listeDenetle(GOREVLER, 'gorevler', 'prompt')
listeDenetle(TAKIPLER, 'takipler', 'prompt')
listeDenetle(LENSLER, 'lensler', 'odak')
for (const g of GOREVLER) {
  if (g.mod && g.mod !== 'yama' && g.mod !== 'dogrudan') throw new Error(`args.gorevler (${g.key}): mod 'yama' ya da 'dogrudan' olmalı`)
  if (g.mod === 'dogrudan' && !g.dosya) throw new Error(`args.gorevler (${g.key}): 'dogrudan' kipinde dosya zorunlu`)
}
tekSahipDenetle(GOREVLER.filter(g => g.mod === 'dogrudan'), 'gorevler')
tekSahipDenetle(TAKIPLER, 'takipler')
if (!A.birlestirici_prompt) throw new Error('args.birlestirici_prompt boş: yamaları uygulayan ve atıf denetimini sıfırlayan istemi verin')

function guvenliAd(s) { return String(s).replace(/[^A-Za-z0-9_-]+/g, '_') }
// Geçici klasör ayıracı verilen yoldan seçilir (yalnız eğik bölü varsa '/', yoksa ters bölü).
const AYRAC = A.gecici && String(A.gecici).includes('/') && !String(A.gecici).includes('\\') ? '/' : '\\'
function geciciYol(etiket) { return A.gecici ? `${String(A.gecici).replace(/[\\/]+$/, '')}${AYRAC}${guvenliAd(etiket)}` : '' }
function doldur(metin, tablo) {
  let m = String(metin || '')
  for (const k of Object.keys(tablo)) m = m.split('{' + k + '}').join(String(tablo[k]))
  return m
}
function temel(etiket, key) { return { KEY: key || '', GECICI: geciciYol(etiket) || '(geçici klasör ortak bağlamda)' } }

const KURALLAR = A.kurallar || `GENEL KURALLAR:
- Excel / Word / PowerPoint'i COM ile AÇMA (başka bir süreç aynı dosyayla çalışıyor olabilir); dosyaları Read, python
  (json, openpyxl data_only=True, pypdf) ya da hazır dökümlerle oku.
- Kaynak belgelere (xlsx, pdf, docx) yazma; yalnız görevinde ve bu aşamada sana verilen dosyalara yaz.
- Uydurma kaynak atfı yok: her kaynak alanı gerçek bir dosya › sekme/sayfa › sütun/bölüm ya da açıkça "kaynakta yok —
  sistem üretir" olur. Emin olmadığın madde numarasını yazma.
- Kodlar ASCII; metinler doğru Türkçe harfli. Yer tutucu yok ("vb.", "vs.", "...", "…", "TODO", "diğer alanlar").
- Kişi, şirket, kooperatif, personel adı ve kişisel veri yok; kategori yazılır.
- Hiçbir çıktıyı buluta, bir hesaba ya da paylaşım aracına yükleme; her şey yerel dosyadır.
- Uzun Python betiklerini Write ile dosyaya yaz (Bash heredoc çift ters bölüyü teke indirir).
- ${DIL} yaz.`

const OLCULEMEYEN_NOTU = `ÖLÇÜLEMEYEN ADIM: bir denetimi ya da ölçümü çalıştıramadıysan (araç hata verdi, dosya kilitli, betik yarıda
kaldı) onu GEÇTİ sayma; "olculemeyen" listesine "adım — sebep" olarak yaz. Ölçülemeyen adım, geçmiş adım değildir.`

function baglam(etiket) {
  const parca = [A.ortak || '']
  if (A.sozlesme) {
    parca.push(`KOORDİNASYON SÖZLEŞMESİ: ${A.sozlesme} — önce oku. Kod adlarını AYNEN kullan; yeni kod yalnız sözleşmedeki
aralıktan verilir. Sözleşmede olmayan bir ada ihtiyaç duyarsan uydurma, dönüşünde talep olarak yaz.`)
  }
  parca.push(KURALLAR, OLCULEMEYEN_NOTU)
  const g = geciciYol(etiket)
  if (g) parca.push(`GEÇİCİ DOSYALAR: ${g}${AYRAC} altına yaz (klasör yoksa oluştur).`)
  return doldur(parca.filter(Boolean).join('\n\n'), temel(etiket, ''))
}

const YAMA_NOTU = A.yama_notu || `YAMA PROTOKOLÜ: model dosyalarına DOĞRUDAN YAZMA. Değişikliklerini kendi yama dosyana yaz (yolu ve biçimi
ortak bağlamda ya da birleştirme betiğinde tanımlıdır; betiği oku). İşin bitince deneme birleşimini KENDİ deneme klasörüne
çalıştır ve KENDİ bölümündeki denetim hatalarını sıfırla; başka ajanın bölümüne ait hatayı düzeltme, raporla.`
if (!A.yama_notu && GOREVLER.some(g => g.mod !== 'dogrudan')) log("uyarı: args.yama_notu verilmedi — yama dosyasının yolu ve biçimi 'ortak' içinde tanımlı olmalı")

const SORU_NOTU = A.soru_notu || `AÇIK SORULAR: soruları model dosyalarına YAZMA; "onerilen_sorular" olarak döndür (soru kataloğunu ayrı bir ajan
günceller). Her soruda: kod (sözleşmedeki soru kodu aralığından), soru, kaynak (dosya › sekme/sayfa › sütun/bölüm),
neden_onemli, onerilen_kabul (belgelerde uygulanacak kabul), oncelik (YUKSEK/ORTA/DUSUK).`

const DONUS_NOTU = `DÖNÜŞ ALANLARI: "eksik_alan_talepleri" — sahibi olmadığın bir yapıda (başka ajanın tablosu/bölümü) ihtiyaç duyduğun
ama ekleyemediğin alan; birleştirici ekler. "kod_eslestirmeleri" — değiştirdiğin ya da kaldırdığın HER kod için
"ESKİ → YENİ" ya da "ESKİ → kaldırıldı"; birleştirici ve terim süpürmesi eski koda yapılan atıfları bununla çevirir.
Boş olanlar için boş liste döndür.`

const DIZI = { type: 'array', items: { type: 'string' } }
const SAYIMLAR = { type: 'object', additionalProperties: { type: 'number' } }

const YAMA_SEMA = {
  type: 'object',
  properties: {
    yazilan: { type: 'array', items: { type: 'string' }, description: 'yazılan dosyalar (yama ya da sahip olunan dosya)' },
    sayimlar: SAYIMLAR,
    onerilen_sorular: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          kod: { type: 'string' }, soru: { type: 'string' }, kaynak: { type: 'string' },
          neden_onemli: { type: 'string' }, onerilen_kabul: { type: 'string' }, oncelik: { type: 'string' },
        },
        required: ['kod', 'soru', 'kaynak', 'onerilen_kabul'],
      },
    },
    eksik_alan_talepleri: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          hedef: { type: 'string', description: 'tablo / bölüm / JSON yolu' }, alan: { type: 'string' },
          tip: { type: 'string' }, aciklama: { type: 'string' }, kural: { type: 'string' },
        },
        required: ['hedef', 'alan', 'aciklama'],
      },
    },
    kod_eslestirmeleri: DIZI,
    kalan_sorunlar: DIZI,
    notlar: DIZI,
    olculemeyen: DIZI,
  },
  required: ['yazilan', 'sayimlar', 'onerilen_sorular', 'eksik_alan_talepleri', 'kod_eslestirmeleri', 'kalan_sorunlar', 'notlar', 'olculemeyen'],
}

const BIRLESIM_SEMA = {
  type: 'object',
  properties: {
    denetim_sonucu: { type: 'string', description: 'denetim aracının son çıktısının özeti (toplam hata, kontrol başına)' },
    sozlesme_uyumu: DIZI,
    islenen_talepler: DIZI,
    yapilanlar: DIZI,
    kalan_sorunlar: DIZI,
    olculemeyen: DIZI,
  },
  required: ['denetim_sonucu', 'sozlesme_uyumu', 'islenen_talepler', 'yapilanlar', 'kalan_sorunlar', 'olculemeyen'],
}

const TAKIP_SEMA = {
  type: 'object',
  properties: {
    duzeltilen: { type: 'number' },
    sayimlar: SAYIMLAR,
    yapilanlar: DIZI,
    kalan: DIZI,
    olculemeyen: DIZI,
  },
  required: ['duzeltilen', 'sayimlar', 'yapilanlar', 'kalan', 'olculemeyen'],
}

const LENS_SEMA = {
  type: 'object',
  properties: {
    bulgular: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          dosya: { type: 'string' }, yol: { type: 'string', description: 'JSON yolu' },
          mevcut: { type: 'string' }, sorun: { type: 'string' }, kanit: { type: 'string' },
          duzeltme: { type: 'string' }, onem: { type: 'string', enum: ['yuksek', 'orta', 'dusuk'] },
        },
        required: ['dosya', 'yol', 'mevcut', 'sorun', 'kanit', 'duzeltme', 'onem'],
      },
    },
    olculemeyen: DIZI,
  },
  required: ['bulgular', 'olculemeyen'],
}

const ONARIM_SEMA = {
  type: 'object',
  properties: {
    uygulanan: DIZI,
    dusurulen: { type: 'array', items: { type: 'string' }, description: 'çürütülen bulgular, gerekçesiyle' },
    denetim_sonucu: { type: 'string', description: 'düzeltmelerden SONRA yeniden çalıştırılan denetim aracının çıktısı' },
    kalan_sorunlar: DIZI,
    olculemeyen: DIZI,
  },
  required: ['uygulanan', 'dusurulen', 'denetim_sonucu', 'kalan_sorunlar', 'olculemeyen'],
}

// ------------------------------------------------------------------ (a) YAMA
phase('Yama')
log(`${GOREVLER.length} yama ajanı paralel (${GOREVLER.filter(g => g.mod === 'dogrudan').length} doğrudan yazan)`)
const yamaHam = await parallel(GOREVLER.map(g => () => {
  const et = 'yama:' + g.key
  const kip = g.mod === 'dogrudan'
    ? `DOĞRUDAN YAZMA KİPİ: bu aşamada ${g.dosya} dosyasının TEK yazarı sensin; başka model dosyasına yazma (öbür ajanlar
yama dosyası üretiyor). Önce yedek al. Yazımı atomik yap (geçici dosyaya yaz, sonra yerine taşı): paralel ajanlar deneme
birleşimi için bu dosyayı okuyor olabilir.`
    : doldur(YAMA_NOTU, temel(et, g.key))
  return agent(`${baglam(et)}

GÖREVİN (${g.key}):
${doldur(g.prompt, temel(et, g.key))}

${kip}

${SORU_NOTU}

${DONUS_NOTU}`, { label: et, phase: 'Yama', schema: YAMA_SEMA })
}))

const yamalar = GOREVLER.map((g, i) => ({ key: g.key, mod: g.mod || 'yama', r: yamaHam[i] }))
const tamam = yamalar.filter(x => x.r)
const yanitsiz = yamalar.filter(x => !x.r).map(x => x.key)
log(`yama ajanları: ${tamam.length}/${GOREVLER.length} tamam${yanitsiz.length ? ' · yanıtsız: ' + yanitsiz.join(', ') : ''}`)

function tekil(liste, anahtar) {
  const gorulen = new Set(), sonuc = []
  for (const x of liste) { const k = anahtar(x); if (gorulen.has(k)) continue; gorulen.add(k); sonuc.push(x) }
  return sonuc
}
const onerilenSorular = tekil(tamam.flatMap(x => (x.r.onerilen_sorular || []).map(s => ({ ...s, oneren: x.key }))),
  s => `${s.kod || ''}|${(s.soru || '').trim().toLowerCase()}`)
const eksikAlanlar = tekil(tamam.flatMap(x => (x.r.eksik_alan_talepleri || []).map(t => ({ ...t, talep_eden: x.key }))),
  t => `${(t.hedef || '').toLowerCase()}.${(t.alan || '').toLowerCase()}`)
const kodEslesmeleri = tekil(tamam.flatMap(x => (x.r.kod_eslestirmeleri || []).map(k => `${k} [${x.key}]`)), k => k)
log(`toplanan: ${onerilenSorular.length} önerilen soru · ${eksikAlanlar.length} eksik alan talebi · ${kodEslesmeleri.length} kod eşleştirmesi`)

const yamaOzetleri = JSON.stringify(tamam.map(x => ({
  key: x.key, mod: x.mod, yazilan: x.r.yazilan, sayimlar: x.r.sayimlar, kalan_sorunlar: x.r.kalan_sorunlar, notlar: x.r.notlar,
})), null, 1)

// ------------------------------------------------------------------ (b) BİRLEŞTİRME
phase('Birleştirme')
const bTablo = {
  YAMA_OZETLERI: yamaOzetleri,
  EKSIK_ALAN_TALEPLERI: JSON.stringify(eksikAlanlar, null, 1),
  KOD_ESLESTIRMELERI: JSON.stringify(kodEslesmeleri, null, 1),
  YANITSIZ_YAMALAR: yanitsiz.length ? yanitsiz.join(', ') : '(yok)',
}
const bEk = []
if (!A.birlestirici_prompt.includes('{YAMA_OZETLERI}')) bEk.push('YAMA AJANLARININ ÖZETLERİ:\n' + bTablo.YAMA_OZETLERI)
if (!A.birlestirici_prompt.includes('{EKSIK_ALAN_TALEPLERI}')) bEk.push('EKSİK ALAN TALEPLERİ (her birini ekle ya da neden eklemediğini yaz):\n' + bTablo.EKSIK_ALAN_TALEPLERI)
if (!A.birlestirici_prompt.includes('{KOD_ESLESTIRMELERI}')) bEk.push('KOD EŞLEŞTİRMELERİ (eski koda yapılan atıfları BÜTÜN model dosyalarında yenisine çevir; kaldırılanlara yapılan atıfı kaldır ya da gerekçeyle yeni koda bağla):\n' + bTablo.KOD_ESLESTIRMELERI)
if (yanitsiz.length && !A.birlestirici_prompt.includes('{YANITSIZ_YAMALAR}')) bEk.push(`YANITSIZ YAMA AJANLARI: ${bTablo.YANITSIZ_YAMALAR} — bu bölümler güncellenmedi. Onların işini kendin yapmaya kalkma; denetim hatası bu bölümlerden geliyorsa kalan_sorunlar'a yaz.`)

const birlesim = await agent(`${baglam('birlestirici')}

GÖREVİN (birleştirici): yama ajanları işini bitirdi. Bu aşamada model dosyalarının TEK yazarı sensin.
${doldur(A.birlestirici_prompt, { ...temel('birlestirici', 'birlestirici'), ...bTablo })}

${bEk.join('\n\n')}

Her düzeltmeden sonra denetim aracını yeniden çalıştır. Kalan hatayı "kalan_sorunlar"a kontrol numarası ve sebebiyle yaz;
denetim aracını çalıştıramadıysan "olculemeyen"e yaz — denetim sonucunu tahminle doldurma.`,
  { label: 'birlestirici', phase: 'Birleştirme', schema: BIRLESIM_SEMA })
if (!birlesim) log('birleştirici yanıt vermedi — takip ve denetim yine çalışacak, ama model birleşmemiş olabilir (olculemeyen_adimlar)')
else log(`birleştirme: ${birlesim.denetim_sonucu} · kalan ${birlesim.kalan_sorunlar.length}`)

// ------------------------------------------------------------------ (c) TAKİP
phase('Takip')
const tTablo = {
  ONERILEN_SORULAR: JSON.stringify(onerilenSorular, null, 1),
  KOD_ESLESTIRMELERI: bTablo.KOD_ESLESTIRMELERI,
  EKSIK_ALAN_TALEPLERI: bTablo.EKSIK_ALAN_TALEPLERI,
  BIRLESTIRME_OZETI: JSON.stringify(birlesim || { durum: 'birleştirici yanıt vermedi' }, null, 1),
}
if (onerilenSorular.length && !TAKIPLER.some(t => t.prompt.includes('{ONERILEN_SORULAR}'))) {
  log(`uyarı: ${onerilenSorular.length} önerilen soru var ama hiçbir takip isteminde {ONERILEN_SORULAR} yok — sorular yalnız dönüşte kalır`)
}
let takipHam = []
if (TAKIPLER.length) {
  takipHam = await parallel(TAKIPLER.map(t => () => {
    const et = 'takip:' + t.key
    const sahiplik = t.dosya
      ? `Bu aşamada ${t.dosya} dosyasının TEK yazarı sensin; başka dosyaya yazma (öbür takip ajanları paralel çalışıyor ve her
birinin kendi dosyası var). Yazmadan önce yedek al; kaynak alıntı alanlarına (kaynak, kanıt, başlık) dokunma.`
      : 'Takip ajanları paralel çalışıyor: yalnız görevinde adı geçen dosyaya yaz.'
    return agent(`${baglam(et)}

GÖREVİN (${t.key}):
${doldur(t.prompt, { ...temel(et, t.key), ...tTablo })}

${sahiplik}
Diğer denetimlerde YENİ hata üretme; işin sonunda denetim aracını yeniden çalıştırıp sonucunu yaz.`,
      { label: et, phase: 'Takip', schema: TAKIP_SEMA })
  }))
} else log('takip ajanı tanımlı değil — aşama atlandı')
const takipler = TAKIPLER.map((t, i) => ({ key: t.key, dosya: t.dosya || null, r: takipHam[i] || null }))

// ------------------------------------------------------------------ (d) DENETİM
phase('Denetim')
let lensHam = []
if (LENSLER.length) {
  lensHam = await parallel(LENSLER.map(l => () => {
    const et = 'denetci:' + l.key
    return agent(`${baglam(et)}

GÖREVİN: bağımsız DENETÇİ (salt okuma; hiçbir dosyaya YAZMA). Odak: ${doldur(l.odak, temel(et, l.key))}
${A.denetim_notu || ''}
YALNIZ kanıtlı bulgu yaz: her bulguda dosya + JSON yolu + mevcut değer + neden yanlış (kanıt: sözleşme/istem/kaynak satırı)
+ önerilen düzeltme. Bulgu YOKSA boş liste döndür — uydurma bulgu en büyük hatadır.`,
      { label: et, phase: 'Denetim', schema: LENS_SEMA })
  }))
} else log('mercek tanımlı değil — Denetim ve Onarım atlandı')
const sira = { yuksek: 0, orta: 1, dusuk: 2 }
const bulgularTum = LENSLER.flatMap((l, i) => (lensHam[i] && lensHam[i].bulgular ? lensHam[i].bulgular : []).map(b => ({ lens: l.key, ...b })))
bulgularTum.sort((a, b) => (sira[a.onem] ?? 3) - (sira[b.onem] ?? 3))
const CAP = Number.isFinite(A.onarim_cap) && A.onarim_cap > 0 ? A.onarim_cap : Infinity
const bulgular = bulgularTum.slice(0, CAP)
const onarimaGitmeyen = bulgularTum.slice(bulgular.length)
if (LENSLER.length) log(`denetim bulgusu: ${bulgularTum.length} (${LENSLER.map((l, i) => `${l.key}:${lensHam[i] ? (lensHam[i].bulgular || []).length : 'YANITSIZ'}`).join(' ')})`)
if (onarimaGitmeyen.length) log(`onarim_cap=${CAP}: ${onarimaGitmeyen.length} düşük öncelikli bulgu onarıma gönderilmedi (dönüşte 'onarima_gitmeyen')`)

// ------------------------------------------------------------------ (e) ONARIM
phase('Onarım')
let onarim = null
if (bulgular.length) {
  onarim = await agent(`${baglam('onarici')}

GÖREVİN (çürütücü + onarıcı): bağımsız denetçilerin bulguları aşağıda. Bu aşamada model dosyalarının TEK yazarı sensin.
HER bulguyu önce ÇÜRÜTMEYE çalış: dosyada yolu aç, değeri kendin ölç, sözleşme / istem / kararlar / kaynakla karşılaştır.
Yalnız doğrulanan bulguyu uygula; tereddütte bulguyu düşür ve gerekçesini "dusurulen"e yaz. Bir düzeltme başka bir denetimi
bozuyorsa uygulama, gerekçesiyle düşür.
KAPANIŞ: işin sonunda ortak bağlamdaki denetim aracını yeniden çalıştır ve çıktısını "denetim_sonucu"na yaz; kalan hatayı
"kalan_sorunlar"a yaz. Aracı çalıştıramadıysan sonucu tahminle doldurma, "olculemeyen"e yaz.
${A.onarim_notu || ''}
BULGULAR (${bulgular.length}):
${JSON.stringify(bulgular, null, 1)}`, { label: 'onarici', phase: 'Onarım', schema: ONARIM_SEMA })
  if (!onarim) log(`onarıcı yanıt vermedi — ${bulgular.length} bulgu açık kaldı`)
  else log(`onarım: ${onarim.uygulanan.length} uygulandı, ${onarim.dusurulen.length} düşürüldü · ${onarim.denetim_sonucu}`)
} else if (LENSLER.length) log('doğrulanacak bulgu yok — onarım atlandı')

// ------------------------------------------------------------------ DÖNÜŞ
const olculemeyen_adimlar = [
  ...yanitsiz.map(k => `yama:${k} — ajan yanıt vermedi`),
  ...tamam.flatMap(x => (x.r.olculemeyen || []).map(a => `yama:${x.key} — ${a}`)),
  ...(birlesim ? (birlesim.olculemeyen || []).map(a => `birlestirici — ${a}`) : ['birlestirici — ajan yanıt vermedi']),
  ...takipler.flatMap(t => t.r ? (t.r.olculemeyen || []).map(a => `takip:${t.key} — ${a}`) : [`takip:${t.key} — ajan yanıt vermedi`]),
  ...LENSLER.flatMap((l, i) => lensHam[i] ? (lensHam[i].olculemeyen || []).map(a => `denetci:${l.key} — ${a}`) : [`denetci:${l.key} — ajan yanıt vermedi`]),
  ...(onarim ? (onarim.olculemeyen || []).map(a => `onarici — ${a}`) : (bulgular.length ? ['onarici — ajan yanıt vermedi'] : [])),
]
if (olculemeyen_adimlar.length) log(`OLCULEMEYEN ADIM VAR (${olculemeyen_adimlar.length}) — bu adımlar geçmiş sayılmadı`)

// Genel durum: ölçülemeyen > kalan sorun > denetlenmedi > tamam (kalan = birleştirici, takip, onarıcı ve onarıma gitmeyen).
const kalanSayisi = (birlesim ? (birlesim.kalan_sorunlar || []).length : 0)
  + takipler.reduce((n, t) => n + (t.r ? (t.r.kalan || []).length : 0), 0)
  + (onarim ? (onarim.kalan_sorunlar || []).length : 0)
  + onarimaGitmeyen.length
let durum
if (olculemeyen_adimlar.length) durum = 'OLCULEMEYEN_VAR'
else if (kalanSayisi) durum = 'KALAN_SORUN_VAR'
else if (!LENSLER.length) durum = 'DENETIM_YOK'
else durum = 'TAMAM'
log('durum: ' + durum + (kalanSayisi ? ' (kalan ' + kalanSayisi + ')' : ''))

return {
  durum,
  yamalar: yamalar.map(x => ({
    key: x.key, mod: x.mod,
    yazilan: x.r ? x.r.yazilan : null, sayimlar: x.r ? x.r.sayimlar : null,
    kalan: x.r ? x.r.kalan_sorunlar : null, kod_eslestirmeleri: x.r ? x.r.kod_eslestirmeleri : null,
  })),
  yanitsiz_yamalar: yanitsiz,
  birlesim,
  takipler,
  onerilen_sorular: onerilenSorular,
  eksik_alan_talepleri: eksikAlanlar,
  kod_eslestirmeleri: kodEslesmeleri,
  bulgu_sayisi: bulgularTum.length,
  bulgular: bulgularTum,
  onarima_gitmeyen: onarimaGitmeyen,
  onarim,
  olculemeyen_adimlar,
}
