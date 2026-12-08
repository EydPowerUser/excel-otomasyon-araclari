export const meta = {
  name: 'kaynak-analizi-paneli',
  description: 'Her kaynak ya da konu için bir üretici ajan, ardından aynı öğeyi bağımsız denetleyip onaran ajan (pipeline)',
  whenToUse: 'Birden çok kaynağı (Excel, PDF, sunum, istem) ya da konuyu birbirinden bağımsız çözümleyip her çıktıyı kaynağıyla karşılaştırarak onarmak gerektiğinde',
  phases: [
    { title: 'Analiz', detail: 'her görev için bir üretici ajan: kaynağı okur, yapılandırılmış çıktı dosyasını yazar', model: 'sonnet' },
    { title: 'Denetim', detail: 'aynı öğeyi kaynakla karşılaştıran bağımsız denetçi (varsayılan: bulduğunu kendisi onarır)', model: 'sonnet' },
    { title: 'Onarım', detail: 'yalnız ayri_onarim=true iken: salt okuma denetçinin bulgularını işleyen onarıcı', model: 'sonnet' },
  ],
}

/*
 * KAYNAK ANALİZİ PANELİ — üret → bağımsız denetle → onar (pipeline, görev başına).
 *
 * NE ZAMAN KULLANILIR
 *   - Bir tasarım/iş analizi paketinin başında, birbirinden bağımsız kaynakların (envanter Excel'leri, ihtiyaç analizi
 *     PDF'i, eski sunumlar, kullanıcı istemi) her biri ayrı bir analiz dosyasına çözümlenecekse.
 *   - Birbirinden bağımsız konu çıktıları (terim sözlüğü, gereksinim izleme listesi, kaynak özeti) paralel kurulacaksa.
 *   - Her çıktının "kaynaktaki her sütun / her bölüm / her şema kutusu çıktıda var mı" diye ayrıca sınanması gerekiyorsa.
 *   Görevler arası bağımlılık varsa (B, A'nın çıktısını okuyorsa) bu panel uygun değildir: önce A'yı ayrı çalıştırın.
 *
 * NASIL ÇAĞRILIR
 *   Workflow({ name: 'kaynak-analizi-paneli', args: {...} })
 *   Workflow({ scriptPath: '<proje kökü>/Tasarim/workflows/kaynak-analizi-paneli.js', args: {...} })
 *
 * ARGS ŞEMASI
 *   {
 *     ortak:        string   // ZORUNLU DEĞİL ama pratikte şart: bütün ajanlara giden bağlam (dosya yolları, Python yolu,
 *                            //   denetim araçları, dil ve terim kuralları). Proje CLAUDE.md'si ajanlara zaten verilir;
 *                            //   onu yapıştırmayın, yalnız bu işe özgü kuralı adlandırın.
 *     gorevler: [            // ZORUNLU, en az bir öğe; key benzersiz
 *       { key:     string,   //   kısa ASCII ad (etiket ve geçici klasör adı olur)
 *         prompt:  string,   //   üreticinin görevi: ne okunacak, hangi dosyaya hangi anahtarlarla yazılacak, en az kaç öğe
 *         denetim_odagi?: string,  // bu öğenin denetçisine özel kontrol listesi (ör. "şema okları görüntüyle tutuyor mu")
 *         etiket?: string }  //   denetçi istemlerinde görünen uzun ad (yoksa key)
 *     ],
 *     ozet_semasi?: object,  // üreticinin dönüş şeması (JSON Schema, kök type:'object'); yoksa varsayılan özet şeması
 *     ayri_onarim?: boolean, // false (varsayılan): denetçi bulduğunu kendisi düzeltir (2 ajan/görev).
 *                            // true: salt okuma denetçi → bulgu varsa ayrı onarıcı (2-3 ajan/görev; v1 kalıbı).
 *     denetim_notu?: string, // her denetçiye eklenecek ortak kontrol listesi
 *     sozlesme?: string,     // koordinasyon sözleşmesi dosyasının yolu (kod adları, kod aralıkları) — ajanlar AYNEN kullanır
 *     gecici?: string,       // geçici dosya kökü; her ajana <gecici>\<etiket>\ klasörü verilir ({GECICI} yer tutucusu)
 *     kurallar?: string,     // varsayılan GENEL KURALLAR metninin yerine geçer (COM yasağı, kanıt, yer tutucu yok …)
 *     dil?: string           // varsayılan 'Türkçe'
 *     model?: string|null    // ajan modeli: 'sonnet' (varsayılan) | 'opus' | 'haiku'; null = oturum modeli
 *                            //   (15.11.2026 öncesi davranış). Bütün ajanlar (üretici, denetçi, onarıcı) aynı modeli kullanır.
 *   }
 *   Yer tutucular (prompt, denetim_odagi içinde): {KEY} görev anahtarı · {GECICI} o ajanın geçici klasörü.
 *
 * ÖRNEK ARGS (bir tasarım paketinin kaynak analizi turundan kısaltılmış; yollar ve adlar sentetiktir)
 *   {
 *     ortak: "BAĞLAM: Taşınmaz geliştirme modülü tasarım paketi v2. Kullanıcının istemi C:/Proje/scratch/istem.md
 *             (önce baştan sona oku). Çalışma klasörü C:/Proje/calisma; içerik modeli C:/Proje/calisma/_uretim/icerik_modeli.
 *             Python: C:/Python/python.exe, PYTHONIOENCODING=utf-8; uzun betikleri Write ile dosyaya yaz.
 *             Terim denetimi: _uretim/ortak.py içindeki terim_tara(metin). DİL: başlık ve sütun adları Türkçe; İngilizce
 *             yalnız Türkçe terimin ardından parantez içinde. Yazılım kodları ASCII.",
 *     sozlesme: "C:/Proje/scratch/sozlesme.md",
 *     gecici: "C:/Proje/scratch/analiz_gecici",
 *     gorevler: [
 *       { key: "satis_pdf", etiket: "Satış biriminin ihtiyaç analizi PDF'i",
 *         prompt: "Satış biriminin ihtiyaç analizi PDF'ini (C:/Proje/kaynak/ihtiyac_analizi.pdf, 11 sayfa; metin dökümü
 *                  scratch/satis_metin.md; sayfa görüntüleri scratch/satis/s01.png .. s11.png) çözümle. ÇIKTI:
 *                  scratch/analiz/A_satis.json + .md — anahtarlar: moduller, onay_limitleri, cekirdek_kurallar,
 *                  akis_semalari (7-11. sayfaların HER kutusu ve HER oku; metin dökümü ok yönlerini vermez, görüntüye bak),
 *                  veri_alanlari, belirsizlikler (en az 12). Rakam ve kural metnini PDF'ten AYNEN al.",
 *         denetim_odagi: "Akış şeması düğüm ve oklarını sayfa görüntüleriyle tek tek karşılaştır; PDF'te adı geçen her
 *                         veri alanı veri_alanlari'nda var mı?" },
 *       { key: "terim",
 *         prompt: "Mesleki terim sözlüğünü kur (en az 110 terim): resmî Türkçe ad, parantez içi İngilizce karşılık, tanım,
 *                  hukuki dayanak (madde numarasından emin değilsen yalnız düzenlemenin adı — ASLA tahmini madde no),
 *                  yazılım tanımlayıcısı, yasak karşılıklar. ÇIKTI: _uretim/icerik_modeli/terim_sozlugu.json + .md.
 *                  Model ve üretici dosyalarını DEĞİŞTİRME; ihlal taramasını scratch/analiz/A_terim_taramasi.json'a yaz." },
 *       { key: "gereksinim",
 *         prompt: "İstemi atomik, denetlenebilir gereksinimlere çevir (en az 120; her biri: kod GRK-NNN, metin,
 *                  hedef_belgeler, kabul_olcutu, denetim_yontemi, anahtar_sozcukler); belge iskeletlerini ve istem ile
 *                  mevcut kararlar arasındaki çatışmaları ayrı listelerde yaz. ÇIKTI: scratch/analiz/A_gereksinim.json + .md." }
 *     ],
 *     ayri_onarim: false
 *   }
 *
 * AJAN SAYISI VE MALİYET
 *   ayri_onarim=false: 2 × görev sayısı. ayri_onarim=true: 2 × görev + (bulgusu olan görev sayısı).
 *   ÖLÇÜLMÜŞ TABAN: önceki panellerde 10-15 ajanlık bir tur ≈ 1,3-1,5 milyon simge ve 15-25 dakika (ajan başına
 *   ortalama ~100 bin). Aşağıdaki rakamlar bu tabana göre TAHMİNDİR; ilk gerçek çalıştırmadan sonra güncelleyin.
 *   Kaynak okuyan üretici ajan tabandan pahalıdır (büyük PDF/Excel dökümü, görüntüye bakma), denetçi tabana yakındır.
 *   3 görevlik bir tur için tahmin ≈ 0,8-1,5 milyon simge; süre en yavaş görevin zinciri kadardır (pipeline).
 *   ÖLÇÜM (14.11.2026, oturum modeli Fable 5.2): 15 görev, 30 ajan, 8,1 milyon simge, 36 dakika; o haftanın
 *   kullanımının üçte biri. Bu yüzden 15.11.2026'dan beri varsayılan model 'sonnet' (bkz. args.model).
 *
 * DÖNÜŞ
 *   { gorev_sayisi, tamamlanan, durumlar: {key: TAMAM | KALAN_SORUN_VAR | OLCULEMEYEN_VAR | DENETIM_YOK | URETIM_YOK},
 *     sonuclar: [{ key, uretim, denetim, onarim, durum }], eksik: [key], olculemeyen_adimlar: [{ key, adim }] }
 *   DENETIM_YOK ve OLCULEMEYEN_VAR "geçti" DEĞİLDİR: o görevin çıktısını elle ya da yeniden çalıştırarak sınayın.
 *
 * DERSLER (bu kalıbın önceki kullanımlarından)
 *   1. Kod adlarını önceden bir koordinasyon sözleşmesine yazın (durum, tablo, kural kodları ve aralıkları) ve 'sozlesme'
 *      ile verin. Paralel ajanlar aynı kavrama farklı ad verirse sonraki birleştirme turu bunları ayıklamakla geçer.
 *   2. Denetçiye "onaylamak için değil, çürütmek için bak" denir; kapsam "bulunan / olması gereken" oranıyla ölçülür.
 *      Metin dökümü şema oklarını, birleşik hücreleri, renkleri vermez: görsel kaynaklarda denetçi görüntüye bakmalı.
 *   3. "Bulgu yoksa boş liste" açıkça yazılır; uydurma bulgu, kaçırılan bulgudan pahalıdır.
 *   4. Ölçülemeyen adım geçmiş sayılmaz: her ajan çalıştıramadığı denetimi 'olculemeyen' listesine yazar; durum TAMAM olmaz.
 *   5. Ajanlara Excel/Word/PowerPoint'i COM ile açtırmayın (aynı dosyayla başka süreç çalışıyor olabilir); openpyxl
 *      (data_only=True), pypdf, python-pptx ya da hazır dökümlerle okunur. Görüntüleme gerekiyorsa PowerPoint/Word'ü kendi
 *      kilidiyle sıraya sokan TEK bir araç adı verin; paralel ajanlar o kuyrukta bekler (beklemesi normaldir), ekran
 *      kilitliyse pano/görüntü işlemleri düşer → ölçülemeyen.
 *   6. Kişisel veri yasağı: kişi/şirket/personel adı çıktıya girmez, kategori yazılır; örnek değer gerekiyorsa sentetik.
 *   7. Uzun Python betikleri Write ile dosyaya yazılır (Bash heredoc'u çift ters bölüyü teke indirir, ~9 KB üstü düşer).
 *   8. Kota dolarsa tamamlanan ajanların çıktısı journal.jsonl'de kalır; aynı args ile resumeFromRunId kullanın.
 */

