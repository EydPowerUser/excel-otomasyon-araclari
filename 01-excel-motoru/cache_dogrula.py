# SPDX-License-Identifier: MIT
"""Kitaptaki önbellek <v> değerlerini Excel'in hesapladığı değerlerle (xlcalc JSON) hücre hücre karşılaştırır."""
import json
import re
import sys
import io
import zipfile
from xml.sax.saxutils import unescape

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
book, calc, names = sys.argv[1], sys.argv[2], sys.argv[3].split(";")
j = json.load(open(calc, encoding="utf-8-sig"))["sheets"]
z = zipfile.ZipFile(book)
wb = z.read("xl/workbook.xml").decode()
rels = z.read("xl/_rels/workbook.xml.rels").decode()
rid2t = dict(re.findall(r'Id="([^"]+)"[^>]*Target="([^"]+)"', rels))
n2p = {n: "xl/" + rid2t[r] for n, r in re.findall(r'<sheet\b[^>]*name="([^"]+)"[^>]*r:id="([^"]+)"', wb)}
tot_bad = 0
for name in names:
    x = z.read(n2p[name]).decode()
    cells = {m.group(1): m.group(0) for m in re.finditer(r'<c r="([A-Z]+\d+)"[^>]*?(?:/>|>(?:(?!</c>).)*?</c>)', x, re.S)}
    bad = []
    for ref, exp in j[name].items():
        c = cells.get(ref, "")
        v = re.search(r"<v>(.*?)</v>", c, re.S)
        got = unescape(v.group(1)) if v else ""
        if isinstance(exp, bool):
            ok = got == str(int(exp)) and 't="b"' in c
        elif isinstance(exp, (int, float)):
            ok = got != "" and abs(float(got) - float(exp)) <= 1e-6 * max(1.0, abs(float(exp)))
        else:
            ok = got == ("" if exp is None else str(exp))
        if not ok:
            bad.append((ref, got, exp))
    tot_bad += len(bad)
    print(f"{name}: {len(j[name])} formül hücresi, uyuşmayan önbellek {len(bad)}", bad[:5])
print("TOPLAM uyuşmayan:", tot_bad)
sys.exit(1 if tot_bad else 0)
