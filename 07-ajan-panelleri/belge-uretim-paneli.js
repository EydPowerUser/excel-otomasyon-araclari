export const meta = {
  name: 'belge-uretim-paneli',
  description: 'Çok belgeli paket üretimi: belge ve modül ajanları paralel, birleştiriciler, gereksinim/çapraz/görsel/terim denetçileri, belge başına çürütücü-onarıcı, son kapı',
  whenToUse: 'Aynı içerik modelinden beslenen birden çok belge (sunum, bilgi notu, uzun teknik belge, akış şemaları) birlikte üretilip birbirine ve modele tutarlılığı denetlenecekse',
  phases: [
    { title: 'Üretim', detail: 'belge ajanları ve modül ajanları paralel; her ajan yalnız kendi üretici dosyasına yazar' },
    { title: 'Birleştirme', detail: 'modüllerden ya da yarılardan bütün belgeyi kuran birleştiriciler' },
    { title: 'Denetim', detail: 'salt okuma denetçiler: belge başına gereksinim, çapraz tutarlılık, görsel, terim' },
    { title: 'Onarım', detail: 'belge başına çürütücü-onarıcı; bulgular belge alanına göre dağıtılır' },
    { title: 'Son kapı', detail: 'bütün belgelerde denetim araçları son kez; sayfa/slayt sayıları' },
  ],
}

