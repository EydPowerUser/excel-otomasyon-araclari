// SPDX-License-Identifier: MIT
// WF_CALISTIR — iş akışı şablonlarını SAHTE çalışma ortamıyla koşturur (ajan çağrılmaz, simge harcanmaz). GENEL.
//
//   node wf_calistir.mjs [şablon klasörü]        → senaryo başına bir satır; sonda TOPLAM HATA; çıkış 1 = hata var
//
// Klasör verilmezse: bu dosyanın yanında kaynak-analizi-paneli.js varsa orası (Araclar/07-ajan-panelleri), yoksa
// ../workflows (Tasarim/araclar → Tasarim/workflows). Her şablon önce wf_denetle.mjs ile denetlenip sarılır.
// Her ajan çağrısında sınanan: istem dolu, label var, phase meta'da, doldurulmamış {YER_TUTUCU} / undefined /
// [object Object] yok, şema geçerli (kök object, required ⊆ properties, boş enum yok). Senaryolar: temiz · bulgulu ·
// ölü (null dönen) ajan · ölçülemeyen · onarim_cap · ayri_onarim · onarim_her_zaman · çelişkili denetçi · hatalı args
// reddi (yinelenen key, aynı dosyanın iki yazarı, eksik zorunlu alan). Ölü merceğin bulgusunun başka merceğe yazılmaması
// ayrıca sınanır (indeks kayması dersi). Şablona yeni bir args ya da dönüş alanı eklediğinizde buraya senaryo ekleyin.
// DOKUM=<düzenli ifade> ortam değişkeniyle eşleşen ajanların istemleri ekrana dökülür.
// İş akışı şablonları kütüphanesi (22.10.2026).
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { denetle } from './wf_denetle.mjs'

const BURASI = path.dirname(fileURLToPath(import.meta.url))
const SABLON_KLASORU = process.argv[2]
  || (fs.existsSync(path.join(BURASI, 'kaynak-analizi-paneli.js')) ? BURASI : path.join(BURASI, '..', 'workflows'))
const SARILI = {}
for (const ad of ['kaynak-analizi-paneli', 'model-yama-paneli', 'belge-uretim-paneli', 'uret-denetle-onar']) {
  const r = denetle(path.join(SABLON_KLASORU, ad + '.js'))
  if (r.hatalar.length) {
    console.log(`${ad}: wf_denetle HATA ${r.hatalar.length} — önce onu düzeltin`)
    for (const h of r.hatalar) console.log('   - ' + h)
    process.exit(1)
  }
  SARILI[ad] = r.sarili
}
console.log('şablon klasörü: ' + SABLON_KLASORU)
let toplamHata = 0
function hata(s) { toplamHata++; console.log('   HATA: ' + s) }

function semaDenetle(s, yol) {
  if (!s || s.type !== 'object' || !s.properties) { hata(`${yol}: kök type:'object' + properties değil`); return }
  for (const r of s.required || []) if (!(r in s.properties)) hata(`${yol}: required '${r}' properties içinde yok`)
  for (const [k, v] of Object.entries(s.properties)) {
    if (v.type === 'object' && v.properties) semaDenetle(v, yol + '.' + k)
    if (v.type === 'array' && v.items && v.items.type === 'object') semaDenetle(v.items, yol + '.' + k + '[]')
    if (v.enum && !v.enum.length) hata(`${yol}.${k}: boş enum`)
  }
}

function sahte(s, ctx, ad) {
  if (!s) return 'metin'
  if (s.enum) return s.enum[ctx.sayac++ % s.enum.length]
  if (s.type === 'string') return 'örnek ' + (ad || '')
  if (s.type === 'number' || s.type === 'integer') return 1
  if (s.type === 'boolean') return ad === 'gecti' ? !(ctx.bulgulu || ctx.celiskili) : true
  if (s.type === 'array') {
    const n = (ad === 'bulgular' || ad === 'onerilen_sorular' || ad === 'eksik_alan_talepleri' || ad === 'kod_eslestirmeleri') ? (ctx.bulgulu ? 3 : 0)
      : (ad === 'olculemeyen' ? (ctx.olculemeyen ? 1 : 0) : ((ad === 'kalan_sorunlar' || ad === 'kalan') ? (ctx.bulgulu ? 1 : 0) : 1))
    return Array.from({ length: n }, () => sahte(s.items, ctx, ad))
  }
  if (s.type === 'object') {
    if (!s.properties) return { ornek: 1 }
    const o = {}
    for (const [k, v] of Object.entries(s.properties)) o[k] = sahte(v, ctx, k)
    return o
  }
  return null
}

