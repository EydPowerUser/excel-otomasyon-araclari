/**
 * TASARIM PANELİ — çok ajanlı tasarım/öneri üretimi (yeniden kullanılabilir).
 *
 * Ne yapar: verilen her KONU için birbirinden bağımsız tasarımcılar (her biri farklı bir "açı" ile) tam bir öneri hazırlar;
 * ardından her konunun önerileri bir jüri tarafından puanlanır ve tek uygulanabilir tasarıma sentezlenir; sonunda
 * kullanıcıya sunulacak Türkçe özet metin üretilir.
 *
 * Kullanım:
 *   Workflow({ scriptPath: "<yol>/tasarim-paneli.js", args: {...} })
 *
 * args şeması:
 *   {
 *     ortak: "Tüm ajanlara verilecek ortak bağlam (dosya yolları, kısıtlar, kurallar)",
 *     konular: [
 *       { key: "kilavuz",
 *         madde: "Çözülecek problem tek cümle",
 *         ekstra: "Mevcut durum, sınırlar, ilgili kod/dosya yolları",
 *         acilar: ["1. tasarımcının bakış açısı", "2. ...", "3. ..."] }
 *     ],
 *     dil: "Türkçe" (varsayılan)
 *   }
 *
 * Notlar:
 *  - Ajanlar Excel/Word'ü COM ile AÇMAZ; ortak bağlamda bunu yazın (aynı anda başka süreç dosyayı kullanıyor olabilir).
 *  - Jüri aşaması model kotasına takılırsa öneriler yine journal.jsonl'de kalır; sentez elle yapılabilir.
 */
export const meta = {
  name: 'tasarim-paneli',
  description: 'Her konu icin bagimsiz tasarimcilar, juri puanlamasi ve tek uygulanabilir tasarima sentez',
  whenToUse: 'Bir arayuz/belge/sayfa tasariminda birden cok iyi secenek uretip aralarindan gerekceli secim yapmak gerektiginde',
  phases: [
    { title: 'Oneriler', detail: 'her konu icin farkli acilardan bagimsiz tasarimlar' },
    { title: 'Juri', detail: 'puanlama ve tek tasarima sentez' },
    { title: 'Sentez', detail: 'kullaniciya sunulacak ozet metin' },
  ],
}

const A = args || {}
const ORTAK = A.ortak || ''
const KONULAR = A.konular || []
const DIL = A.dil || 'Türkçe'
if (!KONULAR.length) throw new Error('args.konular bos: en az bir konu verin')

const ONERI_SEMA = {
  type: 'object',
  properties: {
    baslik: { type: 'string' },
    ozet: { type: 'string', description: '3-5 cumle' },
    yerlesim: { type: 'string', description: 'ASCII/metin yerlesim taslagi; somut adres/alan adlariyla' },
    kaldirilanlar: { type: 'array', items: { type: 'string' } },
    eklenenler: { type: 'array', items: { type: 'string' } },
    uygulama_notlari: { type: 'string', description: 'kodda nerede ne degisir; riskler' },
    artilar: { type: 'array', items: { type: 'string' } },
    eksiler: { type: 'array', items: { type: 'string' } },
  },
  required: ['baslik', 'ozet', 'yerlesim', 'kaldirilanlar', 'eklenenler', 'uygulama_notlari', 'artilar', 'eksiler'],
}

const JURI_SEMA = {
  type: 'object',
  properties: {
    puanlar: {
      type: 'array',
      items: {
        type: 'object',
        properties: { oneri: { type: 'string' }, puan: { type: 'number' }, gerekce: { type: 'string' } },
        required: ['oneri', 'puan', 'gerekce'],
      },
    },
    kazanan: { type: 'string' },
    sentez: { type: 'string', description: 'kazanan + digerlerinden alinan en iyi fikirler; somut ve uygulanabilir' },
    kullaniciya_sorulacak: { type: 'array', items: { type: 'string' }, description: 'en fazla 2 gercek karar sorusu' },
  },
  required: ['puanlar', 'kazanan', 'sentez', 'kullaniciya_sorulacak'],
}