const A = args || {}
const GOREVLER = Array.isArray(A.gorevler) ? A.gorevler : []
const AYRI_ONARIM = A.ayri_onarim === true
const DIL = A.dil || 'Türkçe'
// Varsayılan 'sonnet'; null verilirse model geçilmez ve ajanlar oturum modelini kullanır.
const MODEL = A.model === undefined ? 'sonnet' : A.model
const MODEL_OPT = MODEL ? { model: MODEL } : {}

function listeDenetle(liste, ad, alan) {
  const gorulen = new Set()
  liste.forEach((x, i) => {
    if (!x || !x.key) throw new Error(`args.${ad}[${i}]: key eksik`)
    if (!x[alan]) throw new Error(`args.${ad}[${i}] (${x.key}): ${alan} eksik`)
    if (gorulen.has(x.key)) throw new Error(`args.${ad}: '${x.key}' anahtarı iki kez geçiyor`)
    gorulen.add(x.key)
  })
}
if (!GOREVLER.length) throw new Error('args.gorevler boş: en az bir {key, prompt} verin')
listeDenetle(GOREVLER, 'gorevler', 'prompt')
if (A.ozet_semasi && (A.ozet_semasi.type !== 'object' || !A.ozet_semasi.properties)) {
  throw new Error("args.ozet_semasi kök düzeyde {type:'object', properties:{...}} olmalı")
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

const KURALLAR = A.kurallar || `GENEL KURALLAR:
- Excel / Word / PowerPoint'i kendin COM ile AÇMA (başka bir süreç aynı dosyayla çalışıyor olabilir). Dosyaları Read, python
  kütüphaneleri (openpyxl data_only=True, pypdf, python-pptx) ya da hazır dökümlerle oku. Görüntüye çevirmen gerekiyorsa
  yalnız ortak bağlamda adı verilen aracı kullan; o araç Office'i kendi kilidiyle sıraya sokar, beklemesi normaldir.
- Kaynak dosyalara yazma; yalnız görevinde adı geçen çıktı dosyalarına yaz.
- Her iddia kanıtlı: dosya · sekme/sayfa/bölüm · sütun/hücre/JSON yolu · değer. Kaynakta olmayan rakam, kural ya da madde
  numarası uydurma; emin olmadığını belirsizlik olarak yaz.
- Yer tutucu yok ("vb.", "vs.", "...", "…", "TODO", "diğer alanlar"); listeler tam uzunlukta.
- Kişi, şirket, kooperatif, personel adı ve kişisel veri çıktıya girmez; kategori yazılır, örnek değer sentetik olur.
- Hiçbir çıktıyı buluta, bir hesaba ya da paylaşım aracına yükleme; her şey yerel dosyadır.
- ${DIL} yaz.`

const OLCULEMEYEN_NOTU = `ÖLÇÜLEMEYEN ADIM: bir denetimi ya da ölçümü çalıştıramadıysan (araç hata verdi, dosya kilitli, ekran kilitli,
görüntüleme kuyruğu zaman aşımına uğradı) onu GEÇTİ sayma ve varsayımla doldurma; "olculemeyen" listesine "adım — sebep"
olarak yaz. Ölçülemeyen adım, geçmiş adım değildir.`

function baglam(etiket) {
  const parca = [A.ortak || '']
  if (A.sozlesme) {
    parca.push(`KOORDİNASYON SÖZLEŞMESİ: ${A.sozlesme} — önce oku. Kod adlarını (durum, tablo, kural, parametre kodları) AYNEN
kullan; yeni kod yalnız sözleşmedeki aralıktan verilir. Sözleşmede olmayan bir ada ihtiyaç duyarsan uydurma, özetinde yaz.`)
  }
  parca.push(KURALLAR, OLCULEMEYEN_NOTU)
  const g = geciciYol(etiket)
  if (g) parca.push(`GEÇİCİ DOSYALAR: ${g}${AYRAC} altına yaz (klasör yoksa oluştur); proje klasörüne geçici dosya bırakma.`)
  return parca.filter(Boolean).join('\n\n')
}

const DIZI = { type: 'array', items: { type: 'string' } }

const OZET_SEMA = A.ozet_semasi || {
  type: 'object',
  properties: {
    yazilan_dosyalar: DIZI,
    sayimlar: { type: 'object', additionalProperties: { type: 'number' } },
    onemli_bulgular: DIZI,
    belirsizlikler: DIZI,
    olculemeyen: DIZI,
  },
  required: ['yazilan_dosyalar', 'sayimlar', 'onemli_bulgular', 'belirsizlikler', 'olculemeyen'],
}

const DENETIM_ONARIM_SEMA = {
  type: 'object',
  properties: {
    gecti: { type: 'boolean', description: 'kalan sorun ve ölçülemeyen adım yoksa true' },
    kapsam: { type: 'string', description: 'bulunan / olması gereken öğe sayısı' },
    bulunan_kusurlar: DIZI,
    yapilan_duzeltmeler: DIZI,
    dusurulen: { type: 'array', items: { type: 'string' }, description: 'kusur sanılıp kaynakla çürüyenler, gerekçesiyle' },
    kalan_sorunlar: DIZI,
    olculemeyen: DIZI,
  },
  required: ['gecti', 'kapsam', 'bulunan_kusurlar', 'yapilan_duzeltmeler', 'dusurulen', 'kalan_sorunlar', 'olculemeyen'],
}

const DOGRULAMA_SEMA = {
  type: 'object',
  properties: {
    gecti: { type: 'boolean' },
    kapsam: { type: 'string', description: 'bulunan / olması gereken öğe sayısı' },
    bulgular: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          konu: { type: 'string' },
          sorun: { type: 'string' },
          kanit: { type: 'string', description: 'kaynak dosya · yer · değer ve çıktıdaki karşılığı' },
          duzeltme: { type: 'string' },
          onem: { type: 'string', enum: ['yuksek', 'orta', 'dusuk'] },
        },
        required: ['konu', 'sorun', 'kanit', 'duzeltme', 'onem'],
      },
    },
    olculemeyen: DIZI,
  },
  required: ['gecti', 'kapsam', 'bulgular', 'olculemeyen'],
}