async function kos(ad, args, senaryo) {
  const mod = await import(pathToFileURL(SARILI[ad]).href + '?t=' + encodeURIComponent(senaryo.ad))
  const fazlar = mod.meta.phases.map(p => p.title)
  const cagrilar = [], loglar = [], fazCagri = []
  const ctx = { sayac: 0, bulgulu: !!senaryo.bulgulu, olculemeyen: !!senaryo.olculemeyen, celiskili: !!senaryo.celiskili }
  const agent = async (prompt, opts = {}) => {
    cagrilar.push({ label: opts.label, phase: opts.phase, uzunluk: prompt.length, istem: String(prompt) })
    if (process.env.DOKUM && new RegExp(process.env.DOKUM).test(ad + '|' + senaryo.ad + '|' + opts.label)) console.log('\n======== ' + ad + ' | ' + senaryo.ad + ' | ' + opts.label + '\n' + prompt + '\n========')
    if (typeof prompt !== 'string' || prompt.length < 50) hata(`${opts.label}: istem boş/kısa`)
    if (!opts.label) hata('label yok')
    if (!fazlar.includes(opts.phase)) hata(`${opts.label}: phase '${opts.phase}' meta'da yok`)
    const kalan = prompt.match(/\{[A-Z][A-Z_]{2,}\}/g)
    if (kalan) hata(`${opts.label}: doldurulmamış yer tutucu ${[...new Set(kalan)].join(' ')}`)
    if (/undefined|\[object Object\]/.test(prompt)) hata(`${opts.label}: istemde 'undefined' ya da '[object Object]'`)
    if (opts.schema) semaDenetle(opts.schema, opts.label)
    if (senaryo.olu && senaryo.olu.test(opts.label)) return null
    return opts.schema ? sahte(opts.schema, ctx, '') : 'metin dönüş'
  }
  const parallel = async thunks => Promise.all(thunks.map(t => Promise.resolve().then(t).catch(e => { hata('thunk attı: ' + e.message); return null })))
  const pipeline = async (items, ...stages) => Promise.all(items.map(async (it, i) => {
    let r = it
    try { for (let s = 0; s < stages.length; s++) r = await stages[s](r, it, i); return r } catch (e) { hata('pipeline aşaması attı: ' + e.message); return null }
  }))
  const phase = t => { fazCagri.push(t); if (!fazlar.includes(t)) hata(`phase('${t}') meta'da yok`) }
  const log = m => loglar.push(m)
  let sonuc
  try {
    sonuc = await mod.__govde(args, agent, parallel, pipeline, phase, log, { total: null, spent: () => 0, remaining: () => Infinity }, async () => null)
  } catch (e) {
    if (senaryo.beklenenHata) {
      if (!new RegExp(senaryo.beklenenHata).test(e.message)) hata(`beklenen hata '${senaryo.beklenenHata}', gelen '${e.message}'`)
      console.log(`${ad} / ${senaryo.ad}: beklenen ret → ${e.message}`)
      return
    }
    hata('gövde attı: ' + e.stack.split('\n').slice(0, 3).join(' | ')); return
  }
  if (senaryo.beklenenHata) { hata(`'${senaryo.beklenenHata}' reddi bekleniyordu, betik çalıştı`); return }
  try { JSON.stringify(sonuc) } catch (e) { hata('dönüş JSON değil') }
  if (senaryo.denetle) senaryo.denetle(sonuc, cagrilar, loglar)
  if (senaryo.denetle2) senaryo.denetle2(cagrilar)
  console.log(`${ad} / ${senaryo.ad}: ${cagrilar.length} ajan · fazlar ${[...new Set(fazCagri)].join('>')} · dönüş anahtarları: ${Object.keys(sonuc || {}).join(',')}`)
  for (const l of loglar) console.log('     log: ' + l.slice(0, 170))
}