phase('Oneriler')
const oneriler = await parallel(KONULAR.map(k => () =>
  parallel((k.acilar || ['(serbest)']).map((aci, i) => () =>
    agent(`${ORTAK}

SENIN KONUN: ${k.madde}
${k.ekstra || ''}

SENIN ACIN (bu bakis acisiyla, digerlerinden bagimsiz, tek ve TAM bir oneri hazirla): ${aci}
Once ilgili dosyalari OKU (kod, PDF, belge). Sonra oneriyi yaz: yerlesim taslagini somut adreslerle ver, hangi stil/formul/alan
kullanilacagini soyle, riskleri yaz. ${DIL} yaz. Uydurma bilgi verme; her iddiayi kaynaktan dogrula.`,
      { label: `oneri:${k.key}#${i + 1}`, phase: 'Oneriler', schema: ONERI_SEMA })))
    .then(list => ({ key: k.key, madde: k.madde, oneriler: (list || []).filter(Boolean) }))))

phase('Juri')
const juri = await parallel(oneriler.filter(Boolean).map(k => () =>
  agent(`${ORTAK}

KONU: ${k.madde}

Asagida ${k.oneriler.length} bagimsiz oneri var. Sen JURISIN. Her birini 1-10 puanla (olcutler: istegi karsilama, anlasilirlik,
uygulanabilirlik, mevcut tasarimla tutarlilik, bakim kolayligi). Kazanani sec ve digerlerinden alinacak en iyi fikirleri ekleyerek
TEK uygulanabilir tasarim yaz. Gercek karar gerektiren en fazla 2 soru yaz; yoksa bos liste. ${DIL} yaz.

${k.oneriler.map((o, i) => `--- ONERI ${i + 1}: ${o.baslik}
OZET: ${o.ozet}
YERLESIM:
${o.yerlesim}
KALDIRILAN: ${(o.kaldirilanlar || []).join(' | ')}
EKLENEN: ${(o.eklenenler || []).join(' | ')}
UYGULAMA: ${o.uygulama_notlari}
ARTI: ${(o.artilar || []).join(' | ')}
EKSI: ${(o.eksiler || []).join(' | ')}`).join('\n\n')}`,
    { label: `juri:${k.key}`, phase: 'Juri', schema: JURI_SEMA })
    .then(j => (j ? { key: k.key, madde: k.madde, juri: j, oneriler: k.oneriler } : null))))

phase('Sentez')
const gecerli = juri.filter(Boolean)
const metin = gecerli.length
  ? await agent(`${ORTAK}

Konularin juri sonuclari asagida. Kullaniciya sunulacak KISA bir oneri metni yaz (${DIL}): her konu icin (a) onerilen tasarim
4-6 cumle, (b) neden bu, (c) alternatif tek cumle, (d) varsa kullaniciya soru. Markdown, kisa basliklar, 600-900 kelime.

${gecerli.map(k => `=== ${k.madde}
KAZANAN: ${k.juri.kazanan}
SENTEZ: ${k.juri.sentez}
SORULAR: ${(k.juri.kullaniciya_sorulacak || []).join(' | ') || '-'}
PUANLAR: ${(k.juri.puanlar || []).map(p => `${p.oneri}: ${p.puan}`).join(', ')}`).join('\n\n')}`,
      { label: 'sentez-metni', phase: 'Sentez' })
  : '(juri asamasi tamamlanamadi; oneriler journal.jsonl icinde)'

return {
  metin,
  juri: gecerli.map(k => ({ konu: k.key, kazanan: k.juri.kazanan, sentez: k.juri.sentez, sorular: k.juri.kullaniciya_sorulacak, puanlar: k.juri.puanlar })),
  oneri_sayisi: oneriler.filter(Boolean).reduce((n, k) => n + k.oneriler.length, 0),
}