/*
 * BELGE ÜRETİM PANELİ — çok belgeli paket: üret → birleştir → denetle → belge başına onar → son kapı.
 *
 * NE ZAMAN KULLANILIR
 *   - Bir içerik modelinden (JSON) beslenen 3-6 belgelik bir paket (yönetici sunumu, sade sunum, makam bilgi notu, yüzlerce
 *     sayfalık teknik belge, akış şemaları) aynı turda yeniden üretilecekse.
 *   - Uzun bir belge, birbirine dokunmayan parçalara (sunumun iki yarısı, şema modülleri) bölünüp paralel yazılacak ve bir
 *     birleştirici tarafından bütünlenecekse.
 *   Tek bir çıktı için uret-denetle-onar.js daha ucuzdur.
 *
 * KAVRAMLAR
 *   belge       — kendi başına bir çıktı üreten ajan (üretici betiğinin tek yazarı).
 *   modül       — bir belgenin parçasını yazan ajan; ortak kite (çizim yardımcıları, stil) DOKUNMAZ, gereken yardımcıyı kendi
 *                 dosyasına yazar. 'modul_notu' bütün modül ajanlarına eklenir.
 *   birleştirici— 'girdiler' listesindeki belge/modül özetlerini alır, bütün belgeyi üretir, parçalar arası görsel ve sayısal
 *                 tutarlılığı sağlar; düzeltmeyi ilgili parçada yapar.
 *   denetçi     — salt okuma. 'her_belge: true' ise onarım hedeflerindeki her belge için ayrı bir kopyası çalışır.
 *   onarım      — onarim_hedefleri'ndeki her belge için bir ajan; yalnız o belgenin bulgularını alır ve yalnız o belgenin
 *                 üretici dosyalarına yazar (onarıcılar paralel çalışır).
 *
 * NASIL ÇAĞRILIR
 *   Workflow({ name: 'belge-uretim-paneli', args: {...} })
 *   Workflow({ scriptPath: '<proje kökü>/Tasarim/workflows/belge-uretim-paneli.js', args: {...} })
 *
 * ARGS ŞEMASI
 *   {
 *     ortak: string,                         // bağlam: istem, tasarım brifi, içerik modeli, denetim aracı (kontrol.py),
 *                                            //   görüntüleme aracı (PNG'ye çevirir, Office'i kendi kilidiyle sıraya sokar)
 *     belgeler: [ { key, prompt } ],         // en az belgeler + moduller toplamı bir öğe olmalı
 *     moduller?: [ { key, prompt } ],
 *     modul_notu?: string,                   // bütün modül ajanlarına (ör. "ortak kite ve başka modüle dokunma")
 *     birlestiriciler?: [ { key, prompt, girdiler?: [key] } ],  // girdiler yoksa bütün üretim özetleri verilir
 *     denetciler: [ { key, prompt, her_belge?: boolean } ],
 *     onarim_hedefleri: { <belge>: "üretici dosya(lar)" },      // ZORUNLU; anahtarları bulguların 'belge' alanının
 *                                            //   izinli değerleridir (şemada enum) ve onarım bu anahtarlara göre dağıtılır
 *     ciktilar?: { <belge>: "çıktı dosyası yolu" },             // {DOSYA} ve {CIKTILAR} yer tutucuları için
 *     onarim_notu?: string,                  // bütün onarıcılara
 *     son_kapi_prompt?: string,              // yoksa Son kapı atlanır (log'a yazılır)
 *     donus_semasi?: object,                 // üretici/birleştirici dönüş şeması (kök type:'object'); yoksa varsayılan
 *     sozlesme?: string, gecici?: string, kurallar?: string, dil?: string
 *   }
 *   Yer tutucular: her istemde {KEY} ve {GECICI}; birleştiricide {GIRDI_OZETLERI} (yoksa sona eklenir); denetçide
 *   {BELGE} (her_belge kopyasının belgesi), {DOSYA} (ciktilar[BELGE]), {CIKTILAR} (bütün çıktılar, satır satır).
 *
 * ÖRNEK ARGS (bir tasarım paketi v2 üretim turundan kısaltılmış; yollar ve adlar sentetiktir)
 *   {
 *     ortak: "BAĞLAM: Tasarım paketi v2 — BELGE ÜRETİMİ. ÖNCE OKU: istem scratch/istem.md (3. aşamadaki belge tanımları
 *             birebir), tasarım brifi _uretim/TASARIM_BRIFI.md (antet, renkler, slayt planı, dil), sözleşme, terim sözlüğü,
 *             gereksinim izleme scratch/analiz/A_gereksinim.json. İÇERİK: _uretim/icerik_modeli/*.json; sayılar modelden
 *             okunur, uydurulmaz. Python: C:/Python/python.exe, PYTHONIOENCODING=utf-8. DENETİM: python _uretim/kontrol.py
 *             <dosya adı parçası> → HATA 0. GÖRÜNTÜ: python _uretim/goruntule.py <dosya> <klasör> [ölçek] → PNG
 *             (PowerPoint'i kendi kilidiyle sıraya sokar, beklemesi normaldir); ürettiğin HER sayfaya/slayta Read ile bak.",
 *     sozlesme: "C:/Proje/scratch/sozlesme.md",
 *     gecici: "C:/Proje/scratch/uretim",
 *     ciktilar: { "01": "C:/Proje/teslim/01_Sunum.pptx", "02": "C:/Proje/teslim/02_Bilgi_Notu.pdf",
 *                 "04": "C:/Proje/teslim/04_Akis_Semalari.pdf" },
 *     belgeler: [
 *       { key: "01a", prompt: "01 sunumunun 1-9. slaytları. Dosyan YALNIZ _uretim/sunum_a.py (sunum_b.py'yi başka ajan
 *                              yazıyor; sunum_kit.py ortak — DEĞİŞTİRME). Deneme: python _uretim/01_Sunum.py --yalniz a
 *                              --cikti {GECICI}/01a.pptx. Dokuz slaytın HER BİRİNE bak." },
 *       { key: "01b", prompt: "01 sunumunun 10-18. slaytları. Dosyan YALNIZ _uretim/sunum_b.py (aynı kurallar)." },
 *       { key: "02", prompt: "Bilgi notu: _uretim/02_Bilgi_Notu.py → teslim/02_Bilgi_Notu.pdf, A4 dikey, 5-6 sayfa;
 *                             resmî üslup; yetim başlık olmamalı. kontrol.py 02 → HATA 0; HER sayfaya bak." }
 *     ],
 *     moduller: [
 *       { key: "m1", prompt: "04 belgesinin modülü akis_m1.py: Şema 1 ana orkestrasyon (A4 yatay). Deneme:
 *                             python _uretim/04_Akis.py --yalniz m1 --cikti {GECICI}/04_m1.pdf; yerleşim denetimi 0." },
 *       { key: "m2", prompt: "akis_m2.py: Şema 3-4 karar ağaçları (aynı kurallar)." }
 *     ],
 *     modul_notu: "Başka modül dosyasına ve ortak kite (akis_kit.py) DOKUNMA; gereken yeni çizim aracını kendi modülüne yaz.
 *                  Teslim klasörüne YAZMA (birleştirici yazacak). PNG'ye ölçek 2.0 ile çevir, HER sayfana bak.",
 *     birlestiriciler: [
 *       { key: "01", girdiler: ["01a", "01b"], prompt: "01 sunumunu BİRLEŞTİR: python _uretim/01_Sunum.py →
 *         teslim/01_Sunum.pptx; kontrol.py 01_ → HATA 0. İki yarının görsel dili, sayıları ve birim adları birbirinin aynısı
 *         olsun; düzeltmeyi ilgili yarıda yap. {GIRDI_OZETLERI}" },
 *       { key: "04", girdiler: ["m1", "m2"], prompt: "04 belgesini BİRLEŞTİR: python _uretim/04_Akis.py →
 *         teslim/04_Akis_Semalari.pdf; giriş sayfasındaki şema listesi ve sayfa numaraları doğru; yerleşim denetimi BÜTÜN
 *         belgede 0; kontrol.py 04 → HATA 0." }
 *     ],
 *     denetciler: [
 *       { key: "gereksinim", her_belge: true, prompt: "GEREKSİNİM DENETİMİ — belge {BELGE} ({DOSYA}). Gereksinim izleme
 *         listesinde hedefi {BELGE} olan HER gereksinimi belgede ara (metni python-pptx / pypdf ile çıkar)." },
 *       { key: "capraz", prompt: "ÇAPRAZ TUTARLILIK — belgeler:\n{CIKTILAR}\nDurum kodları ve adları, eşik tutarları, birim
 *         adları, sürüm ve tarih, sayımlar belgeler arasında ve modelle aynı mı? İki belgedeki iki ifadeyi kanıt yaz." },
 *       { key: "gorsel", prompt: "GÖRSEL DENETİM — her slayt/sayfa PNG'ye çevrilip Read ile bakılır: taşan/kesilen metin,
 *         üst üste binen şekil, okunmayan punto, yetim başlık, boş sayfa." },
 *       { key: "terim", prompt: "TERİM VE DİL — terim kapısı aracı + okuma: İngilizce yalnız Türkçe terimin ardından parantez
 *         içinde, terim sözlüğündeki yasak karşılıklar, uydurma hukuki atıf, kurumsal olmayan üslup." }
 *     ],
 *     onarim_hedefleri: { "01": "_uretim/sunum_a.py ve sunum_b.py, birleştirici 01_Sunum.py",
 *                         "02": "_uretim/02_Bilgi_Notu.py",
 *                         "04": "_uretim/akis_m1.py, akis_m2.py, akis_kit.py; birleştirici 04_Akis.py" },
 *     onarim_notu: "kontrol.py ilgili belge → HATA 0; değişen sayfalara PNG ile bak.",
 *     son_kapi_prompt: "python _uretim/kontrol.py (bütün belgeler) ve atif_denetimi.py çalıştır. HATA varsa ilgili üreticide
 *                       düzelt ve yeniden üret. Her belgenin sayfa/slayt sayısını ve boyutunu döndür."
 *   }
 *
 * AJAN SAYISI VE MALİYET
 *   belgeler + moduller + birleştiriciler + denetçiler (her_belge olanlar × belge sayısı) + bulgusu olan belge sayısı + 1.
 *   Örnekteki düzen: 3 + 2 + 2 + (3 + 3) + en çok 3 + 1 = en çok 17 ajan.
 *   ÖLÇÜLMÜŞ TABAN: önceki panellerde 10-15 ajanlık bir tur ≈ 1,3-1,5 milyon simge ve 15-25 dakika (ajan başına
 *   ortalama ~100 bin). Aşağıdaki rakamlar bu tabana göre TAHMİNDİR; ilk gerçek çalıştırmadan sonra güncelleyin.
 *   Belge üreten ve onaran ajan tabanın birkaç katıdır (her sayfaya/slayta görüntüyle bakmak pahalıdır); denetçi
 *   tabana yakındır. Beş belgelik bir paket için tahmin ≈ 4-7 milyon simge ve 2-3 saat; en uzun zincir yüzlerce
 *   sayfalık teknik belgenin üretimi ve görsel denetimidir.
 *
 * DÖNÜŞ
 *   { durum, uretim: [{ key, tur, r }], birlesim: [{ key, r }], denetim: { bulgu_sayisi, belge_basina, yanitsiz_denetciler },
 *     bulgular, onarim: [{ key, bulgu, durum, r }], son, olculemeyen_adimlar }
 *   onarim[].durum: BULGU_YOK | ONARILDI | KALAN_SORUN_VAR | OLCULEMEYEN_VAR | ONARICI_YANITSIZ
 *   durum (genel): TAMAM | KALAN_SORUN_VAR | OLCULEMEYEN_VAR | DENETIM_YOK. Son kapı, onarıcıların "uygulanan"
 *   düzeltmelerini son çıktıda örnekleyerek yeniden ölçer (önceki sürümdeki "yeniden denetim" turunun yerini tutar).
 *
 * DERSLER
 *   1. Her ajanın tek yazarı olduğu dosya istemde açıkça yazılır ("Dosyan YALNIZ …"); ortak kit hiçbir paralel ajana
 *      açılmaz. Ortak kit dosyası yalnız TEK belgenin onarım hedefinde yer almalı, yoksa iki onarıcı aynı dosyaya yazar.
 *   2. Kod adları, durum adları, eşikler, sürüm ve tarih tek kaynaktan (sözleşme + ortak modül sabitleri) okunur; belge
 *      ajanları kendi sabitini yazmaz. Çapraz tutarlılık denetçisi bunları belgeler arasında karşılaştırır.
 *   3. Bulgunun 'belge' alanı şemada enum'dur (onarim_hedefleri anahtarları); iki belgeyi ilgilendiren sorun her belge
 *      için ayrı bulgu olarak yazılır. Böylece onarım belge başına paralel ve çakışmasız dağıtılır.
 *   4. Onarıcı her bulguyu önce çürütür (belgeyi üretip metni/görüntüyü kendisi ölçer); tereddütte düşürür.
 *   5. Görsel denetim tahminle yapılmaz: her sayfa/slayt PNG'ye çevrilip Read ile bakılır. PowerPoint/Word render'ı
 *      tek süreçtir: dönüştürücü araç kendi dosya kilidiyle sıraya sokar, paralel ajanlar bekler (normaldir). Ajan Office'i
 *      kendisi COM ile açmaz, başkasının Office sürecini kapatmaz. Ekran kilitliyse pano ve render düşer → ölçülemeyen.
 *   6. Ölçülemeyen adım geçmiş sayılmaz: yanıt vermeyen denetçi ya da çalıştırılamayan kontrol 'olculemeyen_adimlar'a
 *      girer ve teslim raporunda açık iş olarak yazılır.
 *   7. Birleştirme bilinçli bir bariyerdir: resume önbelleği agent() çağrı sırasına bağlıdır; bitiş sırasına göre
 *      tetiklenen birleştiriciler yeniden başlatmada önbelleği bozar.
 *   8. Kota dolarsa tamamlanan üretimler journal.jsonl'de kalır; aynı args ile resumeFromRunId kullanın.
 */