// ----------------------------------------------------------------- örnek args (şablon yorumlarındaki örneklerin özü)
const ORTAK = 'BAĞLAM: sentetik tasarım paketi. Python: C:/Python/python.exe. Denetim: python _uretim/kontrol.py. Görüntü: python _uretim/goruntule.py.'
const kaynakArgs = {
  ortak: ORTAK, sozlesme: 'C:/Proje/scratch/sozlesme.md', gecici: 'C:\\Proje\\scratch\\analiz_gecici',
  gorevler: [
    { key: 'satis_pdf', etiket: "Satış biriminin ihtiyaç analizi PDF'i", prompt: 'PDF çözümle; ÇIKTI scratch/analiz/A_satis.json; geçici {GECICI}; anahtar {KEY}.', denetim_odagi: 'şema okları görüntüyle ({KEY})' },
    { key: 'terim', prompt: 'Terim sözlüğü kur; ÇIKTI icerik_modeli/terim_sozlugu.json.' },
    { key: 'gereksinim', prompt: 'Gereksinim izleme listesi; ÇIKTI scratch/analiz/A_gereksinim.json.' },
  ],
}
const yamaArgs = {
  ortak: ORTAK, sozlesme: 'C:/Proje/scratch/sozlesme.md', gecici: 'C:/Proje/scratch/model_gecici',
  yama_notu: 'YAMA PROTOKOLÜ: çıktın scratch/yama/{KEY}.json.',
  gorevler: [
    { key: 'vm_yapi', prompt: 'veri_modeli yapısal güncelleme.' },
    { key: 'sm_durum', prompt: 'durum makinesi.' },
    { key: 'kural_motoru', mod: 'dogrudan', dosya: 'C:/Proje/_uretim/icerik_modeli/kural_motoru.json', prompt: 'kural motoru ({KEY}).' },
  ],
  birlestirici_prompt: '1. birlestir.py --uygula 2. atif_denetimi.py --ayrinti. {YAMA_OZETLERI}',
  takipler: [
    { key: 'sorular', dosya: 'C:/Proje/_uretim/icerik_modeli/sorular.json', prompt: 'Soru kataloğu. Önerilenler: {ONERILEN_SORULAR}' },
    { key: 'terim_veri_modeli', dosya: 'C:/Proje/_uretim/icerik_modeli/veri_modeli.json', prompt: 'Terim süpürmesi. {KOD_ESLESTIRMELERI} {BIRLESTIRME_OZETI}' },
    { key: 'terim_surec', dosya: 'C:/Proje/_uretim/icerik_modeli/surec_ve_mimari.json', prompt: 'Terim süpürmesi. {EKSIK_ALAN_TALEPLERI}' },
  ],
  lensler: [{ key: 'yapisal', odak: 'YAPISAL' }, { key: 'mesleki', odak: 'MESLEKİ' }, { key: 'gereksinim', odak: 'GEREKSİNİM' }],
  denetim_notu: 'Model dosyalarını oku.', onarim_notu: 'Önce yedek.', onarim_cap: 5,
}
const belgeArgs = {
  ortak: ORTAK, sozlesme: 'C:/Proje/scratch/sozlesme.md', gecici: 'C:/Proje/scratch/uretim',
  ciktilar: { '01': 'C:/Proje/teslim/01_Sunum.pptx', '02': 'C:/Proje/teslim/02_Bilgi_Notu.pdf', '04': 'C:/Proje/teslim/04_Akis.pdf' },
  belgeler: [
    { key: '01a', prompt: 'sunum_a.py; deneme --cikti {GECICI}/01a.pptx' },
    { key: '01b', prompt: 'sunum_b.py' },
    { key: '02', prompt: 'bilgi notu' },
  ],
  moduller: [{ key: 'm1', prompt: 'akis_m1.py {GECICI}' }, { key: 'm2', prompt: 'akis_m2.py' }],
  modul_notu: 'Ortak kite dokunma.',
  birlestiriciler: [
    { key: '01', girdiler: ['01a', '01b'], prompt: '01 birleştir. {GIRDI_OZETLERI}' },
    { key: '04', girdiler: ['m1', 'm2'], prompt: '04 birleştir.' },
  ],
  denetciler: [
    { key: 'gereksinim', her_belge: true, prompt: 'GEREKSİNİM — belge {BELGE} ({DOSYA}).' },
    { key: 'capraz', prompt: 'ÇAPRAZ — belgeler:\n{CIKTILAR}' },
    { key: 'gorsel', prompt: 'GÖRSEL' }, { key: 'terim', prompt: 'TERİM' },
  ],
  onarim_hedefleri: { '01': 'sunum_a.py, sunum_b.py', '02': '02_Bilgi_Notu.py', '04': 'akis_m1.py, akis_m2.py, akis_kit.py' },
  onarim_notu: 'kontrol.py → HATA 0', son_kapi_prompt: 'kontrol.py bütün belgeler.',
}
const tekArgs = {
  ortak: ORTAK + ' Görüntü: goruntule.py {CIKTI} {GECICI} 1.2', cikti: 'C:/Proje/teslim/06_A3.pdf', uretici: 'C:/Proje/_uretim/06_A3.py', gecici: 'C:/Proje/scratch/a3',
  tasarim: 'SAYFA 1 A3 yatay kulvarlar; SAYFA 2 not formu.',
  uretim_prompt: 'Betiği yaz, çalıştır, kontrol.py → HATA 0.',
  lensler: [{ key: 'sade_okur', odak: 'SADE OKUR' }, { key: 'surec', odak: 'SÜREÇ' }, { key: 'baski', odak: 'BASKI ({CIKTI})' }],
  onarim_prompt: 'Doğrulananı {URETICI} içinde düzelt.',
}