function etiketi(g) { return g.etiket || g.key }
function gorevMetni(g, etiket) { return doldur(g.prompt, { KEY: g.key, GECICI: geciciYol(etiket) || '(geçici klasör ortak bağlamda)' }) }

function analizPrompt(g) {
  const et = 'analiz:' + g.key
  return `${baglam(et)}

GÖREVİN (${etiketi(g)}):
${gorevMetni(g, et)}

ÇALIŞMA YÖNTEMİ: önce kaynağı baştan sona oku (metin dökümü şema oklarını, birleşik hücreleri ya da renkleri vermiyorsa
görüntüsüne bak). Sayıları ve dağılımları kendin ölç; hazır bir özetle çelişirse ölçtüğün geçerlidir. Kaynakta başlığı ya da
verisi olan hiçbir sütunu/bölümü atlama. Yazdığın JSON'u bitirmeden python ile yükleyip geçerliliğini sına. Dönüş değerin
yalnız istenen özettir; içerik dosyadadır.`
}

function denetimOnarimPrompt(g, r) {
  const et = 'denetim:' + g.key
  return `${baglam(et)}

Bir önceki ajan şu görevi yaptı ve dosyaları yazdı:
---- GÖREV ----
${gorevMetni(g, 'analiz:' + g.key)}
---- AJANIN ÖZETİ ----
${JSON.stringify(r)}
---- SENİN GÖREVİN ----
Bağımsız DENETÇİ ve ONARICI ol. Onaylamak için değil, ÇÜRÜTMEK için bak: yazılan dosyaları aç ve görevin HER maddesini
kaynakla karşılaştır. Özellikle: (1) eksik zorunlu anahtar, bölüm ya da sayım; (2) kaynakta olmayan uydurma rakam, kural ya da
madde numarası; (3) kaynaktaki her öğenin (sütun, bölüm, şema kutusu ve oku) çıktıda bulunması — kapsamı "bulunan / olması
gereken" olarak ölç; (4) en az 15 öğeyi kaynaktan kendin sayarak doğrula; (5) dil ve terim kuralları, yasak ifadeler;
(6) kişisel veri sızıntısı (grep ile ara); (7) dosya geçerliliği (JSON yükleniyor mu).
${g.denetim_odagi ? 'ÖZEL ODAK: ' + doldur(g.denetim_odagi, { KEY: g.key }) : ''}
${A.denetim_notu || ''}
Bulduğun her kusuru önce kaynakla doğrula; doğrulananı DOĞRUDAN dosyada düzelt (betikle), sonra yeniden doğrula. Kusur
sandığın ama kaynakla çürüyen şeyi "dusurulen" listesine gerekçesiyle yaz. Değişiklik yapmadıysan nedenini yaz.
gecti=true yalnız kalan sorun ve ölçülemeyen adım yoksa.`
}

