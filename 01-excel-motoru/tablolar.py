# SPDX-License-Identifier: MIT
"""Excel Tablosu (ListObject) parçaları — paket düzeyinde (22.09.2026, v6).

Sabit kapasiteli tablo: başlık satırı + önceden açılmış boş satırlar; sayfa koruması ile birlikte çalışır (otomatik
genişleme gerekmez). Hesaplanan sütun (calculatedColumnFormula) YAZILMAZ — formüller hücrelerde zaten var; onarım riski sıfır.
Tablo sütun adları başlık hücresi metniyle birebir aynı olmalı (satır sonu &#10;), boş/yinelenen ad olamaz.
"""
from __future__ import annotations

import re
from xml.sax.saxutils import escape

TABLE_CT = "application/vnd.openxmlformats-officedocument.spreadsheetml.table+xml"
REL_TABLE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/table"
REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"


def _attr(s: str) -> str:
    return escape(s, {'"': "&quot;"}).replace("\r\n", "&#10;").replace("\n", "&#10;").replace("\r", "")


def table_xml(tid: int, name: str, ref: str, headers: list[str], style: str = "TableStyleLight1") -> str:
    assert all(h.strip() for h in headers), "boş tablo başlığı"
    assert len(set(headers)) == len(headers), "yinelenen tablo başlığı"
    assert re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name), name
    cols = "".join(f'<tableColumn id="{i + 1}" name="{_attr(h)}"/>' for i, h in enumerate(headers))
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            f'<table xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" id="{tid}" name="{name}" displayName="{name}" '
            f'ref="{ref}" totalsRowShown="0"><autoFilter ref="{ref}"/>'
            f'<tableColumns count="{len(headers)}">{cols}</tableColumns>'
            f'<tableStyleInfo name="{style}" showFirstColumn="0" showLastColumn="0" showRowStripes="0" showColumnStripes="0"/></table>')


def next_ids(names: list[str]) -> tuple[int, int]:
    """(bir sonraki tablo parça numarası, bir sonraki tablo id'si) — paketteki xl/tables/tableN.xml'lere göre."""
    nums = [int(m) for n in names for m in re.findall(r"xl/tables/table(\d+)\.xml", n)]
    k = max(nums, default=0) + 1
    return k, k


def _sheet_rels_name(sheet_part: str) -> str:
    return sheet_part.replace("worksheets/", "worksheets/_rels/") + ".rels"


def add_table(sheet_part: str, sheet_xml: str, rels_xml: str | None, ct_xml: str, part_no: int, tid: int,
              name: str, ref: str, headers: list[str], drop_autofilter: bool = True):
    """Sayfaya tablo bağlar. Döner: (sheet_xml, rels_xml, ct_xml, {tablo parça adı: xml})."""
    tpart = f"xl/tables/table{part_no}.xml"
    rels_xml = rels_xml or f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="{PKG_REL_NS}"></Relationships>'
    rid_n = max([int(m) for m in re.findall(r'Id="rId(\d+)"', rels_xml)] + [0]) + 1
    rels_xml = rels_xml.replace("</Relationships>",
                                f'<Relationship Id="rId{rid_n}" Type="{REL_TABLE}" Target="../tables/table{part_no}.xml"/></Relationships>', 1)
    if f'PartName="/{tpart}"' not in ct_xml:
        ct_xml = ct_xml.replace("</Types>", f'<Override PartName="/{tpart}" ContentType="{TABLE_CT}"/></Types>', 1)
    if drop_autofilter:
        sheet_xml = re.sub(r"<autoFilter\b[^>]*/>", "", sheet_xml, count=1)
    if "<tableParts" in sheet_xml:
        m = re.search(r'<tableParts count="(\d+)">', sheet_xml)
        sheet_xml = sheet_xml.replace(m.group(0), f'<tableParts count="{int(m.group(1)) + 1}">', 1)
        sheet_xml = sheet_xml.replace("</tableParts>", f'<tablePart r:id="rId{rid_n}"/></tableParts>', 1)
    else:
        tp = f'<tableParts count="1"><tablePart r:id="rId{rid_n}"/></tableParts>'
        if "<extLst>" in sheet_xml:
            sheet_xml = sheet_xml.replace("<extLst>", tp + "<extLst>", 1)
        else:
            sheet_xml = sheet_xml.replace("</worksheet>", tp + "</worksheet>", 1)
    if 'xmlns:r=' not in sheet_xml[:400]:
        sheet_xml = sheet_xml.replace("<worksheet ", f'<worksheet xmlns:r="{REL_NS}" ', 1)
    return sheet_xml, rels_xml, ct_xml, {tpart: table_xml(tid, name, ref, headers)}


def drop_filter_database(wb_xml: str, sheet_index: int) -> str:
    """Sayfa düzeyindeki _xlnm._FilterDatabase tanımlı adını kaldırır (tablonun kendi filtresi var)."""
    return re.sub(rf'<definedName name="_xlnm\._FilterDatabase" localSheetId="{sheet_index}"[^>]*>[^<]*</definedName>', "", wb_xml)
