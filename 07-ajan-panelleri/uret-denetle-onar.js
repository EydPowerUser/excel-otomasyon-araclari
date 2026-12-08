export const meta = {
  name: 'uret-denetle-onar',
  description: 'Tek bir çıktı (basılı form, rapor, şema, sayfa) için: üretici, mercek başına bağımsız denetçiler, çürütücü-onarıcı',
  whenToUse: 'Tek bir belge ya da çıktı üretilecek ve yayımlanmadan önce birkaç farklı açıdan (okur, içerik doğruluğu, baskı) bağımsız olarak denetlenip onarılacaksa',
  phases: [
    { title: 'Üretim', detail: 'üretici ajan: üretici betiği yazar, çıktıyı üretir, görsel öz denetim yapar' },
    { title: 'Denetim', detail: 'mercek başına bağımsız salt okuma denetçi; yalnız kanıtlı bulgu' },
    { title: 'Onarım', detail: 'çürütücü-onarıcı: her bulguyu önce çürütmeye çalışır, doğrulananı düzeltir, son kontrol' },
  ],
}

/*
 * ÜRET → DENETLE → ONAR — tek çıktı için en küçük çok ajanlı kalıp.
 *
 * NE ZAMAN KULLANILIR
 *   - Bir basılı form (ör. A3 iş akışı + not formu), tek bir rapor, bir şema sayfası, bir ekran taslağı ya da bir hesap
 *     sayfası üretilecek ve teslimden önce farklı açılardan denetlenmesi gerekiyorsa.
 *   - Belge birden çok parçaya bölünmüyorsa (bölünüyorsa belge-uretim-paneli.js).
 *   Var olan bir belgeyi yalnız denetlemek için denetim-paneli.js daha uygundur (üretim aşaması yok).
 *
 * NASIL ÇAĞRILIR
 *   Workflow({ name: 'uret-denetle-onar', args: {...} })
 *   Workflow({ scriptPath: '<proje kökü>/Tasarim/workflows/uret-denetle-onar.js', args: {...} })
 *
 * ARGS ŞEMASI
 *   {
 *     ortak: string,            // bağlam: kullanıcının isteği (aynen), okunacak kaynaklar, dil kuralları, denetim aracı,
 *                               //   görüntüleme aracı, Python yolu
 *     uretim_prompt: string,    // ZORUNLU: üreticinin görevi ve öz denetim adımları
 *     lensler: [ { key: string, odak: string } ],   // ZORUNLU, en az bir mercek; key benzersiz
 *     onarim_prompt: string,    // ZORUNLU: onarıcıya düzeltme sonrası yapılacaklar (yeniden üret, kontrol, görüntü)
 *     tasarim?: string,         // bağlayıcı tasarım tarifi; üreticiye ve onarıcıya AYNEN verilir (denetçiye de "ölçüt" olarak)
 *     cikti?: string,           // çıktı dosyasının yolu (denetçi istemlerinde görünür)
 *     uretici?: string,         // üretici betiğin yolu (onarıcı yalnız buna yazar)
 *     donus_semasi?: object,    // üretici ve onarıcı dönüş şeması (kök type:'object'); yoksa varsayılan
 *     onarim_her_zaman?: boolean, // true: bulgu olmasa da onarıcı son kontrol olarak çalışır (varsayılan false: atlanır)
 *     sozlesme?: string, gecici?: string, kurallar?: string, dil?: string
 *   }
 *   Yer tutucular (her istemde): {KEY} · {GECICI} · {CIKTI} · {URETICI}.
 *
 * ÖRNEK ARGS (bir A3 basılı akış şeması ve görüş formu işinden kısaltılmış; yollar ve adlar sentetiktir)
 *   {
 *     ortak: "BAĞLAM: İdare personelinin kâğıt üzerinde okuyup elle not alacağı A3 iş akışı şeması + görüş ve not formu.
 *             Okur yazılım bilmez. Kullanıcının isteği (aynen): '… herkesin anlayacağı basitlikte olsa … ayrı bir dosya
 *             olarak yapalım, ben çıktı alır veririm'. OKU: istem scratch/istem.md, sözleşme, kararlar dosyası, sade dil
 *             örneği _uretim/01b_Sunum_Sade.py, ortak modül _uretim/ortak.py (renkler, yazı tipleri, terim_tara).
 *             DİL: sade, kısa cümle; yazılım kodu ve İngilizce yok. DENETİM: python _uretim/kontrol.py 06_A3 → HATA 0
 *             (A3 boyutu, gömülü yazı tipi, 9 pt altı yok, kod görünmez). GÖRÜNTÜ: python _uretim/goruntule.py {CIKTI}
 *             {GECICI} 1.2 → PNG; gri tonlama için PNG'yi PIL ile 'L' kipine çevir (fotokopi ve siyah-beyaz yazıcı).",
 *     cikti: "C:/Proje/teslim/06_A3_Akis_ve_Not_Formu.pdf",
 *     uretici: "C:/Proje/_uretim/06_A3_Akis.py",
 *     gecici: "C:/Proje/scratch/a3",
 *     tasarim: "SAYFA 1 (A3 yatay): yatay kulvarlar (dört şube) + sağda çıkış kapısı ve dört çıkış; her adım numaralı
 *               kutu (24-30 adım, en çok iki satır); 'her adımda' bandı (olumlu/olumsuz/bekleyecek renkle VE şekille);
 *               kulvar yanında not satırları (aralık ≥ 8 mm); lejant; altbilgi. SAYFA 2: görüş ve not formu — her adım
 *               bir satır (numara ve metin 1. sayfayla birebir, tek Python listesinden), üç onay kutusu (≥ 4,5 mm), not
 *               satırları, boş imza bloğu. GENEL: en az 9 pt, kenar boşluğu ≥ 12 mm, kutu çakışma denetimi.",
 *     uretim_prompt: "Betiği yaz, çalıştır, kontrol.py → HATA 0. İki sayfayı renkli ve gri tonlamalı PNG'ye çevirip bak;
 *                     1. sayfanın dört çeyreğini ölçek 2.5 ile kırpıp ayrıntıya bak (yazı kutuda mı, oklar doğru kutuya mı
 *                     gidiyor, not satırları yazılabilir genişlikte mi). Kusur kalmayana kadar düzelt.",
 *     lensler: [
 *       { key: "sade_okur", odak: "SADE OKUR: yazılım bilmeyen okur gözüyle; okuma sırası belli mi, her adım tek başına
 *                                  anlaşılıyor mu, kod/İngilizce/kısaltma var mı, simgeler lejantsız anlaşılıyor mu." },
 *       { key: "surec", odak: "SÜREÇ VE MEVZUAT DOĞRULUĞU: adımlar istem, sözleşme ve kararlarla tutarlı mı; eksik, yanlış
 *                              ya da yanıltıcı sadeleştirme bulgudur." },
 *       { key: "baski", odak: "BASKI VE EL YAZISI: gerçekten A3 mü (pypdf mediabox); en küçük punto; kenar boşluğu
 *                              (içerik sınırlayıcı kutusunu ölç); yazma satırı aralığı; onay kareleri; 2. sayfadaki her satır
 *                              1. sayfadaki adımla aynı numara ve metinde mi (metni çıkarıp karşılaştır); gri tonlamada
 *                              kulvarlar ve simgeler ayırt ediliyor mu." }
 *     ],
 *     onarim_prompt: "Doğrulananı {URETICI} içinde düzelt; belgeyi yeniden üret; kontrol.py → HATA 0; iki sayfayı renkli
 *                     ve gri tonlamalı PNG olarak Read ile kontrol et."
 *   }
 *
 * AJAN SAYISI VE MALİYET
 *   1 üretici + mercek sayısı + (bulgu varsa ya da onarim_her_zaman ise) 1 onarıcı. Örnek: 1 + 3 + 1 = 5 ajan.
 *   ÖLÇÜLMÜŞ TABAN: önceki panellerde 10-15 ajanlık bir tur ≈ 1,3-1,5 milyon simge ve 15-25 dakika (ajan başına
 *   ortalama ~100 bin). Aşağıdaki rakamlar bu tabana göre TAHMİNDİR; ilk gerçek çalıştırmadan sonra güncelleyin.
 *   Üretici ve onarıcı tabanın 2-5 katıdır (betik yazar, defalarca üretip görüntüye bakar), denetçi tabana yakındır.
 *   Örnek düzen için tahmin ≈ 0,8-1,5 milyon simge.
 *
 * DÖNÜŞ
 *   { uretim, bulgu_sayisi, lens_basina: {key: sayı | 'YANITSIZ'}, bulgular: [{ lens, ... }], onarim, durum,
 *     olculemeyen_adimlar }
 *   durum: TAMAM | KALAN_SORUN_VAR | OLCULEMEYEN_VAR | URETIM_YOK | ONARICI_YANITSIZ
 *
 * DERSLER
 *   1. Mercekler birbirinden FARKLI açılardır (okur · içerik doğruluğu · fiziksel/baskı); aynı istemi üç kez çalıştırmak
 *      çeşitlilik getirmez. Her mercek ölçülebilir ölçütle yazılır (punto, mm, sayfa boyutu, metin eşleşmesi).
 *   2. Denetçi salt okur ve kanıt verir; "bulgu yoksa boş liste" açıkça yazılır. Onarıcı her bulguyu önce kendisi ölçerek
 *      çürütmeye çalışır; tereddütte düşürür ve gerekçesini yazar.
 *   3. Tasarım tarifi ('tasarim') üreticiye ve onarıcıya AYNEN gider: onarıcı tarifi bilmezse bulguyu "düzeltirken"
 *      tarifin başka bir maddesini bozar.
 *   4. Ölçülemeyen adım geçmiş sayılmaz: yanıt vermeyen mercek, çalışmayan kontrol aracı, kilitli ekran yüzünden alınamayan
 *      görüntü 'olculemeyen_adimlar'a girer; durum TAMAM olmaz.
 *   5. Ajanlar Office'i COM ile açmaz; görüntüleme, Office'i kendi kilidiyle sıraya sokan TEK bir araçla yapılır (paralel
 *      denetçiler o kuyrukta bekler). Her ajan kendi {GECICI} klasörüne yazar, birbirinin PNG'lerini ezmez.
 *   6. Mercek sonuçları süzülmeden ÖNCE mercek adıyla eşlenir (null sonuç süzülüp sonra indeksle eşlenirse bulgu yanlış
 *      merceğe yazılır — önceki bir betikte yaşandı).
 *   7. Kota dolarsa journal.jsonl'den aynı args ve resumeFromRunId ile sürdürülür.
 */