const A = args || {}
const BELGELER = Array.isArray(A.belgeler) ? A.belgeler : []
const MODULLER = Array.isArray(A.moduller) ? A.moduller : []
const BIRLESTIRICILER = Array.isArray(A.birlestiriciler) ? A.birlestiriciler : []
const DENETCI_HAM = Array.isArray(A.denetciler) ? A.denetciler : []
const HEDEFLER = A.onarim_hedefleri && typeof A.onarim_hedefleri === 'object' ? A.onarim_hedefleri : {}
const BELGE_ANAHTARLARI = Object.keys(HEDEFLER)
const CIKTILAR = A.ciktilar && typeof A.ciktilar === 'object' ? A.ciktilar : {}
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
if (!BELGELER.length && !MODULLER.length) throw new Error('args.belgeler ve args.moduller boş: en az bir üretim görevi verin')
listeDenetle(BELGELER, 'belgeler', 'prompt')
listeDenetle(MODULLER, 'moduller', 'prompt')
listeDenetle(BIRLESTIRICILER, 'birlestiriciler', 'prompt')
listeDenetle(DENETCI_HAM, 'denetciler', 'prompt')
const URETIM_ANAHTARLARI = [...BELGELER, ...MODULLER].map(x => x.key)
if (new Set(URETIM_ANAHTARLARI).size !== URETIM_ANAHTARLARI.length) throw new Error('belgeler ve moduller arasında aynı key iki kez geçiyor')
for (const b of BIRLESTIRICILER) {
  for (const g of b.girdiler || []) {
    if (!URETIM_ANAHTARLARI.includes(g)) throw new Error(`args.birlestiriciler (${b.key}): girdi '${g}' belgeler/moduller içinde yok`)
  }
}
if (DENETCI_HAM.length && !BELGE_ANAHTARLARI.length) throw new Error("args.onarim_hedefleri boş: denetçi bulgularının 'belge' alanı bu anahtarlarla dağıtılır")
if (A.donus_semasi && (A.donus_semasi.type !== 'object' || !A.donus_semasi.properties)) {
  throw new Error("args.donus_semasi kök düzeyde {type:'object', properties:{...}} olmalı")
}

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
const CIKTI_LISTESI = BELGE_ANAHTARLARI.map(k => `${k}: ${CIKTILAR[k] || '(yol ortak bağlamda)'}`).join('\n')

