# SPDX-License-Identifier: MIT
"""İl sınırlarından çevrimdışı çalışan bir Türkiye haritası (DrawingML şekilleri) üretir.

Excel'in yerleşik harita grafiği (regionMap/chartEx) il adlarını Bing coğrafya
servisine çözdürür; internet ya da "Coğrafya" veri türleri kapalıysa harita boş
çıkar. Bu modül aynı görüntüyü hiçbir dış servise ihtiyaç duymadan üretir:
her il, GeoJSON sınırlarından türetilmiş bir `custGeom` şeklidir ve durumuna
göre boyanır. Sonuç, çizim (drawing) parçasına eklenebilen tek bir anchor
bloğudur.

Kullanım:
    xml = build_map_anchor(geojson, {"ANKARA": "SATILDI", ...},
                           {"SATILDI": "41678A"}, title="ENVANTER HARİTASI")
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Iterable, Optional
from xml.sax.saxutils import escape

EMU_PER_PT = 12700

# Türkçe büyük harf: i -> İ, ı -> I (varsayılan upper() bunu yanlış yapar)
_TR_UP = str.maketrans("iı", "İI")

# Veride ve GeoJSON'da farklı yazılan il adları
_ALIAS = {
    "AFYONKARAHİSAR": "AFYON",
    "İÇEL": "MERSİN",
    "HAKKARI": "HAKKARİ",
    "K.MARAŞ": "KAHRAMANMARAŞ",
    "KMARAŞ": "KAHRAMANMARAŞ",
    "URFA": "ŞANLIURFA",
    "MARAŞ": "KAHRAMANMARAŞ",
}


def tr_upper(s: str) -> str:
    return str(s).translate(_TR_UP).upper().strip()


def norm_il(s: str) -> str:
    u = tr_upper(s)
    return _ALIAS.get(u, u)


def _rings(geom: dict) -> list[list[tuple[float, float]]]:
    if geom["type"] == "Polygon":
        return [[(x, y) for x, y in r] for r in geom["coordinates"]]
    return [[(x, y) for x, y in r] for poly in geom["coordinates"] for r in poly]


def load_provinces(geojson_path: str | Path) -> dict[str, list[list[tuple[float, float]]]]:
    d = json.loads(Path(geojson_path).read_text(encoding="utf8"))
    out: dict[str, list[list[tuple[float, float]]]] = {}
    for f in d["features"]:
        name = norm_il(f["properties"].get("name", ""))
        if name:
            out[name] = _rings(f["geometry"])
    return out


def _simplify(ring: list[tuple[float, float]], tol: float) -> list[tuple[float, float]]:
    """Douglas-Peucker: şekil bütünlüğünü bozmadan nokta sayısını düşürür."""
    if len(ring) < 4 or tol <= 0:
        return ring
    keep = [False] * len(ring)
    keep[0] = keep[-1] = True
    stack = [(0, len(ring) - 1)]
    while stack:
        a, b = stack.pop()
        if b <= a + 1:
            continue
        (x1, y1), (x2, y2) = ring[a], ring[b]
        dx, dy = x2 - x1, y2 - y1
        den = math.hypot(dx, dy)
        best, bi = -1.0, -1
        for i in range(a + 1, b):
            x0, y0 = ring[i]
            d = (abs(dy * x0 - dx * y0 + x2 * y1 - y2 * x1) / den) if den else math.hypot(x0 - x1, y0 - y1)
            if d > best:
                best, bi = d, i
        if best > tol:
            keep[bi] = True
            stack += [(a, bi), (bi, b)]
    return [p for p, k in zip(ring, keep) if k]


class _Proj:
    """Eşit aralıklı silindirik izdüşüm; enlem düzeltmesiyle en-boy oranı korunur."""

    def __init__(self, rings: Iterable[list[tuple[float, float]]],
                 box_w: int, box_h: int, pad: int = 0):
        pts = [p for r in rings for p in r]     # üretici iki kez gezilemez
        if not pts:
            raise ValueError("izdüşüm için koordinat yok")
        xs = [x for x, _ in pts]
        ys = [y for _, y in pts]
        self.lon0, self.lon1 = min(xs), max(xs)
        self.lat0, self.lat1 = min(ys), max(ys)
        self.k = math.cos(math.radians((self.lat0 + self.lat1) / 2))
        w = (self.lon1 - self.lon0) * self.k
        h = self.lat1 - self.lat0
        aw, ah = box_w - 2 * pad, box_h - 2 * pad
        self.s = min(aw / w, ah / h)
        self.ox = pad + (aw - w * self.s) / 2
        self.oy = pad + (ah - h * self.s) / 2

    def __call__(self, lon: float, lat: float) -> tuple[int, int]:
        x = self.ox + (lon - self.lon0) * self.k * self.s
        y = self.oy + (self.lat1 - lat) * self.s
        return int(round(x)), int(round(y))


def _ring_area(r: list[tuple[int, int]]) -> float:
    s = 0.0
    for i in range(len(r)):
        x1, y1 = r[i]
        x2, y2 = r[(i + 1) % len(r)]
        s += x1 * y2 - x2 * y1
    return abs(s) / 2


def _inside(r: list[tuple[int, int]], px: float, py: float) -> bool:
    """Tek-çift (ray casting) kuralıyla nokta halkanın içinde mi?"""
    ins = False
    n = len(r)
    for i in range(n):
        x1, y1 = r[i]
        x2, y2 = r[(i + 1) % n]
        if (y1 > py) != (y2 > py):
            xi = x1 + (py - y1) * (x2 - x1) / (y2 - y1)
            if px < xi:
                ins = not ins
    return ins


def _edge_dist(r: list[tuple[int, int]], px: float, py: float) -> float:
    """Noktanın halkanın kenarlarına en kısa uzaklığı."""
    best = float("inf")
    n = len(r)
    for i in range(n):
        x1, y1 = r[i]
        x2, y2 = r[(i + 1) % n]
        dx, dy = x2 - x1, y2 - y1
        L2 = dx * dx + dy * dy
        t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / L2))
        d = math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))
        if d < best:
            best = d
    return best


def _span(r: list[tuple[int, int]], px: float, py: float, horizontal: bool) -> float:
    """(px,py) noktasını içeren, şekil içinde kalan yatay/dikey aralığın uzunluğu."""
    cuts = []
    n = len(r)
    for i in range(n):
        x1, y1 = r[i]
        x2, y2 = r[(i + 1) % n]
        if horizontal:
            if (y1 > py) != (y2 > py):
                cuts.append(x1 + (py - y1) * (x2 - x1) / (y2 - y1))
        elif (x1 > px) != (x2 > px):
            cuts.append(y1 + (px - x1) * (y2 - y1) / (x2 - x1))
    cuts.sort()
    v = px if horizontal else py
    for a, b in zip(cuts[0::2], cuts[1::2]):
        if a <= v <= b:
            return b - a
    return 0.0


def _label_spot(ring: list[tuple[int, int]]) -> tuple[float, float, float, float]:
    """Sınıra en uzak iç noktayı (etiket merkezi) ve orada kalan genişlik/yüksekliği verir."""
    xs = [p[0] for p in ring]
    ys = [p[1] for p in ring]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    best = (-1.0, (x0 + x1) / 2, (y0 + y1) / 2)
    step_x, step_y = (x1 - x0) / 14, (y1 - y0) / 14
    for gx in range(1, 14):
        for gy in range(1, 14):
            px, py = x0 + gx * step_x, y0 + gy * step_y
            if not _inside(ring, px, py):
                continue
            d = _edge_dist(ring, px, py)
            if d > best[0]:
                best = (d, px, py)
    # en iyi noktanın çevresinde iki kez inceleyerek daha ortaya çek
    for _ in range(2):
        step_x, step_y = step_x / 3, step_y / 3
        cx, cy = best[1], best[2]
        for gx in (-1, 0, 1):
            for gy in (-1, 0, 1):
                px, py = cx + gx * step_x, cy + gy * step_y
                if not _inside(ring, px, py):
                    continue
                d = _edge_dist(ring, px, py)
                if d > best[0]:
                    best = (d, px, py)
    _, px, py = best
    return px, py, _span(ring, px, py, True), _span(ring, px, py, False)


def _ink(fill: str) -> str:
    """Dolgu koyuysa beyaz, açıksa koyu gri yazı."""
    r, g, b = int(fill[0:2], 16), int(fill[2:4], 16), int(fill[4:6], 16)
    return "FFFFFF" if (0.299 * r + 0.587 * g + 0.114 * b) < 150 else "1F1F1F"


def _sp(sid: int, name: str, x: int, y: int, w: int, h: int,
        paths: str, fill: str, line: str, line_w: int) -> str:
    return (
        f'<xdr:sp macro="" textlink="">'
        f'<xdr:nvSpPr><xdr:cNvPr id="{sid}" name="{escape(name)}"/>'
        f'<xdr:cNvSpPr/></xdr:nvSpPr>'
        f'<xdr:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{max(w, 1)}" cy="{max(h, 1)}"/></a:xfrm>'
        f'<a:custGeom><a:avLst/><a:gdLst/><a:ahLst/><a:cxnLst/>'
        f'<a:rect l="0" t="0" r="{max(w, 1)}" b="{max(h, 1)}"/>'
        f'<a:pathLst>{paths}</a:pathLst></a:custGeom>'
        f'<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill>'
        f'<a:ln w="{line_w}"><a:solidFill><a:srgbClr val="{line}"/></a:solidFill></a:ln>'
        f'</xdr:spPr>'
        f'<xdr:txBody><a:bodyPr/><a:lstStyle/><a:p><a:endParaRPr lang="tr-TR"/></a:p></xdr:txBody>'
        f'</xdr:sp>')


def _text(sid: int, name: str, x: int, y: int, w: int, h: int, text: str,
          size: int, bold: bool, color: str, align: str = "ctr",
          wrap: str = "square") -> str:
    return (
        f'<xdr:sp macro="" textlink="">'
        f'<xdr:nvSpPr><xdr:cNvPr id="{sid}" name="{escape(name)}"/>'
        f'<xdr:cNvSpPr txBox="1"/></xdr:nvSpPr>'
        f'<xdr:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{w}" cy="{h}"/></a:xfrm>'
        f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></xdr:spPr>'
        f'<xdr:txBody><a:bodyPr wrap="{wrap}" lIns="0" tIns="0" rIns="0" bIns="0" anchor="ctr"/>'
        f'<a:lstStyle/><a:p><a:pPr algn="{align}"/>'
        f'<a:r><a:rPr lang="tr-TR" sz="{size}" b="{1 if bold else 0}">'
        f'<a:solidFill><a:srgbClr val="{color}"/></a:solidFill>'
        f'<a:latin typeface="Calibri"/></a:rPr><a:t>{escape(text)}</a:t></a:r>'
        f'</a:p></xdr:txBody></xdr:sp>')


def build_map_anchor(
    geojson_path: str | Path,
    province_status: dict[str, str],
    status_colors: dict[str, str],
    *,
    title: str,
    anchor_col: int,
    anchor_row: int,
    col_off: int = 0,
    row_off: int = 0,
    width_pt: float = 893,
    height_pt: Optional[float] = None,
    default_color: str = "D9D9D9",
    default_label: str = "Kapsam dışı / kayıt yok",
    shape_id_start: int = 6000,
    tolerance: float = 0.004,
    group_name: str = "Türkiye Envanter Haritası",
    labels: bool = True,
    label_max_pt: float = 10.0,
    label_min_pt: float = 4.0,
) -> str:
    """Haritayı tek bir oneCellAnchor bloğu olarak döndürür (drawing'e eklenmeye hazır)."""
    prov = load_provinces(geojson_path)
    status = {norm_il(k): v for k, v in province_status.items()}
    unknown = sorted(set(status) - set(prov))
    if unknown:
        raise ValueError(f"GeoJSON'da bulunamayan il(ler): {unknown}")

    n_leg = len(status_colors) + 1
    leg_cols = 3 if n_leg > 4 else n_leg
    leg_rows = (n_leg + leg_cols - 1) // leg_cols
    title_h = int(54 * EMU_PER_PT)
    legend_h = int((34 * leg_rows + 16) * EMU_PER_PT)
    W = int(width_pt * EMU_PER_PT)
    # yükseklik verilmediyse haritanın doğal en-boy oranına göre hesapla (boşluk kalmasın)
    if height_pt is None:
        map_h = int(W / 2.37)
        H = map_h + title_h + legend_h
    else:
        H = int(height_pt * EMU_PER_PT)
        map_h = H - title_h - legend_h

    simplified = {il: [_simplify(r, tolerance) for r in rings] for il, rings in prov.items()}
    simplified = {il: [r for r in rings if len(r) >= 3] for il, rings in simplified.items()}
    proj = _Proj((r for rings in simplified.values() for r in rings), W, map_h,
                 pad=int(6 * EMU_PER_PT))

    parts: list[str] = []
    etiketler: list[tuple[str, str, list[tuple[int, int]]]] = []   # (il, dolgu, en büyük halka)
    sid = shape_id_start
    parts.append(_text(sid, "Harita Başlık", 0, 0, W, title_h, title, 2000, True, "404040"))
    sid += 1

    for il in sorted(simplified):
        rings = simplified[il]
        pts = [[proj(lon, lat) for lon, lat in r] for r in rings]
        pts = [r for r in pts if len(r) >= 3]
        if not pts:
            continue
        xs = [x for r in pts for x, _ in r]
        ys = [y for r in pts for _, y in r]
        x0, y0 = min(xs), min(ys)
        w, h = max(xs) - x0, max(ys) - y0
        paths = []
        for r in pts:
            seg = f'<a:moveTo><a:pt x="{r[0][0] - x0}" y="{r[0][1] - y0}"/></a:moveTo>'
            seg += "".join(f'<a:lnTo><a:pt x="{px - x0}" y="{py - y0}"/></a:lnTo>' for px, py in r[1:])
            paths.append(f'<a:path w="{max(w, 1)}" h="{max(h, 1)}">{seg}<a:close/></a:path>')
        durum = status.get(il)
        fill = status_colors.get(durum, default_color) if durum else default_color
        parts.append(_sp(sid, il, x0, y0 + title_h, w, h, "".join(paths),
                         fill, "FFFFFF", 6350))
        sid += 1
        if labels:
            etiketler.append((il, fill, max(pts, key=_ring_area)))

    # il adları — sınıra en uzak iç noktaya, o noktadaki genişliğe sığacak puntoyla
    atlanan: list[str] = []
    for il, fill, ring in etiketler:
        cx, cy, span_w, span_h = _label_spot(ring)
        if span_w <= 0:
            continue
        # Calibri kalın: karakter genişliği ≈ 0.60 × punto
        pt = min(label_max_pt,
                 (span_w / EMU_PER_PT) * 0.92 / (0.60 * max(len(il), 1)),
                 (span_h / EMU_PER_PT) * 0.80)
        if pt < label_min_pt:
            atlanan.append(il)   # sığmıyorsa hiç yazma (taşmaktansa boş kalsın)
            continue
        sz = int(round(pt * 100 / 50) * 50)
        # kutu metin genişliğinde olsun ve harita çerçevesini aşmasın (kenar iller kırpılmasın)
        box_w = int(0.60 * (sz / 100) * len(il) * 1.12 * EMU_PER_PT)
        box_h = int(pt * 1.4 * EMU_PER_PT)
        bx = min(max(int(cx - box_w / 2), 0), max(W - box_w, 0))
        parts.append(_text(sid, f"ad_{il}", bx, int(cy - box_h / 2) + title_h,
                           box_w, box_h, il, sz, True, _ink(fill), wrap="none"))
        sid += 1
    if atlanan:
        print(f"   harita: sığmadığı için adı yazılmayan il ({len(atlanan)}): {', '.join(atlanan)}")

    # açıklama (legend)
    ly = H - legend_h + int(8 * EMU_PER_PT)
    box = int(22 * EMU_PER_PT)
    col_w = W // leg_cols
    items = list(status_colors.items()) + [(default_label, default_color)]
    for i, (lab, col) in enumerate(items):
        cx = (i % leg_cols) * col_w + int(16 * EMU_PER_PT)
        cy = ly + (i // leg_cols) * int(34 * EMU_PER_PT)
        parts.append(_sp(sid, f"lej_{i}", cx, cy, box, box,
                         f'<a:path w="{box}" h="{box}">'
                         f'<a:moveTo><a:pt x="0" y="0"/></a:moveTo>'
                         f'<a:lnTo><a:pt x="{box}" y="0"/></a:lnTo>'
                         f'<a:lnTo><a:pt x="{box}" y="{box}"/></a:lnTo>'
                         f'<a:lnTo><a:pt x="0" y="{box}"/></a:lnTo><a:close/></a:path>',
                         col, "FFFFFF", 3175))
        sid += 1
        parts.append(_text(sid, f"lejmetin_{i}", cx + box + int(8 * EMU_PER_PT), cy,
                           col_w - box - int(30 * EMU_PER_PT), box, lab, 1400, False,
                           "404040", align="l"))
        sid += 1

    return (
        f'<xdr:oneCellAnchor>'
        f'<xdr:from><xdr:col>{anchor_col}</xdr:col><xdr:colOff>{col_off}</xdr:colOff>'
        f'<xdr:row>{anchor_row}</xdr:row><xdr:rowOff>{row_off}</xdr:rowOff></xdr:from>'
        f'<xdr:ext cx="{W}" cy="{H}"/>'
        f'<xdr:grpSp>'
        f'<xdr:nvGrpSpPr><xdr:cNvPr id="{shape_id_start - 1}" name="{escape(group_name)}"/>'
        f'<xdr:cNvGrpSpPr/></xdr:nvGrpSpPr>'
        f'<xdr:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{W}" cy="{H}"/>'
        f'<a:chOff x="0" y="0"/><a:chExt cx="{W}" cy="{H}"/></a:xfrm></xdr:grpSpPr>'
        f'{"".join(parts)}'
        f'</xdr:grpSp>'
        f'<xdr:clientData/>'
        f'</xdr:oneCellAnchor>')
