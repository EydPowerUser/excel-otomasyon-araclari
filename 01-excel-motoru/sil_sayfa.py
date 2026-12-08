# SPDX-License-Identifier: MIT
"""Bir sayfayı paket (zip) düzeyinde siler — diğer parçalar bayt bayt korunur.

Kullanım: python sil_sayfa.py <kitap.xlsx> "<SAYFA ADI>"
- workbook.xml <sheet>, workbook.xml.rels ilişkisi, [Content_Types] kaydı, sayfa parçası + kendi .rels'i kaldırılır.
- Sayfaya YALNIZ onun üzerinden ulaşılan parçalar da gider: printerSettings, çizim (drawing) + rels, grafikler (chart)
  + rels + style/colors, chartUserShapes. Bu parçalardan birini başka bir rels dosyası da kullanıyorsa DURUR.
  Pivot tablo, yorum (comments/vml), OLE, tablo (table) parçası olan sayfa silinmez (DURUR).
- localSheetId: silinen sayfaya ait tanımlı adlar atılır, sonrakiler bir azaltılır; activeTab varsa düzeltilir.
- Diğer sayfalardaki, silinen sayfaya giden <hyperlink> öğeleri kaldırılır (hücre metni kalır).
- Sayfayı okuyan formül / grafik / şekil bağı varsa DURUR (önce onlar temizlenmeli).
- calcChain kaldırılır (Excel ilk açılışta yeniden kurar).
"""
from __future__ import annotations

import os
import re
import sys
import tempfile
import zipfile


# ---- Paket duzeyi yardimcilar (ozgunde baska bir proje modulunden aliniyordu; burada ayni govdeyle
#      dosyanin icine alindi, boylece arac tek basina calisir).
class B:
    @staticmethod
    def rewrite(path: str, changes: dict, drop: tuple = ()) -> None:
        with zipfile.ZipFile(path) as z:
            infos = [i for i in z.infolist() if i.filename not in drop]
            data = {i.filename: z.read(i.filename) for i in infos}
        data.update(changes)
        fd, tmp = tempfile.mkstemp(suffix=".xlsx", dir=os.path.dirname(os.path.abspath(path)))
        os.close(fd)
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as out:
            written = set()
            for i in infos:
                out.writestr(i, data[i.filename], compress_type=i.compress_type)
                written.add(i.filename)
            for n, b in changes.items():
                if n not in written:
                    out.writestr(n, b)
        os.replace(tmp, path)

    @staticmethod
    def drop_calc_chain(ct: str, rels: str) -> tuple:
        ct2 = re.sub(r'<Override PartName="/xl/calcChain\.xml"[^>]*/>', "", ct)
        rels2 = re.sub(r'<Relationship [^>]*Target="calcChain\.xml"[^>]*/>', "", rels)
        assert rels2 != rels, "calcChain ilişkisi bulunamadı"   # içerik türü kaydını çağıran zaten silmiş olabilir
        return ct2, rels2

    @staticmethod
    def name2part(wb: str, rels: str) -> dict:
        rid2t = dict(re.findall(r'Id="([^"]+)"[^>]*Target="([^"]+)"', rels))
        rid2t.update({b: a for a, b in re.findall(r'Target="([^"]+)"[^>]*Id="([^"]+)"', rels)})
        out = {}
        for n, r in re.findall(r'<sheet\b[^>]*name="([^"]+)"[^>]*r:id="([^"]+)"', wb):
            out[n.replace("&amp;", "&").replace("&quot;", '"')] = "xl/" + rid2t[r].lstrip("/").removeprefix("xl/")
        return out

ALLOWED = ("printerSettings/", "drawings/", "charts/")     # yalnız bu klasörlerdeki bağlı parçalar sayfayla birlikte silinir


def _resolve(base: str, tgt: str) -> str:
    d = base.rsplit("/", 1)[0].split("/")
    for seg in tgt.split("/"):
        if seg == "..":
            d.pop()
        else:
            d.append(seg)
    return "/".join(d)


def _rels_path(p: str) -> str:
    a, b = p.rsplit("/", 1)
    return f"{a}/_rels/{b}.rels"


def closure_of(part: str, data: dict) -> set[str]:
    """Sayfanın ilişki zinciriyle ulaştığı tüm parçalar (rels dosyaları dahil)."""
    out, todo = set(), [part]
    while todo:
        p = todo.pop()
        rp = _rels_path(p)
        if rp not in data:
            continue
        out.add(rp)
        for tgt in re.findall(r'Target="([^"]+)"', data[rp].decode("utf8")):
            q = _resolve(p, tgt)
            if q in data and q not in out and q != part:
                out.add(q)
                todo.append(q)
    return out


