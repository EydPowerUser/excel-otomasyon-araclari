// SPDX-License-Identifier: MIT
// WF_DENETLE — Workflow betiğinin (Tasarim/workflows/*.js) çalıştırılmadan önceki yapısal denetimi. GENEL.
//
//   node wf_denetle.mjs <betik.js | klasör> [...]     → her betik için TAMAM / HATA n (+ uyarılar); çıkış 1 = hata var
//
// Denetimler:
//   1. İlk İFADE "export const meta = {" (öncesinde yalnız boşluk ve yorum; yorum varsa UYARI — kalıpta yorum meta'dan sonra).
//   2. meta SAF LİTERAL: şablon dizgesi, yayma (...), çağrı, değişken yok; boş bağlamda değerlendirilebiliyor;
//      name (= dosya adı) ve description dizge, phases [{title, detail}] dolu.
//   3. Sözdizimi: gövde, çalışma ortamının yaptığı gibi async işleve sarılıp "node --check" ile ayrıştırılır
//      (ham .js dosyasına node --check uygulanamaz: üst düzey "return" ortamın sarmalayıcısında geçerlidir).
//   4. Yasaklı kullanım: Date.now(), Math.random(), argümansız new Date(), require(), import(), process., fs., TS tip açıklaması.
//   5. Fazlar: her phase('X') ve agent seçeneği phase: 'X' meta.phases içinde; her meta başlığı için bir phase('X') çağrısı;
//      phase() dizge olmayan argüman almıyor (başlıklar birebir eşleşmezse ilerleme kutuları dağılır).
//   6. meta'dan hemen sonra açıklama yorum bloğu (yoksa UYARI).
// Sarılmış modül WF_SINAMA_DIR (yoksa <sistem geçici>/wf_sinama) altına <ad>.mjs olarak yazılır; wf_calistir.mjs onu içe aktarır.
// İş akışı şablonları kütüphanesi (22.10.2026).
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import vm from 'node:vm'
import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'

export const SINAMA_DIR = process.env.WF_SINAMA_DIR || path.join(os.tmpdir(), 'wf_sinama')

function bastakiYorumlariAtla(s) {
  let i = 0
  for (;;) {
    while (i < s.length && /\s/.test(s[i])) i++
    if (s.startsWith('/*', i)) { const j = s.indexOf('*/', i + 2); if (j < 0) return { konum: s.length, yorum: true }; i = j + 2; continue }
    if (s.startsWith('//', i)) { const j = s.indexOf('\n', i); i = j < 0 ? s.length : j + 1; continue }
    return { konum: i, yorum: i > 0 && s.slice(0, i).trim().length > 0 }
  }
}

function metaSonu(s, bas) {
  let derinlik = 0, tirnak = null
  for (let i = bas; i < s.length; i++) {
    const c = s[i]
    if (tirnak) { if (c === '\\') { i++; continue } if (c === tirnak) tirnak = null; continue }
    if (c === "'" || c === '"' || c === '`') { tirnak = c; continue }
    if (c === '{') derinlik++
    if (c === '}') { derinlik--; if (derinlik === 0) return i }
  }
  return -1
}