function dogrulamaPrompt(g, r) {
  const et = 'denetim:' + g.key
  return `${baglam(et)}

Sen kuşkucu bir KAPSAM DENETÇİSİsin. Bir analist şu görevi yaptı:
---- GÖREV ----
${gorevMetni(g, 'analiz:' + g.key)}
---- ANALİSTİN ÖZETİ ----
${JSON.stringify(r)}
---- SENİN GÖREVİN ----
Çıktıyı KAYNAKLA karşılaştırıp eksik ve yanlışları bul; onaylamak için değil, çürütmek için bak. Dosyalara YAZMA.
DENETİM LİSTESİ (hepsini ölç, varsayma): (1) KAPSAM: kaynaktaki her öğeyi (sütun başlığı, bölüm, şema kutusu ve oku) çıktıda
tek tek ara; kapsam oranını "bulunan / olması gereken" yaz. (2) DOĞRULUK: en az 15 öğenin değerini, doluluğunu ve tipini
kaynaktan kendin sayarak kontrol et. (3) Uydurma rakam, kural ya da madde numarası. (4) Kişisel veri (grep ile ara).
(5) Yasak ifade ve yer tutucu. (6) Soruların ve atıfların gerçek bir kaynağa işaret etmesi.
${g.denetim_odagi ? 'ÖZEL ODAK: ' + doldur(g.denetim_odagi, { KEY: g.key }) : ''}
${A.denetim_notu || ''}
Her bulguda kanıt zorunlu. Bulgu YOKSA boş liste ve gecti=true döndür — uydurma bulgu en büyük hatadır.`
}