def main(path: str, name: str) -> None:
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        data = {n: z.read(n) for n in names}
    wb = data["xl/workbook.xml"].decode("utf8")
    rels = data["xl/_rels/workbook.xml.rels"].decode("utf8")
    ct = data["[Content_Types].xml"].decode("utf8")
    parts = B.name2part(wb, rels)
    assert name in parts, f"sayfa yok: {name}"
    part = parts[name]
    sheets = re.findall(r"<sheet\b[^>]*/>", wb)
    sheet_names = [re.search(r'name="([^"]+)"', s).group(1).replace("&amp;", "&") for s in sheets]
    idx = sheet_names.index(name)
    entry = sheets[idx]
    rid = re.search(r'r:id="(rId\d+)"', entry).group(1)
    q = re.escape(name)
    ref = re.compile(rf"(?:'{q}'|(?<![A-Za-zÇĞİÖŞÜçğıöşü0-9_ .-]){q})!")
    # --- sayfaya bağlı parçalar (yalnız bu sayfadan ulaşılanlar)
    closure = closure_of(part, data)
    for c in closure:
        if not c.endswith(".rels") and not any(f"xl/{a}" in c for a in ALLOWED):
            raise SystemExit(f"DUR: sayfaya bağlı beklenmeyen parça ({c}); bu araç pivot/yorum/OLE/tablo içeren sayfayı silmez")
    for n in names:
        if n.endswith(".rels") and n not in closure and n != _rels_path(part):
            base = n.replace("/_rels/", "/").removesuffix(".rels")
            for tgt in re.findall(r'Target="([^"]+)"', data[n].decode("utf8")):
                if _resolve(base, tgt) in closure:
                    raise SystemExit(f"DUR: {_resolve(base, tgt)} parçasını {n} de kullanıyor")
    # --- bu sayfayı okuyan formül / grafik / şekil bağı var mı? (silinecek grafikler hariç)
    for n in names:
        if n in closure or n == part:
            continue
        if n.startswith("xl/worksheets/sheet"):
            for f in re.findall(r"<f[^>]*>([^<]*)</f>", data[n].decode("utf8")):
                if ref.search(f.replace("&amp;", "&")):
                    raise SystemExit(f"DUR: {n} içinde '{name}' okuyan formül var: {f[:80]}")
        if n.startswith(("xl/charts/", "xl/drawings/")):
            x = data[n].decode("utf8")
            for f in re.findall(r"<c:f>([^<]*)</c:f>|textlink=\"([^\"]*)\"", x):
                if ref.search("".join(f).replace("&amp;", "&")):
                    raise SystemExit(f"DUR: {n} içinde '{name}' bağı var")
    # --- workbook.xml
    wb = wb.replace(entry, "", 1)
    dn_re = re.compile(r'<definedName [^>]*localSheetId="(\d+)"[^>]*>[^<]*</definedName>')

    def dn_fix(m):
        i = int(m.group(1))
        if i == idx:
            return ""
        if i > idx:
            return m.group(0).replace(f'localSheetId="{i}"', f'localSheetId="{i - 1}"', 1)
        return m.group(0)
    wb = dn_re.sub(dn_fix, wb)
    for m in re.finditer(r'<definedName [^>]*>([^<]*)</definedName>', wb):
        assert not ref.search(m.group(1)), f"tanımlı ad hâlâ sayfaya bakıyor: {m.group(0)[:80]}"
    am = re.search(r'activeTab="(\d+)"', wb)
    if am and int(am.group(1)) >= idx:
        wb = wb.replace(am.group(0), f'activeTab="{max(0, int(am.group(1)) - 1)}"', 1)
    # --- ilişkiler ve içerik türleri
    rels2 = re.sub(rf'<Relationship [^>]*Id="{rid}"[^>]*/>', "", rels)
    assert rels2 != rels
    drop = closure | {part, "xl/calcChain.xml"}
    ct2 = ct
    for d in sorted(drop):
        ct2 = re.sub(rf'<Override PartName="/{re.escape(d)}"[^>]*/>', "", ct2)
    assert f'PartName="/{part}"' not in ct2
    if "xl/calcChain.xml" in data:
        ct2, rels2 = B.drop_calc_chain(ct2, rels2)
    changes = {"xl/workbook.xml": wb.encode("utf8"), "xl/_rels/workbook.xml.rels": rels2.encode("utf8"),
               "[Content_Types].xml": ct2.encode("utf8")}
    # --- diğer sayfalardaki köprüler
    hl = re.compile(rf'<hyperlink [^>]*location="(?:\'{q}\'|{q})![^"]*"[^>]*/>')
    for n in names:
        if n.startswith("xl/worksheets/sheet") and n != part and not n.endswith(".rels"):
            x = data[n].decode("utf8")
            x2 = re.sub(r"<hyperlinks>\s*</hyperlinks>", "", hl.sub("", x))
            if x2 != x:
                changes[n] = x2.encode("utf8")
                print(f"  köprü kaldırıldı: {next((k for k, v in parts.items() if v == n), n)}")
    kept = tuple(d for d in drop if d in data)
    B.rewrite(path, changes, drop=kept)
    print(f"silindi: {name}  ({part}, sıra {idx + 1}); kaldırılan parçalar: {sorted(kept)}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