const A = args || {}
const LENSLER = Array.isArray(A.lensler) ? A.lensler : []
const DIL = A.dil || 'Türkçe'

if (!A.uretim_prompt) throw new Error('args.uretim_prompt boş')
if (!A.onarim_prompt) throw new Error('args.onarim_prompt boş')
if (!LENSLER.length) throw new Error('args.lensler boş: en az bir {key, odak} verin')
{
  const gorulen = new Set()
  LENSLER.forEach((l, i) => {
    if (!l || !l.key || !l.odak) throw new Error(`args.lensler[${i}]: key ve odak zorunlu`)
    if (gorulen.has(l.key)) throw new Error(`args.lensler: '${l.key}' iki kez geçiyor`)
    gorulen.add(l.key)
  })
}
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
function temel(etiket, key) {
  return {
    KEY: key || '',
    GECICI: geciciYol(etiket) || '(geçici klasör ortak bağlamda)',
    CIKTI: A.cikti || '(çıktı yolu ortak bağlamda)',
    URETICI: A.uretici || '(üretici betik ortak bağlamda)',
  }
}

const KURALLAR = A.kurallar || `GENEL KURALLAR:
- Excel / Word / PowerPoint'i kendin COM ile AÇMA; başka bir sürecin Office uygulamasını kapatma. Görüntüye çevirmek için
  yalnız ortak bağlamda adı verilen aracı kullan: Office'i kendi kilidiyle sıraya sokar, beklemesi normaldir.
- Yalnız üretici betiğe, çıktı dosyasına ve kendi geçici klasörüne yaz; ortak modüller ve başka üreticiler salt okunur.
- Görsel kontrol tahminle yapılmaz: sayfalar PNG'ye çevrilip Read ile görülür; ölçülebilen her şey (sayfa boyutu, punto,
  kenar boşluğu, metin eşleşmesi) betikle ölçülür.
- Yer tutucu yok ("vb.", "vs.", "...", "…", "TODO"); kişi/şirket adı ve kişisel veri yok; imza alanları boş satırdır.
- Hiçbir çıktıyı buluta, bir hesaba ya da paylaşım aracına yükleme; her şey yerel dosyadır.
- Uzun Python betiklerini Write ile dosyaya yaz. ${DIL} yaz.`