const kopya = o => JSON.parse(JSON.stringify(o))

// ----------------------------------------------------------------- senaryolar
await kos('kaynak-analizi-paneli', kaynakArgs, { ad: 'temiz', denetle: s => { if (s.tamamlanan !== 3) hata('tamamlanan 3 olmalı: ' + JSON.stringify(s.durumlar)) } })
await kos('kaynak-analizi-paneli', { ...kopya(kaynakArgs), ayri_onarim: true }, { ad: 'ayri_onarim+bulgulu', bulgulu: true,
  denetle: (s, c) => { if (c.filter(x => x.phase === 'Onarım').length !== 3) hata('3 onarım ajanı bekleniyordu') } })
await kos('kaynak-analizi-paneli', kaynakArgs, { ad: 'olu_ajan+olculemeyen', olu: /^denetim:terim$|^analiz:gereksinim$/, olculemeyen: true,
  denetle: s => {
    if (s.durumlar.terim !== 'DENETIM_YOK') hata('terim DENETIM_YOK olmalı, gelen ' + s.durumlar.terim)
    if (s.durumlar.gereksinim !== 'URETIM_YOK') hata('gereksinim URETIM_YOK olmalı')
    if (s.durumlar.satis_pdf !== 'OLCULEMEYEN_VAR') hata('satis_pdf OLCULEMEYEN_VAR olmalı')
    if (s.tamamlanan !== 0) hata('tamamlanan 0 olmalı')
  } })
await kos('kaynak-analizi-paneli', { ...kopya(kaynakArgs), ayri_onarim: true }, { ad: 'ayri_onarim+celiskili_denetci', celiskili: true,
  denetle: (s, c) => {
    if (Object.values(s.durumlar).some(d => d !== 'KALAN_SORUN_VAR')) hata('gecti=false + boş bulgu TAMAM sayılmamalı: ' + JSON.stringify(s.durumlar))
    if (c.some(x => x.phase === 'Onarım')) hata('bulgusuz denetimde onarım ajanı çalışmamalı')
  } })
await kos('kaynak-analizi-paneli', { gorevler: [{ key: 'a', prompt: 'x' }, { key: 'a', prompt: 'y' }] }, { ad: 'yinelenen_key', beklenenHata: 'iki kez' })
await kos('kaynak-analizi-paneli', {}, { ad: 'bos_args', beklenenHata: 'gorevler boş' })

