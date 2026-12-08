# SPDX-License-Identifier: MIT
"""KILAVUZ'da kart görünümlü şekiller (köprülü) — çizim parçası, paket düzeyinde (22.09.2026, v6).

Her kart: yuvarlatılmış dikdörtgen, dolgu rengi, başlık + alt yazı; tıklanınca ilgili sayfaya gider
(a:hlinkClick → çizim ilişkisi Target="#'Sayfa'!A1" TargetMode="External"). Makro yok.
Konum: twoCellAnchor — KILAVUZ sütun genişlikleri ve satır yükseklikleri bilindiği için piksel → hücre/ofset çevrilir.
"""
from __future__ import annotations

import re
from xml.sax.saxutils import escape

XDR = "http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
REL_DRAWING = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/drawing"
REL_HLINK = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink"
DRAWING_CT = "application/vnd.openxmlformats-officedocument.drawing+xml"
EMU = 9525                                   # 1 px

# (başlık, alt yazı, hedef sayfa, dolgu, yazı rengi)
CARDS = [
    ("VERİ GİRİŞİ", "Hakediş gir · hakediş no→tarih · reeskont", "VERİ GİRİŞİ", "2F5597", "FFFFFF"),
    ("TAŞINMAZ TAKİP", "Envanter · KT tarihi, KT bedeli, yapı bedeli", "TAŞINMAZ TAKİP", "FFC000", "262626"),
    ("YAPIM GİRİŞİ", "Yapım sözleşmeleri · yapım hakedişleri", "YAPIM GİRİŞİ", "C55A11", "FFFFFF"),
    ("TAŞINMAZ KARTI", "Bir taşınmazın tüm bilgisi tek ekranda", "TAŞINMAZ KARTI", "1F7A8C", "FFFFFF"),
    ("MAHSUPLAŞMA DETAY", "SONUÇ: faiz · mahsup · kalan alacak", "MAHSUPLAŞMA DETAY", "7F7F7F", "FFFFFF"),
    ("HAKEDİŞ TAKVİMİ", "Tüm hakedişler tarih sırasıyla", "HAKEDİŞ TAKVİMİ", "7F7F7F", "FFFFFF"),
    ("PROTOKOL ÖZETİ", "Sunum panosu (yazdır)", "PROTOKOL ÖZETİ", "548235", "FFFFFF"),
    ("PROTOKOL SUNUM ÖZETİ", "İkinci pano (harita + KPI)", "PROTOKOL SUNUM ÖZETİ", "548235", "FFFFFF"),
]
PER_ROW = 4
CARD_W, CARD_H, GAP_X, GAP_Y = 250, 88, 14, 14


def col_px(width_chars: float) -> int:
    return int(width_chars * 7 + 5)          # Calibri 11: 7 px/karakter + 5 px boşluk


def row_px(height_pt: float) -> int:
    return int(round(height_pt * 96 / 72))


def _anchor(px: int, sizes: list[int]) -> tuple[int, int]:
    """Piksel konumu → (0 tabanlı dizin, hücre içi ofset px)."""
    acc = 0
    for i, s in enumerate(sizes):
        if px < acc + s:
            return i, px - acc
        acc += s
    return len(sizes) - 1, px - (acc - sizes[-1])