const OLCULEMEYEN_NOTU = `ÖLÇÜLEMEYEN ADIM: bir denetimi, ölçümü ya da görüntülemeyi çalıştıramadıysan (araç hata verdi, dosya kilitli,
ekran kilitli, görüntüleme kuyruğu zaman aşımı) onu GEÇTİ sayma ve varsayımla doldurma; "olculemeyen" listesine "adım —
sebep" olarak yaz. Ölçülemeyen adım, geçmiş adım değildir.`

function baglam(etiket, key) {
  const parca = [A.ortak || '']
  if (A.sozlesme) parca.push(`KOORDİNASYON SÖZLEŞMESİ: ${A.sozlesme} — kod, durum ve birim adlarını AYNEN kullan.`)
  parca.push(KURALLAR, OLCULEMEYEN_NOTU)
  const g = geciciYol(etiket)
  if (g) parca.push(`GEÇİCİ DOSYALAR: ${g}${AYRAC} altına yaz (klasör yoksa oluştur); teslim klasörüne geçici dosya bırakma.`)
  return doldur(parca.filter(Boolean).join('\n\n'), temel(etiket, key))
}
function tasarimMetni(etiket) { return A.tasarim ? `TASARIM (bağlayıcı):\n${doldur(A.tasarim, temel(etiket, ''))}` : '' }