const KURALLAR = A.kurallar || `GENEL KURALLAR:
- Excel / Word / PowerPoint'i kendin COM ile AÇMA; başka bir sürecin Office uygulamasını kapatma. Belgeyi görüntüye çevirmek
  için yalnız ortak bağlamda adı verilen aracı kullan: Office'i kendi kilidiyle sıraya sokar, beklemesi normaldir.
- Yalnız istemde "dosyan" diye adı geçen üretici dosya(lar)a ve kendi geçici klasörüne yaz; ortak kit ve başka ajanın
  dosyası salt okunur. Kaynak belgelere (xlsx, pdf, docx) yazma.
- Sayılar, kodlar, sürüm ve tarih içerik modelinden ve ortak sabitlerden okunur; uydurulmaz, belgeye elle yazılmaz.
- Görsel kontrol tahminle yapılmaz: ürettiğin/değiştirdiğin her sayfa ya da slayt PNG'ye çevrilip Read ile görülür. Taşma,
  üst üste binme, kesilen yazı, okunmayan punto, boş alan, yanlış renk kabul edilmez.
- Yer tutucu yok ("vb.", "vs.", "...", "…", "TODO", "özetle"); kişi/şirket adı ve kişisel veri yok.
- Hiçbir çıktıyı buluta, bir hesaba ya da paylaşım aracına yükleme; her şey yerel dosyadır.
- Uzun Python betiklerini Write ile dosyaya yaz. ${DIL} yaz.`