def drawing_xml(widths: dict[str, float], heights: dict[int, float], first_row: int, cards=CARDS,
                x0: int = 18, default_h: float = 15.0):
    """(drawing.xml, drawing rels xml). first_row: kartların başladığı satır (1 tabanlı; o satırın üstü = y0)."""
    from openpyxl.utils import get_column_letter as L
    col_sizes = [col_px(widths.get(L(i + 1), 8.43)) for i in range(30)]
    row_sizes = [row_px(heights.get(r, default_h)) for r in range(1, 200)]
    y0 = sum(row_sizes[: first_row - 1])
    shapes, rels = [], []
    for k, (title, sub, target, fill, font) in enumerate(cards):
        x = x0 + (k % PER_ROW) * (CARD_W + GAP_X)
        y = y0 + (k // PER_ROW) * (CARD_H + GAP_Y)
        c0, cx = _anchor(x, col_sizes)
        r0, ry = _anchor(y, row_sizes)
        c1, cx1 = _anchor(x + CARD_W, col_sizes)
        r1, ry1 = _anchor(y + CARD_H, row_sizes)
        rid = f"rId{k + 1}"
        rels.append(f'<Relationship Id="{rid}" Type="{REL_HLINK}" Target="{escape("#" + chr(39) + target + chr(39) + "!A1", {chr(34): "&quot;"})}" TargetMode="External"/>')
        shapes.append(
            f'<xdr:twoCellAnchor editAs="oneCell">'
            f'<xdr:from><xdr:col>{c0}</xdr:col><xdr:colOff>{cx * EMU}</xdr:colOff><xdr:row>{r0}</xdr:row><xdr:rowOff>{ry * EMU}</xdr:rowOff></xdr:from>'
            f'<xdr:to><xdr:col>{c1}</xdr:col><xdr:colOff>{cx1 * EMU}</xdr:colOff><xdr:row>{r1}</xdr:row><xdr:rowOff>{ry1 * EMU}</xdr:rowOff></xdr:to>'
            f'<xdr:sp macro="" textlink=""><xdr:nvSpPr><xdr:cNvPr id="{k + 2}" name="Kart {k + 1}" descr="{escape(title, {chr(34): "&quot;"})}">'
            f'<a:hlinkClick xmlns:r="{R}" r:id="{rid}" tooltip="{escape(title + " sayfasına git", {chr(34): "&quot;"})}"/></xdr:cNvPr><xdr:cNvSpPr/></xdr:nvSpPr>'
            f'<xdr:spPr><a:xfrm><a:off x="{x * EMU}" y="{y * EMU}"/><a:ext cx="{CARD_W * EMU}" cy="{CARD_H * EMU}"/></a:xfrm>'
            f'<a:prstGeom prst="roundRect"><a:avLst><a:gd name="adj" fmla="val 12000"/></a:avLst></a:prstGeom>'
            f'<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill><a:ln><a:noFill/></a:ln>'
            f'<a:effectLst><a:outerShdw blurRad="38100" dist="25400" dir="5400000" algn="t" rotWithShape="0"><a:srgbClr val="000000"><a:alpha val="25000"/></a:srgbClr></a:outerShdw></a:effectLst></xdr:spPr>'
            f'<xdr:txBody><a:bodyPr wrap="square" lIns="120000" tIns="60000" rIns="120000" bIns="60000" anchor="ctr"><a:noAutofit/></a:bodyPr><a:lstStyle/>'
            f'<a:p><a:pPr algn="l"/><a:r><a:rPr lang="tr-TR" sz="1400" b="1"><a:solidFill><a:srgbClr val="{font}"/></a:solidFill><a:latin typeface="Calibri"/></a:rPr><a:t>{escape(title)}</a:t></a:r></a:p>'
            f'<a:p><a:pPr algn="l"/><a:r><a:rPr lang="tr-TR" sz="1000"><a:solidFill><a:srgbClr val="{font}"/></a:solidFill><a:latin typeface="Calibri"/></a:rPr><a:t>{escape(sub)}</a:t></a:r></a:p>'
            f'</xdr:txBody></xdr:sp><xdr:clientData/></xdr:twoCellAnchor>')
    dxml = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            f'<xdr:wsDr xmlns:xdr="{XDR}" xmlns:a="{A}">' + "".join(shapes) + "</xdr:wsDr>")
    rxml = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            f'<Relationships xmlns="{PKG_REL_NS}">' + "".join(rels) + "</Relationships>")
    return dxml, rxml


def rows_needed(n_cards: int = len(CARDS), default_h: float = 15.0) -> int:
    """Kart alanı için ayrılacak satır sayısı (varsayılan satır yüksekliğinde)."""
    rows = (n_cards + PER_ROW - 1) // PER_ROW
    return -(-(rows * (CARD_H + GAP_Y) + 6) // row_px(default_h))


def attach(sheet_part: str, sheet_xml: str, rels_xml: str | None, ct_xml: str, names: list[str], dxml: str, rxml: str):
    """Çizimi sayfaya bağlar. Döner: (sheet_xml, rels_xml, ct_xml, {yeni parça: bytes/str})."""
    n = max([int(m) for nm in names for m in re.findall(r"xl/drawings/drawing(\d+)\.xml", nm)] + [0]) + 1
    dpart = f"xl/drawings/drawing{n}.xml"
    rels_xml = rels_xml or f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="{PKG_REL_NS}"></Relationships>'
    rid_n = max([int(m) for m in re.findall(r'Id="rId(\d+)"', rels_xml)] + [0]) + 1
    rels_xml = rels_xml.replace("</Relationships>", f'<Relationship Id="rId{rid_n}" Type="{REL_DRAWING}" Target="../drawings/drawing{n}.xml"/></Relationships>', 1)
    ct_xml = ct_xml.replace("</Types>", f'<Override PartName="/{dpart}" ContentType="{DRAWING_CT}"/></Types>', 1)
    assert "<drawing " not in sheet_xml
    tag = f'<drawing r:id="rId{rid_n}"/>'
    # sıra: ... pageMargins → pageSetup → headerFooter → ... → drawing → legacyDrawing → tableParts → extLst
    for marker in ("<legacyDrawing", "<tableParts", "<extLst>", "</worksheet>"):
        if marker in sheet_xml:
            sheet_xml = sheet_xml.replace(marker, tag + marker, 1)
            break
    if 'xmlns:r=' not in sheet_xml[:400]:
        sheet_xml = sheet_xml.replace("<worksheet ", f'<worksheet xmlns:r="{R}" ', 1)
    return sheet_xml, rels_xml, ct_xml, {dpart: dxml, dpart.replace("drawings/", "drawings/_rels/") + ".rels": rxml}


def strip_parts(sheet_part: str, names: list[str], read) -> list[str]:
    """Yeniden kurulacak sayfanın çizim/ilişki parçalarını (ve çizim rels'ini) listeler — inject öncesi paketten atılır."""
    relp = sheet_part.replace("worksheets/", "worksheets/_rels/") + ".rels"
    if relp not in names:
        return []
    rel = read(relp)
    drop = [relp]
    for t in re.findall(r'Target="([^"]+)"', rel):
        part = "xl/" + t.replace("../", "")
        drop.append(part)
        drel = part.replace("drawings/", "drawings/_rels/") + ".rels"
        if drel in names:
            drop.append(drel)
    return drop