const DIZI = { type: 'array', items: { type: 'string' } }

const DONUS_SEMA = A.donus_semasi || {
  type: 'object',
  properties: {
    dosyalar: DIZI,
    sayfa: { type: 'number' },
    kontrol_sonucu: { type: 'string', description: 'denetim aracının çıktısı (HATA sayısı)' },
    gorsel_kontrol: { type: 'string', description: 'hangi sayfalara/bölgelere hangi ölçekte bakıldı, ne görüldü' },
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
          yer: { type: 'string', description: 'sayfa · bölge · adım/öğe numarası' },
          sorun: { type: 'string' },
          kanit: { type: 'string', description: 'gördüğün ya da ölçtüğün değer' },
          duzeltme: { type: 'string' },
          onem: { type: 'string', enum: ['yuksek', 'orta', 'dusuk'] },
        },
        required: ['yer', 'sorun', 'kanit', 'duzeltme', 'onem'],
      },
    },
    olculemeyen: DIZI,
  },
  required: ['bulgular', 'olculemeyen'],
}

const ONARIM_SEMA = A.donus_semasi
  ? {
      ...A.donus_semasi,
      properties: { ...A.donus_semasi.properties, uygulanan: DIZI, dusurulen: DIZI },
      required: [...new Set([...(A.donus_semasi.required || []), 'uygulanan', 'dusurulen'])],
    }
  : {
      ...DONUS_SEMA,
      properties: { ...DONUS_SEMA.properties, uygulanan: DIZI, dusurulen: { type: 'array', items: { type: 'string' }, description: 'çürütülen bulgular, gerekçesiyle' } },
      required: [...DONUS_SEMA.required, 'uygulanan', 'dusurulen'],
    }

// ------------------------------------------------------------------ ÜRETİM
phase('Üretim')
const uretim = await agent(`${baglam('uretici', 'uretici')}

GÖREVİN: ÜRETİCİ.${A.cikti ? ` Çıktı: ${A.cikti}.` : ''}${A.uretici ? ` Üretici betik: ${A.uretici} (yalnız buna yaz).` : ''}
${tasarimMetni('uretici')}

${doldur(A.uretim_prompt, temel('uretici', 'uretici'))}

Döndürürken çıktının düzenini, öz denetimde nelere hangi ölçekte baktığını ve kalan sorunları yaz.`,
  { label: 'uretici', phase: 'Üretim', schema: DONUS_SEMA })

if (!uretim) {
  log('üretici yanıt vermedi — denetim ve onarım atlandı')
  return { uretim: null, bulgu_sayisi: 0, lens_basina: {}, bulgular: [], onarim: null, durum: 'URETIM_YOK', olculemeyen_adimlar: ['uretici — ajan yanıt vermedi'] }
}
log(`üretim: ${uretim.kontrol_sonucu} · kalan ${(uretim.kalan_sorunlar || []).length}`)