function onarimPrompt(g, r, v) {
  const et = 'onarim:' + g.key
  return `${baglam(et)}

Sen çıktıyı onaran analistsin. "${etiketi(g)}" görevinin çıktısı denetimden geçmedi.
---- GÖREV ----
${gorevMetni(g, 'analiz:' + g.key)}
---- ANALİSTİN ÖZETİ ----
${JSON.stringify(r)}
---- DENETÇİNİN KAPSAM ÖLÇÜMÜ ----
${v.kapsam}
---- BULGULAR ----
${v.bulgular.map((b, i) => `${i + 1}. [${b.onem}/${b.konu}] ${b.sorun} — kanıt: ${b.kanit} — önerilen düzeltme: ${b.duzeltme}`).join('\n')}
---- SENİN GÖREVİN ----
HER bulguyu önce kaynağı yeniden okuyarak ÇÜRÜTMEYE çalış. Doğrulananı dosyada düzelt (Edit/Write ya da betik); çürüyeni
"dusurulen" listesine gerekçesiyle yaz. Sonra dosyayı yeniden doğrula (JSON yükleniyor mu, sayımlar tutuyor mu), varsa .md
özetini de güncelle. gecti=true yalnız kalan sorun ve ölçülemeyen adım yoksa.`
}

// pipeline'da her aşamanın ilk öğesi geldiğinde ilerleme kutusu bir kez açılır (ajanlar zaten opts.phase taşır).
const acikFazlar = new Set()
function fazAc(baslik) {
  if (acikFazlar.has(baslik)) return
  acikFazlar.add(baslik)
  if (baslik === 'Denetim') phase('Denetim')
  else if (baslik === 'Onarım') phase('Onarım')
}

