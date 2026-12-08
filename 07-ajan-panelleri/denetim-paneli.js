/**
 * DENETİM PANELİ — çok ajanlı belge/hesap denetimi (yeniden kullanılabilir).
 *
 * Ne yapar: bir belgeyi (Word notu, Excel sayfası, rapor, kod) birbirinden bağımsız denetçilere farklı yönlerden inceletir;
 * her bulguyu kaynağa bakarak ÇÜRÜTMEYE çalışan ikinci bir ajan doğrular; sonunda "ne eksik kaldı" diye soran bir
 * tamamlık eleştirmeni çalışır. Yalnız doğrulamadan geçen bulgular uygulanır.
 *
 * Kullanım:
 *   Workflow({ scriptPath: "<yol>/denetim-paneli.js", args: {...} })
 *
 * args şeması:
 *   {
 *     ortak: "Ortak bağlam: belgenin yolu, kaynak dosyalar, doğrulanmış rakamlar, kurallar",
 *     denetciler: [ { key: "aritmetik", prompt: "Bu denetçinin görevi ve kontrol listesi" } ],
 *     cap: 10,            // kaç bulgu doğrulanacak (önem sırasına göre); varsayılan 10
 *     dil: "Türkçe"
 *   }
 *
 * Kural: ajanlara "Excel/Word'ü COM ile açma" ve "bulgu yoksa boş liste dön; uydurma bulgu en büyük hatadır" denir.
 */
export const meta = {
  name: 'denetim-paneli',
  description: 'Bagimsiz denetciler, her bulguyu curutmeye calisan dogrulama ve tamamlik elestirisi',
  whenToUse: 'Idareye/mudurluge gidecek bir belge, rapor ya da hesap sayfasi yayimlanmadan once hatalarini bulmak icin',
  phases: [
    { title: 'Denetim', detail: 'bagimsiz denetciler bulgu uretir' },
    { title: 'Dogrulama', detail: 'her bulguyu kaynaga bakarak curutmeye calisan denetci' },
    { title: 'Sentez', detail: 'eksik kalan kontrolleri arayan elestirmen' },
  ],
}

const A = args || {}
const ORTAK_HAM = A.ortak || ''
const DENETCILER = A.denetciler || []
const CAP = A.cap || 10
const DIL = A.dil || 'Türkçe'
if (!DENETCILER.length) throw new Error('args.denetciler bos: en az bir denetci verin')

const ORTAK = `${ORTAK_HAM}

KURALLAR: Excel / Word dosyalarini COM ile ACMA (baska bir surec onlarla calisiyor olabilir); dosyalari Read ile, gerekirse
python + openpyxl (data_only=True) ile ya da hazir JSON dokumleriyle oku. Her bulguda KANIT ver: hangi dosya/satir/hucre,
hangi deger. Emin olmadigin seyi bulgu diye yazma. Bulgu YOKSA bos liste don — uydurma bulgu en buyuk hatadir. ${DIL} yaz.`

const BULGU_SEMA = {
  type: 'object',
  properties: {
    findings: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          severity: { type: 'string', enum: ['yuksek', 'orta', 'dusuk'] },
          yer: { type: 'string', description: 'belgenin hangi bolumu/cumlesi' },
          sorun: { type: 'string' },
          kanit: { type: 'string', description: 'dosya/hucre/satir ve deger' },
          oneri: { type: 'string', description: 'somut duzeltme' },
        },
        required: ['severity', 'yer', 'sorun', 'kanit', 'oneri'],
      },
    },
  },
  required: ['findings'],
}

const DOGRULAMA_SEMA = {
  type: 'object',
  properties: {
    gecerli: { type: 'boolean' },
    gerekce: { type: 'string' },
    duzeltme: { type: 'string', description: 'gecerliyse uygulanacak kesin metin/sayi' },
  },
  required: ['gecerli', 'gerekce'],
}