// ------------------------------------------------------------------ DENETİM
phase('Denetim')
const lensHam = await parallel(LENSLER.map(l => () => {
  const et = 'denetci:' + l.key
  return agent(`${baglam(et, l.key)}

GÖREVİN: bağımsız DENETÇİ (salt okuma; hiçbir dosyaya YAZMA).${A.cikti ? ` Belge: ${A.cikti}` : ''}${A.uretici ? ` (üretici: ${A.uretici})` : ''}.
Odak: ${doldur(l.odak, temel(et, l.key))}
${A.tasarim ? `Ölçüt olarak tasarım tarifi:\n${doldur(A.tasarim, temel(et, l.key))}` : ''}
Belgeyi kendin görüntüye çevir (kendi geçici klasörüne), Read ile bak; gerekirse metni çıkar ve ölç. YALNIZ kanıtlı bulgu yaz
(yer = sayfa ve bölge/öğe numarası, kanıt = gördüğün ya da ölçtüğün değer). Bulgu YOKSA boş liste döndür — uydurma bulgu en
büyük hatadır.`, { label: et, phase: 'Denetim', schema: BULGU_SEMA })
}))
const sira = { yuksek: 0, orta: 1, dusuk: 2 }
const bulgular = LENSLER.flatMap((l, i) => (lensHam[i] && lensHam[i].bulgular ? lensHam[i].bulgular : []).map(b => ({ lens: l.key, ...b })))
bulgular.sort((a, b) => (sira[a.onem] ?? 3) - (sira[b.onem] ?? 3))
const lensBasina = Object.fromEntries(LENSLER.map((l, i) => [l.key, lensHam[i] ? (lensHam[i].bulgular || []).length : 'YANITSIZ']))
log(`denetim bulgusu: ${bulgular.length} · ${Object.entries(lensBasina).map(([k, v]) => `${k}:${v}`).join(' ')}`)

// ------------------------------------------------------------------ ONARIM
phase('Onarım')
let onarim = null
if (bulgular.length || A.onarim_her_zaman === true) {
  onarim = await agent(`${baglam('onarici', 'onarici')}
${tasarimMetni('onarici')}

GÖREVİN: ÇÜRÜTÜCÜ + ONARICI.${A.uretici ? ` Yalnız ${A.uretici} dosyasına yaz.` : ''}
Üreticinin özeti: ${JSON.stringify(uretim)}
Denetçilerin bulguları (${bulgular.length}): ${JSON.stringify(bulgular)}
HER bulguyu önce ÇÜRÜTMEYE çalış (belgeyi kendin ölç ve gör; tasarım tarifiyle karşılaştır). Doğrulananı düzelt ve
"uygulanan"a yaz; tereddütte düşür ve gerekçesini "dusurulen"e yaz. Bir düzeltme tasarım tarifinin başka bir maddesini
bozuyorsa uygulama, gerekçesiyle düşür.${bulgular.length ? '' : ' Bulgu yok: son kontrol olarak çalış (yeniden üret, denetim aracı, görüntü).'}
${doldur(A.onarim_prompt, temel('onarici', 'onarici'))}`, { label: 'onarici', phase: 'Onarım', schema: ONARIM_SEMA })
  if (!onarim) log(`onarıcı yanıt vermedi — ${bulgular.length} bulgu açık kaldı`)
  else log(`onarım: ${(onarim.uygulanan || []).length} uygulandı, ${(onarim.dusurulen || []).length} düşürüldü · ${onarim.kontrol_sonucu || ''}`)
} else log('doğrulanacak bulgu yok — onarım atlandı (son kontrol için onarim_her_zaman: true)')

// ------------------------------------------------------------------ DÖNÜŞ
const olculemeyen_adimlar = [
  ...(uretim.olculemeyen || []).map(a => `uretici — ${a}`),
  ...LENSLER.flatMap((l, i) => lensHam[i] ? (lensHam[i].olculemeyen || []).map(a => `denetci:${l.key} — ${a}`) : [`denetci:${l.key} — ajan yanıt vermedi`]),
  ...(onarim ? (onarim.olculemeyen || []).map(a => `onarici — ${a}`) : []),
  ...(!onarim && (bulgular.length || A.onarim_her_zaman === true) ? ['onarici — ajan yanıt vermedi'] : []),
]
const sonKalan = onarim ? (onarim.kalan_sorunlar || []) : (uretim.kalan_sorunlar || [])
let durum
if ((bulgular.length || A.onarim_her_zaman === true) && !onarim) durum = 'ONARICI_YANITSIZ'
else if (olculemeyen_adimlar.length) durum = 'OLCULEMEYEN_VAR'
else if (sonKalan.length) durum = 'KALAN_SORUN_VAR'
else durum = 'TAMAM'
log(`durum: ${durum}`)
if (olculemeyen_adimlar.length) log(`OLCULEMEYEN ADIM VAR (${olculemeyen_adimlar.length}) — bu adımlar geçmiş sayılmadı`)

return { uretim, bulgu_sayisi: bulgular.length, lens_basina: lensBasina, bulgular, onarim, durum, olculemeyen_adimlar }