function durumBelirle(r, d) {
  if (!r) return 'URETIM_YOK'
  if (!d) return 'DENETIM_YOK'
  const olc = [...(r.olculemeyen || []), ...(d.olculemeyen || [])]
  if (olc.length) return 'OLCULEMEYEN_VAR'
  if ((d.kalan_sorunlar || []).length || d.gecti === false) return 'KALAN_SORUN_VAR'
  return 'TAMAM'
}

phase('Analiz')
log(`model: ${MODEL || 'oturum modeli'}`)
log(`${GOREVLER.length} görev: üretici →${AYRI_ONARIM ? 'salt okuma denetçi → (bulgu varsa) onarıcı' : 'denetçi-onarıcı'} — pipeline, görevler birbirini beklemez`)

const sonuc = await pipeline(
  GOREVLER,
  g => agent(analizPrompt(g), { label: 'analiz:' + g.key, phase: 'Analiz', schema: OZET_SEMA, ...MODEL_OPT }),
  async (r, g) => {
    if (!r) {
      log(`${g.key}: üretici yanıt vermedi — denetim atlandı`)
      return { r: null, d: null, v: null }
    }
    fazAc('Denetim')
    if (!AYRI_ONARIM) {
      const d = await agent(denetimOnarimPrompt(g, r), { label: 'denetim:' + g.key, phase: 'Denetim', schema: DENETIM_ONARIM_SEMA, ...MODEL_OPT })
      return { r, d, v: null }
    }
    const v = await agent(dogrulamaPrompt(g, r), { label: 'denetim:' + g.key, phase: 'Denetim', schema: DOGRULAMA_SEMA, ...MODEL_OPT })
    return { r, d: null, v }
  },
  async (x, g) => {
    const { r, d, v } = x
    if (!r) return { key: g.key, uretim: null, denetim: null, onarim: null, durum: 'URETIM_YOK' }
    if (!AYRI_ONARIM) {
      const durum = durumBelirle(r, d)
      log(`${g.key}: ${durum}${d ? ` (kapsam ${d.kapsam}; ${d.yapilan_duzeltmeler.length} düzeltme, ${d.kalan_sorunlar.length} kalan)` : ' — denetçi yanıt vermedi'}`)
      return { key: g.key, uretim: r, denetim: d, onarim: null, durum }
    }
    if (!v) {
      log(`${g.key}: DENETIM_YOK — denetçi yanıt vermedi; çıktı sınanmadı`)
      return { key: g.key, uretim: r, denetim: null, onarim: null, durum: 'DENETIM_YOK' }
    }
    if (!(v.bulgular || []).length) {
      // gecti=false ama bulgu listesi boşsa denetçi çelişkili: TAMAM sayılmaz.
      let durum = 'TAMAM'
      if ((r.olculemeyen || []).length || (v.olculemeyen || []).length) durum = 'OLCULEMEYEN_VAR'
      else if (v.gecti === false) durum = 'KALAN_SORUN_VAR'
      log(`${g.key}: ${durum} (kapsam ${v.kapsam}, bulgu yok)`)
      return { key: g.key, uretim: r, denetim: v, onarim: null, durum }
    }
    log(`${g.key}: ${v.bulgular.length} bulgu → onarım`)
    fazAc('Onarım')
    const o = await agent(onarimPrompt(g, r, v), { label: 'onarim:' + g.key, phase: 'Onarım', schema: DENETIM_ONARIM_SEMA, ...MODEL_OPT })
    const durum = o ? durumBelirle(r, { ...o, olculemeyen: [...(v.olculemeyen || []), ...(o.olculemeyen || [])] }) : 'KALAN_SORUN_VAR'
    if (!o) log(`${g.key}: onarıcı yanıt vermedi — ${v.bulgular.length} bulgu açık kaldı`)
    return { key: g.key, uretim: r, denetim: v, onarim: o, durum }
  },
)

