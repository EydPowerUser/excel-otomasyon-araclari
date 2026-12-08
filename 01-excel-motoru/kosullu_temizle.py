# SPDX-License-Identifier: MIT
# -*- coding: utf-8 -*-
"""#REF! iceren OLU kosullu bicim kurallarini paket duzeyinde siler.

    python kosullu_temizle.py <kitap.xlsx> [--uygula]

--uygula verilmezse yalnizca LISTELER. Verilirse once <kitap>.bak yedegi alinir (varsa uzerine
YAZILMAZ), sonra kural silinir ve calcChain.xml kaldirilir (sayfa XML'i degistigi icin - Excel
acilista yeniden kurar).

Neden: silinmis bir sutuna bakan kural (`AND(#REF!<>"",B$4="")`) hicbir zaman dogru calismaz;
hucrede hata gostermez ama Kosullu Bicimlendirme yoneticisi acilinca "gecersiz basvuru" verir.
Kurumun formullu envanterinde 5 tane bulunmustu (25.09.2026 denetimi).
"""
import io, os, re, shutil, sys, zipfile


def bul(z):
    wbx = z.read("xl/workbook.xml").decode("utf-8")
    rels = dict(re.findall(r'Id="([^"]+)"[^>]*Target="([^"]+)"', z.read("xl/_rels/workbook.xml.rels").decode()))
    out = []
    for ad, rid in re.findall(r'<sheet name="([^"]+)"[^>]*r:id="([^"]+)"', wbx):
        parca = "xl/" + rels.get(rid, "").replace("/xl/", "")
        try:
            x = z.read(parca).decode("utf-8")
        except KeyError:
            continue
        for m in re.finditer(r'<conditionalFormatting sqref="([^"]+)">(.*?)</conditionalFormatting>', x, re.S):
            for r in re.finditer(r"<cfRule\b[^>]*>.*?</cfRule>", m.group(2), re.S):
                if "#REF!" in r.group(0):
                    f = re.search(r"<formula>(.*?)</formula>", r.group(0), re.S)
                    out.append((ad, parca, m.group(1), r.group(0), f.group(1) if f else ""))
    return out


def temizle(x):
    """Sayfa XML'inden #REF! iceren cfRule'lari, bos kalan conditionalFormatting bloklarini atar."""
    n = 0
    def cf_blok(m):
        nonlocal n
        ic = m.group(2)
        ic2, k = re.subn(r"<cfRule\b[^>]*>(?:(?!</cfRule>).)*#REF!(?:(?!</cfRule>).)*</cfRule>", "", ic, flags=re.S)
        n += k
        if not re.search(r"<cfRule\b", ic2):
            return ""                                    # kural kalmadi, blogu at
        return f'<conditionalFormatting sqref="{m.group(1)}">{ic2}</conditionalFormatting>'
    x2 = re.sub(r'<conditionalFormatting sqref="([^"]+)">(.*?)</conditionalFormatting>', cf_blok, x, flags=re.S)
    return x2, n


def main():
    if len(sys.argv) < 2:
        print(__doc__); return 2
    kitap = sys.argv[1]; uygula = "--uygula" in sys.argv
    with zipfile.ZipFile(kitap) as z:      # kapatilmazsa Windows'ta dosya kilitli kalir (os.replace duser)
        bulunan = bul(z)
    print(f"{os.path.basename(kitap)}: #REF! iceren kural {len(bulunan)}")
    for ad, parca, sq, _, f in bulunan:
        print(f"   {ad:28} {sq:14} {f[:70]}")
    if not uygula or not bulunan:
        if bulunan: print("silmek icin: --uygula")
        return 0
    yedek = kitap + ".bak"
    if not os.path.exists(yedek):
        shutil.copy2(kitap, yedek); print("yedek:", yedek)
    hedef = {p for _, p, _, _, _ in bulunan}
    gecici = kitap + ".tmp"
    toplam = 0
    with zipfile.ZipFile(kitap) as zin, zipfile.ZipFile(gecici, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            veri = zin.read(item.filename)
            if item.filename in hedef:
                x, n = temizle(veri.decode("utf-8")); toplam += n; veri = x.encode("utf-8")
            elif item.filename == "xl/calcChain.xml":
                continue
            elif item.filename == "[Content_Types].xml":
                veri = re.sub(r'<Override[^>]*calcChain[^>]*/>', "", veri.decode("utf-8")).encode("utf-8")
            elif item.filename == "xl/_rels/workbook.xml.rels":
                veri = re.sub(r'<Relationship[^>]*calcChain[^>]*/>', "", veri.decode("utf-8")).encode("utf-8")
            zout.writestr(item, veri)
    os.replace(gecici, kitap)
    print(f"silinen kural: {toplam}  (calcChain kaldirildi, Excel acilista kurar)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