/** Bir betiği denetler; sarılmış modülü SINAMA_DIR'e yazar. Dönüş: {ad, meta, hatalar, uyarilar, sarili, bayt}. */
export function denetle(dosya) {
  const ad = path.basename(dosya, '.js')
  const kaynak = fs.readFileSync(dosya, 'utf8').replace(/^﻿/, '')
  const hatalar = [], uyarilar = []

  // 1. İlk ifade.
  const { konum, yorum } = bastakiYorumlariAtla(kaynak)
  if (!kaynak.startsWith('export const meta = {', konum)) hatalar.push(`ilk ifade "export const meta = {" değil (konum ${konum})`)
  else if (yorum) uyarilar.push("meta'dan önce yorum var (geçerli; kalıpta açıklama yorumu meta'dan sonra durur)")
  const metaBas = kaynak.indexOf('{', kaynak.indexOf('export const meta = {', konum))

  // 2. Saf literal meta.
  const son = metaSonu(kaynak, metaBas)
  if (son < 0) { hatalar.push('meta nesnesinin kapanışı bulunamadı'); return { ad, meta: null, hatalar, uyarilar, sarili: null, bayt: Buffer.byteLength(kaynak) } }
  const metaMetin = kaynak.slice(metaBas, son + 1)
  const dizgesiz = metaMetin.replace(/'(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*"/g, '""')
  if (dizgesiz.includes('`')) hatalar.push('meta içinde şablon dizgesi var')
  if (dizgesiz.includes('...')) hatalar.push('meta içinde yayma (...) var')
  if (/[A-Za-z_$][\w$]*\s*\(/.test(dizgesiz)) hatalar.push('meta içinde çağrı var')
  const degisken = [...dizgesiz.matchAll(/:\s*([A-Za-z_$][\w$]*)/g)].map(m => m[1]).filter(v => !['true', 'false', 'null'].includes(v))
  if (degisken.length) hatalar.push('meta değerinde değişken: ' + degisken.join(', '))
  let meta = null
  try { meta = vm.runInNewContext('(' + metaMetin + ')', Object.create(null), { timeout: 1000 }) } catch (e) { hatalar.push('meta saf literal olarak değerlendirilemedi: ' + e.message) }
  if (meta) {
    for (const alan of ['name', 'description']) if (typeof meta[alan] !== 'string' || !meta[alan]) hatalar.push(`meta.${alan} eksik`)
    if (meta.name !== ad) hatalar.push(`meta.name (${meta.name}) dosya adıyla (${ad}) aynı değil`)
    if (!Array.isArray(meta.phases) || !meta.phases.length) hatalar.push('meta.phases yok')
    else meta.phases.forEach((p, i) => { if (!p || typeof p.title !== 'string' || !p.title) hatalar.push(`meta.phases[${i}].title eksik`) })
    if (meta.whenToUse !== undefined && typeof meta.whenToUse !== 'string') hatalar.push('meta.whenToUse dizge değil')
  }

  // 3. Gövdeyi sarıp node --check.
  const govde = kaynak.slice(son + 1)
  const sarili = 'export const meta = ' + metaMetin + '\n' +
    'export async function __govde(args, agent, parallel, pipeline, phase, log, budget, workflow) {\n' + govde + '\n}\n'
  fs.mkdirSync(SINAMA_DIR, { recursive: true })
  const gecici = path.join(SINAMA_DIR, ad + '.mjs')
  fs.writeFileSync(gecici, sarili, 'utf8')
  try { execFileSync(process.execPath, ['--check', gecici], { stdio: 'pipe' }) } catch (e) {
    hatalar.push('node --check: ' + String(e.stderr || e.message).split('\n').slice(0, 6).join(' | '))
  }

  // 4. Yasaklı küreseller (yorumlar dışında).
  const kod = govde.replace(/\/\*[\s\S]*?\*\//g, '').split('\n').filter(s => !s.trim().startsWith('//')).join('\n')
  for (const [desen, ad2] of [[/Date\.now\(/, 'Date.now()'], [/Math\.random\(/, 'Math.random()'], [/new Date\(\s*\)/, 'new Date()'],
    [/\brequire\(/, 'require()'], [/\bimport\s*\(/, 'import()'], [/\bprocess\./, 'process.'], [/\bfs\./, 'fs.'],
    [/:\s*(string|number|boolean)\s*[,)=]/, 'TypeScript tip açıklaması']]) {
    if (desen.test(kod)) hatalar.push('yasaklı kullanım: ' + ad2)
  }

  // 5. Faz başlıkları.
  const basliklar = meta && Array.isArray(meta.phases) ? meta.phases.map(p => p && p.title) : []
  const cagri = [...kod.matchAll(/\bphase\(\s*'([^']*)'\s*\)/g)].map(m => m[1])
  const secenek = [...kod.matchAll(/\bphase:\s*'([^']*)'/g)].map(m => m[1])
  const dinamik = [...kod.matchAll(/\bphase\(\s*[^'\s)]/g)].length
  if (dinamik) hatalar.push(`phase() çağrısında dizge olmayan argüman (${dinamik} yer)`)
  for (const b of new Set([...cagri, ...secenek])) if (!basliklar.includes(b)) hatalar.push(`'${b}' meta.phases içinde yok`)
  for (const b of basliklar) if (!cagri.includes(b)) hatalar.push(`meta başlığı '${b}' için phase('${b}') çağrısı yok`)

  // 6. Açıklama yorumu.
  const yorumKonum = kaynak.indexOf('/*', son)
  if (yorumKonum < 0 || yorumKonum > son + 10) uyarilar.push("meta'dan hemen sonra açıklama yorum bloğu yok")

  return { ad, meta, hatalar, uyarilar, sarili: gecici, bayt: Buffer.byteLength(kaynak, 'utf8'), cagri: cagri.length, secenek: secenek.length }
}

function dosyalar(argumanlar) {
  const liste = []
  for (const a of argumanlar) {
    if (fs.existsSync(a) && fs.statSync(a).isDirectory()) {
      for (const f of fs.readdirSync(a).sort()) if (f.endsWith('.js')) liste.push(path.join(a, f))
    } else liste.push(a)
  }
  return liste
}

const buDosya = path.resolve(fileURLToPath(import.meta.url)).toLowerCase()
if (process.argv[1] && path.resolve(process.argv[1]).toLowerCase() === buDosya) {
  const liste = dosyalar(process.argv.slice(2))
  if (!liste.length) { console.log('kullanım: node wf_denetle.mjs <betik.js | klasör> [...]'); process.exit(2) }
  let toplamHata = 0, toplamUyari = 0
  for (const d of liste) {
    const r = denetle(d)
    const fazlar = r.meta && Array.isArray(r.meta.phases) ? r.meta.phases.map(p => p && p.title).join(' | ') : '-'
    console.log(`${r.ad}: ${r.hatalar.length ? 'HATA ' + r.hatalar.length : 'TAMAM'}${r.uyarilar.length ? ' (uyarı ' + r.uyarilar.length + ')' : ''} · ${r.bayt} bayt · fazlar: ${fazlar} · phase() ${r.cagri ?? 0}, phase: ${r.secenek ?? 0}`)
    for (const h of r.hatalar) console.log('   - HATA: ' + h)
    for (const u of r.uyarilar) console.log('   - uyarı: ' + u)
    toplamHata += r.hatalar.length
    toplamUyari += r.uyarilar.length
  }
  console.log(`TOPLAM HATA: ${toplamHata} · uyarı ${toplamUyari} · sarılmış modüller: ${SINAMA_DIR}`)
  process.exit(toplamHata ? 1 : 0)
}