await kos('model-yama-paneli', yamaArgs, { ad: 'temiz', denetle: (s, c) => { if (s.onarim !== null) hata('bulgusuz turda onarım çalışmamalı'); if (c.length !== 10) hata('10 ajan bekleniyordu, gelen ' + c.length); if (s.durum !== 'TAMAM') hata('durum TAMAM olmalı, gelen ' + s.durum) } })
await kos('model-yama-paneli', yamaArgs, { ad: 'bulgulu+cap', bulgulu: true,
  denetle: s => {
    if (s.bulgu_sayisi !== 9) hata('9 bulgu bekleniyordu')
    if (s.onarima_gitmeyen.length !== 4) hata('cap=5 ile 4 bulgu dışarıda kalmalı')
    if (!s.onarim) hata('onarım çalışmalı')
    if (s.onerilen_sorular.length < 1) hata('önerilen sorular toplanmalı')
    if (!s.bulgular[0].lens) hata('bulgu lens adı taşımalı')
    if (s.durum !== 'KALAN_SORUN_VAR') hata('onarıma gitmeyen bulgu varken durum KALAN_SORUN_VAR olmalı, gelen ' + s.durum)
  }, denetle2: c => {
    const o = c.find(x => x.label === 'onarici')
    if (!o || !o.istem.includes('KAPANIŞ')) hata('onarıcı istemi denetim aracını yeniden çalıştırma (KAPANIŞ) talimatını içermeli')
  } })
await kos('model-yama-paneli', yamaArgs, { ad: 'olu_yama_ve_denetci', olu: /^yama:sm_durum$|^denetci:mesleki$/, bulgulu: true,
  denetle: s => {
    if (!s.yanitsiz_yamalar.includes('sm_durum')) hata('sm_durum yanıtsız listede olmalı')
    if (!s.olculemeyen_adimlar.some(a => a.startsWith('denetci:mesleki'))) hata('ölü denetçi ölçülemeyen olmalı')
    if (s.bulgular.some(b => b.lens === 'mesleki')) hata('ölü merceğin bulgusu olamaz (indeks kayması)')
    if (s.durum !== 'OLCULEMEYEN_VAR') hata('durum OLCULEMEYEN_VAR olmalı, gelen ' + s.durum)
  } })
await kos('model-yama-paneli', { ...kopya(yamaArgs), takipler: [{ key: 'a', dosya: 'C:/x/y.json', prompt: 'p' }, { key: 'b', dosya: 'c:\\X\\Y.json', prompt: 'q' }] },
  { ad: 'ayni_dosya_iki_takip', beklenenHata: 'tek yazarı' })
await kos('model-yama-paneli', { ...kopya(yamaArgs), gorevler: [{ key: 'a', mod: 'dogrudan', prompt: 'p' }] }, { ad: 'dogrudan_dosyasiz', beklenenHata: 'dosya zorunlu' })
await kos('model-yama-paneli', { ...kopya(yamaArgs), birlestirici_prompt: '' }, { ad: 'birlestiricisiz', beklenenHata: 'birlestirici_prompt' })
await kos('model-yama-paneli', { ...kopya(yamaArgs), takipler: [], lensler: [] }, { ad: 'takipsiz_lenssiz', bulgulu: true,
  denetle: s => { if (s.onarim !== null) hata('lens yokken onarım olmamalı') } })
await kos('model-yama-paneli', { ...kopya(yamaArgs), lensler: [] }, { ad: 'merceksiz_temiz',
  denetle: s => { if (s.durum !== 'DENETIM_YOK') hata('mercek yokken durum DENETIM_YOK olmalı, gelen ' + s.durum) } })