const sonuclar = GOREVLER.map((g, i) => sonuc[i] || { key: g.key, uretim: null, denetim: null, onarim: null, durum: 'URETIM_YOK' })
const durumlar = Object.fromEntries(sonuclar.map(s => [s.key, s.durum]))
const olculemeyen_adimlar = sonuclar.flatMap(s => [
  ...((s.uretim && s.uretim.olculemeyen) || []),
  ...((s.denetim && s.denetim.olculemeyen) || []),
  ...((s.onarim && s.onarim.olculemeyen) || []),
].map(adim => ({ key: s.key, adim })))
const tamamlanan = sonuclar.filter(s => s.durum === 'TAMAM').length
log(`tamamlanan ${tamamlanan}/${GOREVLER.length} · ${Object.entries(durumlar).map(([k, v]) => `${k}:${v}`).join(' ')}`)
if (olculemeyen_adimlar.length) log(`OLCULEMEYEN ADIM VAR (${olculemeyen_adimlar.length}) — bu adımlar geçmiş sayılmadı`)

return {
  gorev_sayisi: GOREVLER.length,
  tamamlanan,
  durumlar,
  sonuclar,
  eksik: sonuclar.filter(s => s.durum === 'URETIM_YOK').map(s => s.key),
  olculemeyen_adimlar,
}