const OLCULEMEYEN_NOTU = `ÖLÇÜLEMEYEN ADIM: bir denetimi, ölçümü ya da görüntülemeyi çalıştıramadıysan (araç hata verdi, dosya kilitli,
ekran kilitli, görüntüleme kuyruğu zaman aşımı) onu GEÇTİ sayma ve varsayımla doldurma; "olculemeyen" listesine "adım —
sebep" olarak yaz. Ölçülemeyen adım, geçmiş adım değildir.`

function baglam(etiket) {
  const parca = [A.ortak || '']
  if (A.sozlesme) {
    parca.push(`KOORDİNASYON SÖZLEŞMESİ: ${A.sozlesme} — kod ve durum adlarını, birim adlarını AYNEN kullan.`)
  }
  parca.push(KURALLAR, OLCULEMEYEN_NOTU)
  const g = geciciYol(etiket)
  if (g) parca.push(`GEÇİCİ DOSYALAR: ${g}${AYRAC} altına yaz (klasör yoksa oluştur); teslim klasörüne geçici dosya bırakma.`)
  return parca.filter(Boolean).join('\n\n')
}

const DIZI = { type: 'array', items: { type: 'string' } }

const DONUS_SEMA = A.donus_semasi || {
  type: 'object',
  properties: {
    dosyalar: DIZI,
    sayfa_slayt: { type: 'number' },
    kontrol_sonucu: { type: 'string', description: 'denetim aracının çıktısı (HATA sayısı) — çalıştırılamadıysa olculemeyen' },
    gorsel_kontrol: { type: 'string', description: 'hangi sayfalara/slaytlara bakıldı, ne görüldü' },
    yapilanlar: DIZI,
    kalan_sorunlar: DIZI,
    olculemeyen: DIZI,
  },
  required: ['dosyalar', 'kontrol_sonucu', 'gorsel_kontrol', 'yapilanlar', 'kalan_sorunlar', 'olculemeyen'],
}

const BULGU_SEMA = {
  type: 'object',
  properties: {
    bulgular: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          belge: { type: 'string', enum: BELGE_ANAHTARLARI.length ? BELGE_ANAHTARLARI : ['-'] },
          yer: { type: 'string', description: 'slayt/sayfa/bölüm' },
          sorun: { type: 'string' },
          kanit: { type: 'string', description: 'belgede görülen/ölçülen metin ya da değer' },
          duzeltme: { type: 'string' },
          onem: { type: 'string', enum: ['yuksek', 'orta', 'dusuk'] },
        },
        required: ['belge', 'yer', 'sorun', 'kanit', 'duzeltme', 'onem'],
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
    dosyalar: DIZI,
    kontrol_sonucu: { type: 'string' },
    gorsel_kontrol: { type: 'string' },
    kalan_sorunlar: DIZI,
    olculemeyen: DIZI,
  },
  required: ['uygulanan', 'dusurulen', 'dosyalar', 'kontrol_sonucu', 'gorsel_kontrol', 'kalan_sorunlar', 'olculemeyen'],
}

