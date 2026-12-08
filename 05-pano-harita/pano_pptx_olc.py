# SPDX-License-Identifier: MIT
# -*- coding: utf-8 -*-
"""PANO SUNUMU OLCUMU (01.10.2026) - uretilen .pptx'in panoyu GERCEKTEN tasidigini kanitlar.

30.09.2026 ciktisinda slaytlarda pano yoktu: govdede, serit armasiyla AYNI resme bagli 542x661 punto
bir logo resmi vardi (sebep: Shapes.Range(<ad dizisi>) mukerrer sekil adiyla cagriliyor, hata yutuluyor,
panoda kalan arma yapistiriliyordu). Gozle bakmak bunu yakalamaz; bu arac paket duzeyinde olcer.

Olcutler (her icerik slayti icin):
  1. GOVDE VAR     - serit/yer tutucu disinda bir govde nesnesi (grup ya da buyuk resim)
  2. GOVDE PANO    - gruptaysa alt sekil sayisi >= 20; resimse serit logolarindan FARKLI bir medya
  3. SIGIYOR       - govde slayt sinirlari icinde (tasma yok)
Kullanim: python pano_pptx_olc.py "<yol.pptx>"   (hata yoksa "hata: 0" yazar, cikis kodu 0)
"""
import re, sys, zipfile, collections

EMU = 12700.0  # punto


def oku(z, ad):
    return z.read(ad).decode("utf-8", errors="replace")


def nesneler(x):
    """Slaytin UST DUZEY nesneleri: (tur, ad, sol, ust, en, boy, alt_sekil_sayisi, medya_id)."""
    g = re.search(r"<p:spTree>(.*)</p:spTree>", x, re.S)
    if not g:
        return []
    govde, out, i = g.group(1), [], 0
    # ust duzey cocuk etiketlerini sirayla gez (ic ice gruplari atla)
    for m in re.finditer(r"<p:(sp|pic|grpSp|graphicFrame)>", govde):
        if m.start() < i:
            continue
        tur = m.group(1)
        kapanis = f"</p:{tur}>"
        derinlik, j = 1, m.end()
        while derinlik > 0:
            a = govde.find(f"<p:{tur}>", j)
            b = govde.find(kapanis, j)
            if b < 0:
                break
            if 0 <= a < b:
                derinlik, j = derinlik + 1, a + len(tur) + 4
            else:
                derinlik, j = derinlik - 1, b + len(kapanis)
        blok, i = govde[m.start():j], j
        ad = (re.search(r'name="([^"]*)"', blok) or [None, ""])[1]
        off = re.search(r'<a:off x="(-?\d+)" y="(-?\d+)"/><a:ext cx="(\d+)" cy="(\d+)"', blok)
        kon = [int(v) / EMU for v in off.groups()] if off else [0, 0, 0, 0]
        alt = len(re.findall(r"<p:(?:sp|pic|graphicFrame)>", blok)) if tur == "grpSp" else 0
        med = (re.search(r'r:embed="(rId\d+)"', blok) or [None, ""])[1]
        out.append((tur, ad, kon[0], kon[1], kon[2], kon[3], alt, med))
    return out


def main():
    yol = sys.argv[1]
    z = zipfile.ZipFile(yol)
    pr = oku(z, "ppt/presentation.xml")
    sz = re.search(r'sldSz cx="(\d+)" cy="(\d+)"', pr)
    slEn, slBoy = int(sz.group(1)) / EMU, int(sz.group(2)) / EMU
    sl = sorted(n for n in z.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n))
    print(f"dosya : {yol}")
    print(f"slayt : {len(sl)}   olcu: {slEn:.1f} x {slBoy:.1f} punto")
    hata = []
    icerik = 0
    for n in sorted(sl, key=lambda s: int(re.search(r"(\d+)", s).group(1))):
        x = oku(z, n)
        ad = n.split("/")[-1]
        ns = nesneler(x)
        # Icerik slayti YAPIYA gore taninir, baslik metnine gore degil: govde nesnesi (grup ya da
        # buyuk resim) varsa icerik slaytidir. Boylece baslik dili degisince (ya da yeni bir pano
        # eklenince) olcum sessizce kor kalmaz - 01.10.2026'da harita slayti bu yuzden eklendi.
        logolar = {t[7] for t in ns if t[0] == "pic" and t[5] < slBoy * 0.2}
        gov = [t for t in ns if (t[0] == "grpSp") or (t[0] == "pic" and t[5] >= slBoy * 0.2)]
        if not gov:
            print(f"  {ad:12s} (icerik slayti degil, {len(ns)} nesne) - atlandi")
            continue
        icerik += 1
        yazilar = [t for t in re.findall(r"<a:t>([^<]*)</a:t>", x) if len(t.strip()) >= 4]
        bas = max(yazilar, key=len)[:40] if yazilar else "(basliksiz)"
        print(f"  {ad:12s} '{bas}'  nesne={len(ns)} serit_logo={len(logolar)} govde={len(gov)}")
        for t in gov:
            tur, gad, sol, ust, en, boy, alt, med = t
            tasma = []
            if sol < -1 or ust < -1:
                tasma.append(f"sol/ust ({sol:.0f},{ust:.0f})")
            if sol + en > slEn + 1:
                tasma.append(f"sag {sol + en:.0f} > {slEn:.0f}")
            if ust + boy > slBoy + 1:
                tasma.append(f"alt {ust + boy:.0f} > {slBoy:.0f}")
            etiket = f"alt_sekil={alt}" if tur == "grpSp" else f"medya={med}"
            print(f"      govde: {tur:11s} '{gad[:22]:22s}' {en:6.1f} x {boy:6.1f} pt  {etiket}")
            if tur == "grpSp":
                if alt < 20:
                    hata.append(f"{ad}: govde grubunda yalniz {alt} alt sekil var (pano degil)")
            elif med in logolar:
                hata.append(f"{ad}: govde, serit armasiyla AYNI medyayi ({med}) kullaniyor - pano degil")
            if tasma:
                hata.append(f"{ad}: govde slayttan TASIYOR - " + ", ".join(tasma))
    if icerik == 0:
        hata.append("icerik (pano) slayti hic yok")
    print(f"\nicerik slayti: {icerik}")
    for h in hata:
        print("  !! " + h)
    print(f"hata: {len(hata)}")
    sys.exit(1 if hata else 0)


if __name__ == "__main__":
    main()