await kos('belge-uretim-paneli', belgeArgs, { ad: 'temiz', denetle: (s, c) => {
  if (c.filter(x => x.phase === 'Denetim').length !== 6) hata('6 denetçi bekleniyordu (3 her_belge + 3)')
  if (c.filter(x => x.phase === 'Onarım').length !== 0) hata('bulgusuz turda onarım olmamalı')
  if (s.durum !== 'TAMAM') hata('durum TAMAM olmalı, gelen ' + s.durum)
} })
await kos('belge-uretim-paneli', belgeArgs, { ad: 'bulgulu', bulgulu: true, denetle: (s, c) => {
  const top = Object.values(s.denetim.belge_basina).reduce((a, b) => a + b, 0)
  if (top !== s.denetim.bulgu_sayisi) hata('belge başına toplam bulgu sayısına eşit değil')
  if (c.filter(x => x.phase === 'Onarım').length !== 3) hata('3 belge onarıcısı bekleniyordu')
  if (s.onarim.some(o => o.durum === 'ONARILDI')) hata('kalan sorun bildiren onarıcı ONARILDI sayılmamalı')
  if (s.durum !== 'KALAN_SORUN_VAR') hata('durum KALAN_SORUN_VAR olmalı, gelen ' + s.durum)
  const sk = c.find(x => x.label === 'son_kapi')
  if (!sk || !sk.istem.includes('YENİDEN DENETİM') || !sk.istem.includes('"uygulanan"')) hata('son kapı uygulanan düzeltmeleri yeniden ölçmeli')
} })
await kos('belge-uretim-paneli', belgeArgs, { ad: 'olu_modul_ve_denetci', bulgulu: true, olu: /^modul:m2$|^denetim:gorsel$|^onarim:02$/, denetle: s => {
  if (!s.olculemeyen_adimlar.some(a => a.includes('modul:m2'))) hata('ölü modül ölçülemeyen olmalı')
  if (!s.denetim.yanitsiz_denetciler.includes('gorsel')) hata('gorsel yanıtsız olmalı')
  if (s.bulgular.some(b => b.denetci === 'gorsel')) hata('ölü denetçinin bulgusu olamaz')
  if (s.onarim.find(o => o.key === '02').durum !== 'ONARICI_YANITSIZ') hata('02 ONARICI_YANITSIZ olmalı')
  if (s.durum !== 'OLCULEMEYEN_VAR') hata('durum OLCULEMEYEN_VAR olmalı, gelen ' + s.durum)
} })
await kos('belge-uretim-paneli', { ...kopya(belgeArgs), birlestiriciler: [{ key: 'x', girdiler: ['yok'], prompt: 'p' }] }, { ad: 'yanlis_girdi', beklenenHata: "girdi 'yok'" })
await kos('belge-uretim-paneli', { ...kopya(belgeArgs), onarim_hedefleri: {} }, { ad: 'hedefsiz', beklenenHata: 'onarim_hedefleri boş' })
await kos('belge-uretim-paneli', { ...kopya(belgeArgs), son_kapi_prompt: undefined, birlestiriciler: [] }, { ad: 'son_kapisiz', denetle: s => { if (s.son !== null) hata('son kapı çalışmamalı'); if (s.durum !== 'TAMAM') hata('durum TAMAM olmalı, gelen ' + s.durum) } })

await kos('uret-denetle-onar', tekArgs, { ad: 'temiz', denetle: s => { if (s.durum !== 'TAMAM' && s.durum !== 'KALAN_SORUN_VAR') hata('durum: ' + s.durum); if (s.onarim) hata('bulgusuz onarım olmamalı') } })
await kos('uret-denetle-onar', tekArgs, { ad: 'bulgulu', bulgulu: true, denetle: s => { if (!s.onarim) hata('onarım çalışmalı'); if (s.bulgu_sayisi !== 9) hata('9 bulgu') } })
await kos('uret-denetle-onar', tekArgs, { ad: 'olu_lens', bulgulu: true, olu: /^denetci:surec$/, denetle: s => {
  if (s.lens_basina.surec !== 'YANITSIZ') hata('surec YANITSIZ olmalı')
  if (s.bulgular.some(b => b.lens === 'surec')) hata('indeks kayması: ölü merceğe bulgu yazıldı')
  if (s.durum !== 'OLCULEMEYEN_VAR') hata('durum OLCULEMEYEN_VAR olmalı, gelen ' + s.durum)
} })
await kos('uret-denetle-onar', tekArgs, { ad: 'olu_uretici', olu: /^uretici$/, denetle: (s, c) => { if (s.durum !== 'URETIM_YOK' || c.length !== 1) hata('URETIM_YOK ve tek çağrı beklenirdi') } })
await kos('uret-denetle-onar', { ...kopya(tekArgs), onarim_her_zaman: true }, { ad: 'her_zaman', denetle: s => { if (!s.onarim) hata('onarim_her_zaman ile onarıcı çalışmalı') } })
await kos('uret-denetle-onar', tekArgs, { ad: 'olu_onarici', bulgulu: true, olu: /^onarici$/, denetle: s => {
  if (s.durum !== 'ONARICI_YANITSIZ') hata('durum ONARICI_YANITSIZ olmalı, gelen ' + s.durum)
  if (!s.olculemeyen_adimlar.includes('onarici — ajan yanıt vermedi')) hata('yanıtsız onarıcı olculemeyen_adimlar içinde olmalı')
} })
await kos('uret-denetle-onar', { ...kopya(tekArgs), lensler: [] }, { ad: 'lenssiz', beklenenHata: 'lensler boş' })

console.log('TOPLAM HATA: ' + toplamHata)
process.exit(toplamHata ? 1 : 0)