const SON_SEMA = {
  type: 'object',
  properties: {
    kontrol: { type: 'string' },
    belgeler: { type: 'array', items: { type: 'string' }, description: 'belge · dosya · sayfa/slayt sayısı · boyut' },
    duzeltilen: DIZI,
    kalan: DIZI,
    olculemeyen: DIZI,
  },
  required: ['kontrol', 'belgeler', 'duzeltilen', 'kalan', 'olculemeyen'],
}

// ------------------------------------------------------------------ ÜRETİM
phase('Üretim')
const URETIM_GOREVLERI = [
  ...BELGELER.map(b => ({ ...b, tur: 'belge' })),
  ...MODULLER.map(m => ({ ...m, tur: 'modul' })),
]
log(`${BELGELER.length} belge + ${MODULLER.length} modül ajanı paralel`)
const uretimHam = await parallel(URETIM_GOREVLERI.map(g => () => {
  const et = (g.tur === 'modul' ? 'modul:' : 'uret:') + g.key
  const modulNotu = g.tur === 'modul'
    ? `MODÜL AJANISIN: bir belgenin parçasını yazıyorsun; teslim çıktısını birleştirici üretecek. ${A.modul_notu || 'Ortak kite ve başka modüle dokunma; gereken yardımcıyı kendi dosyana yaz.'}`
    : ''
  return agent(`${baglam(et)}

GÖREVİN (${g.key}):
${doldur(g.prompt, temel(et, g.key))}
${modulNotu}

Bitince: belgeyi üret, denetim aracını çalıştır, ürettiğin her sayfaya/slayta görüntüyle bak, kusur kalmayana kadar düzelt.`,
    { label: et, phase: 'Üretim', schema: DONUS_SEMA })
}))
const uretim = URETIM_GOREVLERI.map((g, i) => ({ key: g.key, tur: g.tur, r: uretimHam[i] || null }))
const uretimYanitsiz = uretim.filter(x => !x.r).map(x => x.key)
log(`üretim: ${uretim.length - uretimYanitsiz.length}/${uretim.length} tamam${uretimYanitsiz.length ? ' · yanıtsız: ' + uretimYanitsiz.join(', ') : ''}`)