phase('Denetim')
const raw = await parallel(DENETCILER.map(d => () =>
  agent(`${ORTAK}\n\nGOREVIN: ${d.prompt}`, { label: `denetim:${d.key}`, phase: 'Denetim', schema: BULGU_SEMA })
    .then(r => (r && r.findings ? r.findings.map(f => ({ ...f, denetci: d.key })) : []))))

const hepsi = raw.filter(Boolean).flat()
const sira = { yuksek: 0, orta: 1, dusuk: 2 }
hepsi.sort((a, b) => sira[a.severity] - sira[b.severity])
const dogrulanacak = hepsi.slice(0, CAP)
if (hepsi.length > CAP) log(`${hepsi.length} bulgunun ilk ${CAP} tanesi dogrulanacak; ${hepsi.length - CAP} dusuk oncelikli bulgu dogrulanmadan raporlanacak`)
log(`${hepsi.length} bulgu toplandi (${DENETCILER.map(d => `${d.key}:${hepsi.filter(f => f.denetci === d.key).length}`).join(' ')})`)

phase('Dogrulama')
const dogrulanmis = await parallel(dogrulanacak.map((f, i) => () =>
  agent(`${ORTAK}

GOREVIN: BU BULGUYU CURUTMEYE CALIS. Baska bir denetci su bulguyu yazdi:
  onem: ${f.severity}
  yer: ${f.yer}
  sorun: ${f.sorun}
  kanit: ${f.kanit}
  onerdigi duzeltme: ${f.oneri}

Kaynaga BIZZAT bakarak dogrula. Bulgu yanlissa, eksik anlasilmissa ya da belgenin amaci acisindan onemsizse gecerli=false don.
Gercekten duzeltilmesi gerekiyorsa gecerli=true don ve "duzeltme" alanina uygulanacak KESIN metni/sayiyi yaz.
Tereddut ediyorsan gecerli=false tarafina meylet.`,
    { label: `dogrula:${f.denetci}#${i + 1}`, phase: 'Dogrulama', schema: DOGRULAMA_SEMA })
    .then(v => (v ? { ...f, ...v } : null))))

const gecerliler = dogrulanmis.filter(Boolean).filter(v => v.gecerli)

phase('Sentez')
const critic = await agent(`${ORTAK}

GOREVIN: TAMAMLIK ELESTIRISI. Dogrulamayi asan bulgular:
${gecerliler.length ? gecerliler.map((f, i) => `${i + 1}. [${f.severity}/${f.denetci}] ${f.yer}: ${f.sorun} -> ${f.duzeltme || f.oneri}`).join('\n') : '(gecerli bulgu yok)'}

Belgeyi ve kaynaklari kendin de oku. Sorularin: (1) Hangi kontrol HIC yapilmadi? (2) Belge ile gercek davranis arasinda
bulgularin yakalamadigi bir fark var mi? (3) Bu belgenin en zayif noktasi nedir? Her maddeyi tek cumlede, somut yaz.`,
  { label: 'tamamlik-elestirisi', phase: 'Sentez',
    schema: { type: 'object', properties: { eksikler: { type: 'array', items: { type: 'string' } }, genel: { type: 'string' } }, required: ['eksikler', 'genel'] } })

return {
  toplam_bulgu: hepsi.length,
  dogrulanan: dogrulanmis.filter(Boolean).length,
  gecerli_bulgular: gecerliler.map(f => ({ onem: f.severity, denetci: f.denetci, yer: f.yer, sorun: f.sorun, kanit: f.kanit, duzeltme: f.duzeltme || f.oneri, gerekce: f.gerekce })),
  curutulenler: dogrulanmis.filter(Boolean).filter(v => !v.gecerli).map(f => ({ denetci: f.denetci, sorun: f.sorun, red_gerekcesi: f.gerekce })),
  dogrulanmayan_dusuk_oncelikli: hepsi.slice(CAP).map(f => ({ onem: f.severity, denetci: f.denetci, yer: f.yer, sorun: f.sorun })),
  elestirmen: critic,
}