// ------------------------------------------------------------------ BİRLEŞTİRME
phase('Birleştirme')
let birlesimHam = []
if (BIRLESTIRICILER.length) {
  birlesimHam = await parallel(BIRLESTIRICILER.map(b => () => {
    const et = 'birlestir:' + b.key
    const girdiAnahtarlari = b.girdiler && b.girdiler.length ? b.girdiler : URETIM_ANAHTARLARI
    const girdiler = uretim.filter(x => girdiAnahtarlari.includes(x.key))
    const eksik = girdiler.filter(x => !x.r).map(x => x.key)
    const ozet = JSON.stringify(girdiler.map(x => ({ key: x.key, tur: x.tur, ozet: x.r || 'AJAN YANIT VERMEDİ — bu parça güncellenmemiş olabilir' })), null, 1)
    const govde = doldur(b.prompt, { ...temel(et, b.key), GIRDI_OZETLERI: ozet })
    const ek = b.prompt.includes('{GIRDI_OZETLERI}') ? '' : '\n\nPARÇALARIN ÜRETİM ÖZETLERİ:\n' + ozet
    return agent(`${baglam(et)}

GÖREVİN (birleştirici ${b.key}):
${govde}${ek}
${eksik.length ? `\nUYARI: ${eksik.join(', ')} parçasının ajanı yanıt vermedi. O parçayı baştan yazmaya kalkma; eski hâliyle birleştir ve kalan_sorunlar'a yaz.` : ''}
Parçalar arası görsel dil (başlık konumu, punto, renk, kutu stilleri, notlar) ve sayılar birbirinin aynısı olsun; düzeltmeyi
ilgili parçanın dosyasında yap. Bütün belgeyi üret, denetim aracını çalıştır ve HER sayfaya/slayta görüntüyle bak.`,
      { label: et, phase: 'Birleştirme', schema: DONUS_SEMA })
  }))
} else log('birleştirici tanımlı değil — aşama atlandı')
const birlesim = BIRLESTIRICILER.map((b, i) => ({ key: b.key, r: birlesimHam[i] || null }))

// ------------------------------------------------------------------ DENETİM
phase('Denetim')
const DENETCILER = []
for (const d of DENETCI_HAM) {
  if (d.her_belge) {
    for (const k of BELGE_ANAHTARLARI) {
      DENETCILER.push({ key: `${d.key}_${k}`, prompt: doldur(d.prompt, { BELGE: k, DOSYA: CIKTILAR[k] || '(yol ortak bağlamda)' }) })
    }
  } else DENETCILER.push({ key: d.key, prompt: d.prompt })
}
let denetimHam = []
if (DENETCILER.length) {
  log(`${DENETCILER.length} denetçi paralel (salt okuma); bulgular şu belgelere dağıtılacak: ${BELGE_ANAHTARLARI.join(', ')}`)
  denetimHam = await parallel(DENETCILER.map(d => () => {
    const et = 'denetim:' + d.key
    return agent(`${baglam(et)}

GÖREVİN: bağımsız DENETÇİ (salt okuma; belgelere ve üretici betiklere YAZMA).
${doldur(d.prompt, { ...temel(et, d.key), CIKTILAR: CIKTI_LISTESI })}

Belgeler ve çıktı yolları:
${CIKTI_LISTESI}
YALNIZ kanıtlı bulgu yaz (yer = slayt/sayfa/bölüm; kanıt = belgede gördüğün ya da ölçtüğün metin/değer). Bulgu YOKSA boş liste
döndür — uydurma bulgu en büyük hatadır. "belge" alanı şu anahtarlardan biri: ${BELGE_ANAHTARLARI.join(', ')}. Bir sorun birden
çok belgeyi ilgilendiriyorsa HER belge için ayrı bulgu yaz (onarım belge başına dağıtılır).`,
      { label: et, phase: 'Denetim', schema: BULGU_SEMA })
  }))
} else log('denetçi tanımlı değil — Denetim ve Onarım atlandı')
const yanitsizDenetciler = DENETCILER.filter((d, i) => !denetimHam[i]).map(d => d.key)
const tumBulgu = DENETCILER.flatMap((d, i) => (denetimHam[i] && denetimHam[i].bulgular ? denetimHam[i].bulgular : []).map(b => ({ denetci: d.key, ...b })))
const belgeBasina = Object.fromEntries(BELGE_ANAHTARLARI.map(k => [k, tumBulgu.filter(b => b.belge === k).length]))
const yonlendirilemeyen = tumBulgu.filter(b => !BELGE_ANAHTARLARI.includes(b.belge))
log(`denetim bulgusu: ${tumBulgu.length} · ${Object.entries(belgeBasina).map(([k, v]) => `${k}:${v}`).join(' ')}${yanitsizDenetciler.length ? ' · YANITSIZ denetçi: ' + yanitsizDenetciler.join(', ') : ''}`)
if (yonlendirilemeyen.length) log(`uyarı: ${yonlendirilemeyen.length} bulgu hiçbir onarım hedefine düşmedi (dönüşte 'bulgular' içinde)`)

// ------------------------------------------------------------------ ONARIM
phase('Onarım')
const sira = { yuksek: 0, orta: 1, dusuk: 2 }
const onarimHam = await parallel(BELGE_ANAHTARLARI.map(k => () => {
  const b = tumBulgu.filter(x => x.belge === k).sort((x, y) => (sira[x.onem] ?? 3) - (sira[y.onem] ?? 3))
  if (!b.length) return Promise.resolve(null)
  const et = 'onarim:' + k
  return agent(`${baglam(et)}

GÖREVİN: belge ${k} ONARIMI. Çıktı: ${CIKTILAR[k] || '(yol ortak bağlamda)'}. Üretici dosya(lar): ${HEDEFLER[k]} — YALNIZ
bunlara yaz; öbür belgelerin onarıcıları paralel çalışıyor.
Denetçilerin bulguları aşağıda (${b.length}). HER bulguyu önce ÇÜRÜTMEYE çalış: belgeyi üret, metni ve görüntüyü kendin ölç,
istem / brif / içerik modeliyle karşılaştır. Yalnız doğrulananı düzelt; tereddütte düşür ve gerekçesini "dusurulen"e yaz.
Düzeltmeden sonra belgeyi yeniden üret, denetim aracını çalıştır, değişen sayfalara/slaytlara görüntüyle bak.
${A.onarim_notu || ''}
BULGULAR:
${JSON.stringify(b, null, 1)}`, { label: et, phase: 'Onarım', schema: ONARIM_SEMA })
}))
function onarimDurumu(sayi, r) {
  if (!sayi) return 'BULGU_YOK'
  if (!r) return 'ONARICI_YANITSIZ'
  if ((r.olculemeyen || []).length) return 'OLCULEMEYEN_VAR'
  if ((r.kalan_sorunlar || []).length) return 'KALAN_SORUN_VAR'
  return 'ONARILDI'
}
const onarim = BELGE_ANAHTARLARI.map((k, i) => ({
  key: k,
  bulgu: belgeBasina[k],
  r: onarimHam[i] || null,
  durum: onarimDurumu(belgeBasina[k], onarimHam[i] || null),
}))
log(`onarım: ${onarim.map(o => `${o.key}:${o.durum}`).join(' ')}`)

// ------------------------------------------------------------------ SON KAPI
phase('Son kapı')
let son = null
if (A.son_kapi_prompt) {
  const ozet = JSON.stringify(onarim.map(o => ({
    key: o.key, durum: o.durum,
    uygulanan: o.r ? o.r.uygulanan : [],
    kalan: o.r ? o.r.kalan_sorunlar : [], kontrol: o.r ? o.r.kontrol_sonucu : null,
  })), null, 1)
  son = await agent(`${baglam('son_kapi')}

GÖREVİN: SON KAPI.
${doldur(A.son_kapi_prompt, temel('son_kapi', 'son_kapi'))}
Onarım özeti:
${ozet}
YENİDEN DENETİM: onarıcıların "uygulanan" listesindeki düzeltmelerin son çıktılarda gerçekten göründüğünü örnekleyerek ölç
(her belgeden en az üçü ya da hepsi; metni çıkar, gerekirse görüntüye bak). Görünmeyen düzeltme "kalan"a girer.
HATA varsa ilgili üreticide düzelt ve yeniden üret (belgeyi bozmadan); düzelttiğin her şeyi "duzeltilen"e yaz. Bir belgenin
denetimini çalıştıramadıysan GEÇTİ yazma, "olculemeyen"e yaz.`, { label: 'son_kapi', phase: 'Son kapı', schema: SON_SEMA })
  if (!son) log('son kapı ajanı yanıt vermedi')
  else log(`son kapı: ${son.kontrol} · kalan ${son.kalan.length}`)
} else log('son_kapi_prompt verilmedi — son kapı atlandı')

// ------------------------------------------------------------------ DÖNÜŞ
const olculemeyen_adimlar = [
  ...uretim.flatMap(x => x.r ? (x.r.olculemeyen || []).map(a => `${x.tur}:${x.key} — ${a}`) : [`${x.tur}:${x.key} — ajan yanıt vermedi`]),
  ...birlesim.flatMap(x => x.r ? (x.r.olculemeyen || []).map(a => `birlestir:${x.key} — ${a}`) : [`birlestir:${x.key} — ajan yanıt vermedi`]),
  ...DENETCILER.flatMap((d, i) => denetimHam[i] ? (denetimHam[i].olculemeyen || []).map(a => `denetim:${d.key} — ${a}`) : [`denetim:${d.key} — ajan yanıt vermedi`]),
  ...onarim.flatMap(o => o.r ? (o.r.olculemeyen || []).map(a => `onarim:${o.key} — ${a}`) : (o.durum === 'ONARICI_YANITSIZ' ? [`onarim:${o.key} — ajan yanıt vermedi`] : [])),
  ...(son ? (son.olculemeyen || []).map(a => `son_kapi — ${a}`) : (A.son_kapi_prompt ? ['son_kapi — ajan yanıt vermedi'] : [])),
]
if (olculemeyen_adimlar.length) log(`OLCULEMEYEN ADIM VAR (${olculemeyen_adimlar.length}) — bu adımlar geçmiş sayılmadı`)

// Genel durum: son kapı çalıştıysa onun "kalan"ı son söz; çalışmadıysa üretim/birleştirme/onarım kalanları toplanır.
// Hiçbir onarım hedefine düşmeyen bulgu her durumda kalan sayılır (onarılmadı).
const kalanSayisi = yonlendirilemeyen.length + (son
  ? (son.kalan || []).length
  : [...uretim, ...birlesim].reduce((n, x) => n + (x.r ? (x.r.kalan_sorunlar || []).length : 0), 0)
    + onarim.reduce((n, o) => n + (o.r ? (o.r.kalan_sorunlar || []).length : 0), 0))
let durum
if (olculemeyen_adimlar.length) durum = 'OLCULEMEYEN_VAR'
else if (kalanSayisi) durum = 'KALAN_SORUN_VAR'
else if (!DENETCILER.length) durum = 'DENETIM_YOK'
else durum = 'TAMAM'
log('durum: ' + durum + (kalanSayisi ? ' (kalan ' + kalanSayisi + ')' : ''))

return {
  durum,
  uretim,
  birlesim,
  denetim: { bulgu_sayisi: tumBulgu.length, belge_basina: belgeBasina, yanitsiz_denetciler: yanitsizDenetciler },
  bulgular: tumBulgu,
  onarim,
  son,
  olculemeyen_adimlar,
}
