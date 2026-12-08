# SPDX-License-Identifier: MIT
"""Bir pano şablonunu başka bir çalışma kitabına klonlar.

Pano; şekiller (textlink'li KPI kutuları), ikonlar ve grafiklerden oluşur ve hepsi
tek bir drawing parçasında toplanmıştır. Klonlama paket (zip) düzeyinde yapılır:
kaynak parçalar hedefte boş numaralara kopyalanır, tüm ilişki kimlikleri ve hücre
referansları yeniden yazılır. Hedef kitabın mevcut parçalarına dokunulmaz.

Kullanım:
    spec = DashboardSpec(engine_sheet="ÖZET VERİ", dashboard_sheet="PROTOKOL ÖZETİ",
                         text_map={...}, chart_ranges={...})
    DashboardCloner(SRC, "PROTOKOL ÖZETİ", "Sayfa3").clone_into(dst_path, spec)
"""
from __future__ import annotations

import logging
import os
import re
import shutil
import tempfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional
from xml.sax.saxutils import escape

log = logging.getLogger("dashboard_cloner")

_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_CT = {
    "chart": "application/vnd.openxmlformats-officedocument.drawingml.chart+xml",
    "chartstyle": "application/vnd.ms-office.chartstyle+xml",
    "chartcolorstyle": "application/vnd.ms-office.chartcolorstyle+xml",
    "drawing": "application/vnd.openxmlformats-officedocument.drawing+xml",
    "worksheet": "application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml",
    "chartex": "application/vnd.ms-office.chartex+xml",
}
_MEDIA_CT = {".png": "image/png", ".svg": "image/svg+xml", ".jpeg": "image/jpeg",
             ".jpg": "image/jpeg", ".gif": "image/gif", ".emf": "image/x-emf",
             ".wmf": "image/x-wmf"}


@dataclass
class DashboardSpec:
    """Hedef kitapta panonun nasıl kurulacağını tanımlar."""
    engine_sheet: str                        # grafiklerin/kutuların besleneceği sayfa
    dashboard_sheet: str = "PROTOKOL ÖZETİ"  # oluşturulacak pano sayfasının adı
    text_map: dict[str, str] = field(default_factory=dict)   # eski metin -> yeni metin
    # eski aralık -> yeni aralık. Hem grafik XML'ine hem de çizime (şekillerin
    # textlink'lerine) uygulanır; uzun anahtarlar önce yazılmalıdır.
    chart_ranges: dict[str, str] = field(default_factory=dict)
    # grafik XML'inde ince ayar: (regex, yerine) çiftleri, chart_ranges'ten SONRA uygulanır.
    # Aynı aralığı tx/cat/val'de farklı hücrelere yöneltmek veya başlık metnini
    # değiştirmek için kullanılır.
    chart_subs: list[tuple[str, str]] = field(default_factory=list)
    drop_images: set[str] = field(default_factory=set)       # kopyalanmayacak medya (ör. kurum logosu)
    drop_textlinks: bool = True              # dış kitaba bağlı ([n]) textlink'leri sil
    drop_chartex: bool = True                # chartEx (harita) grafiğini sil
    tab_color: str = "1F4E78"
    chart_numfmt: Optional[str] = None       # grafik etiketlerindeki sabit para biçimini değiştir
    card_font_size: Optional[int] = None     # para KPI kutularının punto*100 değeri (ör. 2600)
    card_cells: set[str] = field(default_factory=set)  # hangi motor hücreleri para kutusu
    drop_data_labels: set[str] = field(default_factory=set)  # başlığı eşleşen grafikte etiketleri kaldır
    # başlık -> {"plot_h": çizim alanı yüksekliği (0-1), "axis_font": kategori ekseni puntosu*100}
    chart_tweaks: dict[str, dict[str, Any]] = field(default_factory=dict)
    # Türkiye haritası (regionMap chartEx) için hedef kitaptaki veri referansları.
    # Verilirse drop_chartex yok sayılır ve harita klonlanır.
    map_refs: Optional[dict[str, str]] = None   # {"cat_name","cat","val_name","val","series_name"}
    # Pano sayfasındaki hücre verisini tamamen boşalt. Kaynak panoda kalan yardımcı
    # hücreler hedefte olmayan sayfalara bakan formüller içerebilir; bunlar Excel'i
    # "onarım" moduna sokar. Pano verisini motordan aldığı için hücreler gereksizdir.
    clear_cells: bool = False
    # Grafiklerdeki kaynak önbelleğini (strCache/numCache) ve kaynağa özgü sabit
    # nokta etiketlerini siler; çok düzeyli kategori referansını tek düzeye indirir.
    # Aksi halde Excel, yeni aralık yerine kaynağın önbelleğini çizer.
    refresh_cache: bool = False
    # Kaynaktaki pivot grafiklerini normal grafiğe çevirir. Pivot bağı kopyalanan
    # kitapta karşılıksız kalır ve Excel serileri tamamen düşürür (grafik boş çıkar).
    unpivot: bool = False
    # Yalnızca belirli bir kaynak grafik parçasına uygulanacak (regex, yerine) çiftleri;
    # anahtar kaynak dosya adıdır (ör. "chart6.xml"). chart_subs'tan sonra çalışır.
    chart_part_subs: dict[str, list[tuple[str, str]]] = field(default_factory=dict)


class DashboardCloner:
    def __init__(self, src_path: str | os.PathLike, src_sheet: str, src_engine_sheet: str):
        self.src_path = Path(src_path)
        self.src_sheet = src_sheet
        self.src_engine = src_engine_sheet
        with zipfile.ZipFile(self.src_path) as z:
            self.src = {i.filename: z.read(i.filename) for i in z.infolist()}
        self.src_sheet_part = _sheet_part(self.src, src_sheet)
        srels = self.src.get(_rels_of(self.src_sheet_part), b"").decode("utf8", "replace")
        m = re.search(r'Target="([^"]*drawings/drawing\d+\.xml)"', srels)
        if not m:
            raise RuntimeError(f"{src_sheet!r} sayfasında çizim parçası yok")
        self.src_drawing = "xl/" + m.group(1).replace("../", "")

    # ------------------------------------------------------------------ #
    def clone_into(self, dst_path: str | os.PathLike, spec: DashboardSpec,
                   backup: bool = True) -> str:
        dst_path = Path(dst_path)
        with zipfile.ZipFile(dst_path) as z:
            infos = z.infolist()
            dst = {i.filename: z.read(i.filename) for i in infos}

        if spec.engine_sheet not in _sheet_names(dst):
            raise RuntimeError(f"hedefte motor sayfası yok: {spec.engine_sheet!r}")

        free = _FreeIndex(dst)
        drels_raw = self.src.get(_rels_of(self.src_drawing), b"").decode("utf8")
        src_rel = dict(re.findall(r'Id="([^"]+)"[^>]*Target="([^"]+)"', drels_raw))

        media_map: dict[str, str] = {}   # eski parça -> yeni parça
        chart_map: dict[str, str] = {}
        chartex_parts: list[str] = []
        rid_map: dict[str, str] = {}     # eski rId -> yeni rId
        new_rels: list[tuple[str, str, str]] = []   # (rId, type, target)
        dropped_rids: set[str] = set()

        for rid, tgt in sorted(src_rel.items(), key=lambda kv: int(kv[0][3:])):
            part = "xl/" + tgt.replace("../", "")
            base = part.rsplit("/", 1)[-1]
            if part.startswith("xl/media/"):
                if base in spec.drop_images:
                    dropped_rids.add(rid)
                    continue
                ext = Path(base).suffix.lower()
                new = media_map.get(part) or f"xl/media/image{free.media()}{ext}"
                media_map[part] = new
                dst[new] = self.src[part]
                new_rid = free.rid()
                rid_map[rid] = new_rid
                new_rels.append((new_rid, f"{_REL}/image", "../media/" + new.rsplit("/", 1)[-1]))
            elif "chartEx" in base:
                if not spec.map_refs:
                    dropped_rids.add(rid)
                    continue
                new = f"xl/charts/chartEx{free.chartex()}.xml"
                chartex_parts.append(new)
                dst[new] = self._chartex_xml(part, spec).encode("utf8")
                self._copy_chart_rels(part, new, dst, free)
                new_rid = free.rid()
                rid_map[rid] = new_rid
                new_rels.append((new_rid,
                                 "http://schemas.microsoft.com/office/2014/relationships/chartEx",
                                 "../charts/" + new.rsplit("/", 1)[-1]))
            elif re.match(r"chart\d+\.xml$", base):
                new = f"xl/charts/chart{free.chart()}.xml"
                chart_map[part] = new
                dst[new] = self._chart_xml(part, spec).encode("utf8")
                self._copy_chart_rels(part, new, dst, free)
                new_rid = free.rid()
                rid_map[rid] = new_rid
                new_rels.append((new_rid, f"{_REL}/chart", "../charts/" + new.rsplit("/", 1)[-1]))
            else:
                log.debug("atlanan çizim ilişkisi: %s", part)
                dropped_rids.add(rid)

        # --- çizim parçası
        draw_new = f"xl/drawings/drawing{free.drawing()}.xml"
        dst[draw_new] = self._drawing_xml(spec, rid_map, dropped_rids).encode("utf8")
        dst[_rels_of(draw_new)] = _rels_xml(new_rels).encode("utf8")

        # --- sayfa parçası
        sheet_new = f"xl/worksheets/sheet{free.sheet()}.xml"
        draw_rid = "rId1"
        dst[sheet_new] = self._sheet_xml(spec, draw_rid).encode("utf8")
        dst[_rels_of(sheet_new)] = _rels_xml(
            [(draw_rid, f"{_REL}/drawing", "../drawings/" + draw_new.rsplit("/", 1)[-1])]).encode("utf8")

        # --- kitap kaydı
        name = _register_sheet(dst, spec.dashboard_sheet, sheet_new)

        # --- içerik türleri
        overrides = {draw_new: _CT["drawing"], sheet_new: _CT["worksheet"]}
        for new in chart_map.values():
            overrides[new] = _CT["chart"]
        for new in chartex_parts:
            overrides[new] = _CT["chartex"]
        for p in dst:
            if re.match(r"xl/charts/(style|colors)\d+\.xml$", p) and p not in _ct_parts(dst):
                overrides[p] = _CT["chartstyle"] if "style" in p else _CT["chartcolorstyle"]
        exts = {Path(p).suffix.lower() for p in media_map.values()}
        _patch_content_types(dst, overrides, exts)

        # --- yaz
        if backup:
            bak = dst_path.with_suffix(dst_path.suffix + ".bak")
            if not bak.exists():
                shutil.copy2(dst_path, bak)
        _write_zip(dst_path, infos, dst)
        log.info("%s -> '%s' panosu (%d grafik, %d görsel)",
                 dst_path.name, name, len(chart_map), len(media_map))
        return name

    # ------------------------------------------------------------------ #
    def add_map_only(self, dst_path: str | os.PathLike, dst_sheet: str,
                     map_refs: dict[str, str], backup: bool = True) -> None:
        """Var olan bir panoya SADECE Türkiye haritasını ekler (pano klonlamadan).

        Kendi panosu olan dosyalar için: kaynaktaki chartEx parçası
        ve çapası hedef sayfanın mevcut çizimine eklenir, diğer her şey korunur.
        """
        dst_path = Path(dst_path)
        with zipfile.ZipFile(dst_path) as z:
            infos = z.infolist()
            dst = {i.filename: z.read(i.filename) for i in infos}

        sheet_part = _sheet_part(dst, dst_sheet)
        srels_name = _rels_of(sheet_part)
        srels = dst.get(srels_name, b"").decode("utf8", "replace")
        m = re.search(r'Target="([^"]*drawings/drawing\d+\.xml)"', srels)
        if not m:
            raise RuntimeError(f"{dst_sheet!r} sayfasında çizim parçası yok")
        draw_part = "xl/" + m.group(1).replace("../", "")
        draw_rels_name = _rels_of(draw_part)
        draw_rels = dst.get(draw_rels_name, b"").decode("utf8", "replace")

        free = _FreeIndex(dst)
        spec = DashboardSpec(engine_sheet="", map_refs=map_refs)
        new_part = f"xl/charts/chartEx{free.chartex()}.xml"
        dst[new_part] = self._chartex_xml(self._src_chartex(), spec).encode("utf8")
        self._copy_chart_rels(self._src_chartex(), new_part, dst, free)

        rid_n = max([int(v) for v in re.findall(r'Id="rId(\d+)"', draw_rels)] + [0]) + 1
        new_rid = f"rId{rid_n}"
        draw_rels = draw_rels.replace(
            "</Relationships>",
            f'<Relationship Id="{new_rid}" '
            f'Type="http://schemas.microsoft.com/office/2014/relationships/chartEx" '
            f'Target="../charts/{new_part.rsplit("/", 1)[-1]}"/></Relationships>')
        dst[draw_rels_name] = draw_rels.encode("utf8")

        anchor = self._map_anchor()
        anchor = re.sub(r'(r:(?:id|embed))="rId\d+"', rf'\1="{new_rid}"', anchor)
        dx = dst[draw_part].decode("utf8")
        dst[draw_part] = dx.replace("</xdr:wsDr>", anchor + "</xdr:wsDr>").encode("utf8")

        overrides = {new_part: _CT["chartex"]}
        for p in dst:
            if re.match(r"xl/charts/(style|colors)\d+\.xml$", p) and p not in _ct_parts(dst):
                overrides[p] = _CT["chartstyle"] if "style" in p else _CT["chartcolorstyle"]
        _patch_content_types(dst, overrides, set())

        if backup:
            bak = dst_path.with_suffix(dst_path.suffix + ".bak")
            if not bak.exists():
                shutil.copy2(dst_path, bak)
        _write_zip(dst_path, infos, dst)
        log.info("%s -> '%s' sayfasına harita eklendi (%s)",
                 dst_path.name, dst_sheet, new_part.rsplit("/", 1)[-1])

    def _src_chartex(self) -> str:
        for n in self.src:
            if re.match(r"xl/charts/chartEx\d+\.xml$", n):
                return n
        raise RuntimeError("kaynakta chartEx (harita) parçası yok")

    def _map_anchor(self) -> str:
        """Kaynak çizimden haritanın bulunduğu anchor bloğunu çıkarır."""
        dx = self.src[self.src_drawing].decode("utf8")
        cex_rid = None
        drels = self.src.get(_rels_of(self.src_drawing), b"").decode("utf8")
        for rid, tgt in re.findall(r'Id="([^"]+)"[^>]*Target="([^"]+)"', drels):
            if "chartEx" in tgt:
                cex_rid = rid
        if not cex_rid:
            raise RuntimeError("kaynak çizimde chartEx ilişkisi yok")
        for _, _, blk in _anchor_blocks(dx):
            if re.search(rf'r:id="{cex_rid}"', blk):
                return blk
        raise RuntimeError("haritanın çapası bulunamadı")

    def _chart_xml(self, part: str, spec: DashboardSpec) -> str:
        x = self.src[part].decode("utf8")
        for old, new in spec.chart_ranges.items():
            x = x.replace(old, new)
        for pat, rep in spec.chart_subs:
            x = re.sub(pat, rep, x, flags=re.S)
        for pat, rep in spec.chart_part_subs.get(part.rsplit("/", 1)[-1], []):
            x, k = re.subn(pat, rep, x, flags=re.S)
            log.info("%s: %d yerde grafiğe özel düzeltme", part.rsplit("/", 1)[-1], k)
        if spec.unpivot:
            n_piv = 0
            for tag in ("pivotSource", "pivotFmts"):
                x, k = re.subn(rf"<c:{tag}>.*?</c:{tag}>", "", x, flags=re.S)
                n_piv += k
            # çok düzeyli kategori pivot dışında tek sütunla çalışmaz
            x = x.replace("<c:multiLvlStrRef>", "<c:strRef>").replace("</c:multiLvlStrRef>", "</c:strRef>")
            if n_piv:
                log.info("%s: pivot bağı kaldırıldı, normal grafiğe çevrildi",
                         part.rsplit("/", 1)[-1])
        if spec.refresh_cache:
            for tag in ("multiLvlStrCache", "strCache", "numCache"):
                x = re.sub(rf"<c:{tag}>.*?</c:{tag}>", "", x, flags=re.S)
            # Kaynağa özgü elle yazılmış nokta etiketleri (ör. "BAKANLIK İZMİR; 250").
            # <c:dLbl> iç içe geçmez; en kısa eşleşme doğru bloğu verir.
            n = 0
            def _drop(mm: re.Match) -> str:
                nonlocal n
                if "<c:rich>" not in mm.group(0):
                    return mm.group(0)
                n += 1
                return ""
            x = re.sub(r"<c:dLbl>.*?</c:dLbl>", _drop, x, flags=re.S)
            if n:
                log.info("%s: %d sabit nokta etiketi silindi", part.rsplit('/', 1)[-1], n)
        if spec.chart_numfmt:
            # sourceLinked="0" olan sabit para biçimleri hücreyi izlemez; doğrudan değiştir
            esc = _esc_attr(spec.chart_numfmt)
            x = re.sub(r'(<c:numFmt formatCode=")[^"]*(₺|&#8378;)[^"]*(" sourceLinked="0"/>)',
                       lambda m: m.group(1) + esc + m.group(3), x)
            x = re.sub(r"(<c:formatCode>)[^<]*₺[^<]*(</c:formatCode>)",
                       lambda m: m.group(1) + spec.chart_numfmt + m.group(2), x)
        head = x[:x.find("<c:plotArea>")] if "<c:plotArea>" in x else x
        title = "".join(re.findall(r"<a:t>(.*?)</a:t>", head)).strip()
        if any(t.strip() == title for t in spec.drop_data_labels):
            x, n = re.subn(r"<c:dLbls>.*?</c:dLbls>", "", x, flags=re.S)
            log.info("'%s': %d veri etiketi bloğu kaldırıldı", title, n)
        tw = next((v for k, v in spec.chart_tweaks.items() if k.strip() == title), None)
        if tw:
            if "plot_h" in tw:
                # çizim alanı elle sabitlenmiş; kısaltmazsak eksen yazıları çerçeveye taşıyor
                x, n = re.subn(r'(<c:layoutTarget val="inner"/>.*?<c:h val=")[^"]*(")',
                               lambda m: m.group(1) + str(tw["plot_h"]) + m.group(2), x, flags=re.S)
                log.info("'%s': çizim alanı yüksekliği %.2f yapıldı (%d yer)", title, tw["plot_h"], n)
            if "axis_font" in tw:
                def shrink(m: re.Match) -> str:
                    return re.sub(r'\bsz="\d+"', f'sz="{tw["axis_font"]}"', m.group(0))
                x, n = re.subn(r"<c:catAx>.*?</c:catAx>", shrink, x, flags=re.S)
                log.info("'%s': kategori ekseni puntosu %.0f pt (%d eksen)",
                         title, tw["axis_font"] / 100, n)
        return _rename_sheet_refs(x, self.src_engine, spec.engine_sheet)

    def _chartex_xml(self, part: str, spec: DashboardSpec) -> str:
        """Türkiye haritasını (regionMap) hedef kitabın kendi il verisine bağlar.

        Kaynakta veriler dış çalışma kitabına bakan tanımlı adlardır (_xlchart.v5.*);
        bunlar hedefteki hücre aralıklarıyla değiştirilir. Kaynağa özgü sabit nokta
        etiketleri (ESKİŞEHİR vb.) silinir, çünkü iller dosyadan dosyaya değişir.
        """
        x = self.src[part].decode("utf8")
        m = spec.map_refs or {}
        for name, ref in (("_xlchart.v5.0", m.get("cat_name")), ("_xlchart.v5.1", m.get("cat")),
                          ("_xlchart.v5.2", m.get("val_name")), ("_xlchart.v5.3", m.get("val"))):
            if not ref:
                raise ValueError(f"map_refs eksik: {name} için referans yok")
            x = x.replace(f"<cx:f>{name}</cx:f>", f"<cx:f>{escape(ref)}</cx:f>")
            x = x.replace(f"<cx:nf>{name}</cx:nf>", f"<cx:nf>{escape(ref)}</cx:nf>")
        if m.get("series_name"):
            # yalnızca serinin adı; başlık da <cx:txData><cx:v> kullandığı için seri bloğunda ara
            def _ser(mm: re.Match) -> str:
                return re.sub(r"(<cx:v>)[^<]*(</cx:v>)",
                              lambda t: t.group(1) + escape(m["series_name"]) + t.group(2),
                              mm.group(0), count=1)
            x = re.sub(r"<cx:tx>\s*<cx:txData>.*?</cx:txData>\s*</cx:tx>", _ser, x, count=0, flags=re.S)
        x, n = re.subn(r"<cx:dataLabel idx=\"\d+\">.*?</cx:dataLabel>", "", x, flags=re.S)
        if n:
            log.info("haritadan %d kaynağa özgü nokta etiketi silindi", n)
        # Coğrafya önbelleği kaynağın illerine göre çözülmüştür; başka illerle
        # bölgeler boş çıkar. Silince Excel açılışta yeniden çözer.
        x, n = re.subn(r"<cx:geoCache\b.*?</cx:geoCache>", "", x, flags=re.S)
        if n:
            log.info("haritanın coğrafya önbelleği silindi (Excel yeniden çözecek)")
        if m.get("title"):
            x = _replace_chartex_title(x, m["title"])
        return x

    def _copy_chart_rels(self, old_part: str, new_part: str, dst: dict, free: "_FreeIndex") -> None:
        raw = self.src.get(_rels_of(old_part))
        if not raw:
            return
        out = []
        for rid, tgt in re.findall(r'Id="([^"]+)"[^>]*Target="([^"]+)"', raw.decode("utf8")):
            base = tgt.rsplit("/", 1)[-1]
            src_p = "xl/charts/" + base
            if src_p not in self.src:
                continue
            kind = "style" if base.startswith("style") else "colors"
            new_base = f"{kind}{free.chart_aux(kind)}.xml"
            dst["xl/charts/" + new_base] = self.src[src_p]
            typ = (f"{_REL}/chartStyle" if kind == "style" else f"{_REL}/chartColorStyle")
            typ = ("http://schemas.microsoft.com/office/2011/relationships/chartStyle"
                   if kind == "style" else
                   "http://schemas.microsoft.com/office/2011/relationships/chartColorStyle")
            out.append((rid, typ, new_base))
        if out:
            dst[_rels_of(new_part)] = _rels_xml(out).encode("utf8")

    def _drawing_xml(self, spec: DashboardSpec, rid_map: dict[str, str],
                     dropped: set[str]) -> str:
        x = self.src[self.src_drawing].decode("utf8")
        x = _drop_anchors_with_rids(x, dropped)
        if spec.drop_textlinks:
            x = _drop_external_textlink_anchors(x)
        x = _remap_rids(x, rid_map)
        # şekillerin textlink="..." bağları da aynı eşlemeyle taşınır
        for old, new in spec.chart_ranges.items():
            x = x.replace(_esc_attr(old), _esc_attr(new)).replace(old, new)
        x = _rename_sheet_refs(x, self.src_engine, spec.engine_sheet)
        for old, new in spec.text_map.items():
            x = _replace_shape_text(x, old, new)
        if spec.card_font_size and spec.card_cells:
            x = _shrink_card_fonts(x, spec.engine_sheet, spec.card_cells, spec.card_font_size)
        return x

    def _sheet_xml(self, spec: DashboardSpec, draw_rid: str) -> str:
        x = self.src[self.src_sheet_part].decode("utf8")
        if spec.clear_cells:
            x = re.sub(r"<sheetData>.*?</sheetData>", "<sheetData/>", x, flags=re.S)
            for tag in ("mergeCells", "conditionalFormatting", "dataValidations",
                        "hyperlinks", "autoFilter", "extLst"):
                x = re.sub(rf"<{tag}\b.*?</{tag}>", "", x, flags=re.S)
                x = re.sub(rf"<{tag}\b[^>]*/>", "", x)
        # hedef kitapta stil indeksleri farklı -> hücre/sütun stillerini bırak
        x = re.sub(r'\s+style="\d+"', "", x)
        x = re.sub(r'\s+s="\d+"', "", x)
        x = re.sub(r"<sheetPr>.*?</sheetPr>",
                   f'<sheetPr><tabColor rgb="FF{spec.tab_color}"/>'
                   f'<pageSetUpPr fitToPage="1"/></sheetPr>', x, flags=re.S)
        x = re.sub(r'\s+xr:uid="\{[^}]*\}"', "", x)
        x = re.sub(r"<drawing[^>]*/>", f'<drawing r:id="{draw_rid}"/>', x)
        if "<drawing" not in x:
            x = x.replace("</worksheet>", f'<drawing r:id="{draw_rid}"/></worksheet>')
        x = re.sub(r"<legacyDrawing[^>]*/>", "", x)
        x = re.sub(r"<pageSetup[^>]*/>", "", x)          # printerSettings ilişkisi kopyalanmıyor
        x = re.sub(r'\s+tabSelected="1"', "", x)
        return x


# ---------------------------------------------------------------------- #
class _FreeIndex:
    """Hedef pakette çakışmayan parça numaraları üretir."""
    def __init__(self, dst: dict):
        self._n = {}
        for key, pat in (("media", r"xl/media/image(\d+)\."),
                         ("chartex", r"xl/charts/chartEx(\d+)\.xml"),
                         ("chart", r"xl/charts/chart(\d+)\.xml"),
                         ("drawing", r"xl/drawings/drawing(\d+)\.xml"),
                         ("sheet", r"xl/worksheets/sheet(\d+)\.xml"),
                         ("style", r"xl/charts/style(\d+)\.xml"),
                         ("colors", r"xl/charts/colors(\d+)\.xml")):
            self._n[key] = max([int(m.group(1)) for p in dst if (m := re.match(pat, p))] + [0])
        rels = dst.get("xl/drawings/_rels", b"")
        self._rid = 0

    def _next(self, k: str) -> int:
        self._n[k] += 1
        return self._n[k]

    def media(self): return self._next("media")
    def chart(self): return self._next("chart")
    def chartex(self): return self._next("chartex")
    def drawing(self): return self._next("drawing")
    def sheet(self): return self._next("sheet")
    def chart_aux(self, kind: str): return self._next("style" if kind == "style" else "colors")

    def rid(self) -> str:
        self._rid += 1
        return f"rId{self._rid}"


def _rels_of(part: str) -> str:
    d, b = part.rsplit("/", 1)
    return f"{d}/_rels/{b}.rels"


def _rels_xml(items: list[tuple[str, str, str]]) -> str:
    body = "".join(f'<Relationship Id="{i}" Type="{t}" Target="{g}"/>' for i, t, g in items)
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f"{body}</Relationships>")


def _sheet_names(pkg: dict) -> list[str]:
    wb = pkg["xl/workbook.xml"].decode("utf8")
    return [_unesc(m) for m in re.findall(r'<sheet\b[^>]*name="([^"]*)"', wb)]


def _sheet_part(pkg: dict, name: str) -> str:
    wb = pkg["xl/workbook.xml"].decode("utf8")
    rels = pkg["xl/_rels/workbook.xml.rels"].decode("utf8")
    rid2t = dict(re.findall(r'Id="([^"]+)"[^>]*Target="([^"]+)"', rels))
    for m in re.finditer(r"<sheet\b([^>]*)/?>", wb):
        a = dict(re.findall(r'([\w:]+)="([^"]*)"', m.group(1)))
        if _unesc(a.get("name", "")) == name:
            rid = a.get("r:id") or next((v for k, v in a.items() if k.endswith(":id")), "")
            return "xl/" + rid2t[rid].lstrip("/").removeprefix("xl/")
    raise KeyError(f"sayfa yok: {name!r}")


def _unesc(s: str) -> str:
    return (s.replace("&quot;", '"').replace("&lt;", "<")
             .replace("&gt;", ">").replace("&amp;", "&"))


def _esc_attr(s: str) -> str:
    return escape(s, {'"': "&quot;"})


def _register_sheet(pkg: dict, name: str, part: str) -> str:
    wb = pkg["xl/workbook.xml"].decode("utf8")
    rels = pkg["xl/_rels/workbook.xml.rels"].decode("utf8")
    taken = set(_sheet_names(pkg))
    final, k = name, 2
    while final in taken:
        final, k = f"{name[:27]} ({k})", k + 1
    rid_n = max([int(m) for m in re.findall(r'Id="rId(\d+)"', rels)] + [0]) + 1
    sid = max([int(m) for m in re.findall(r'sheetId="(\d+)"', wb)] + [0]) + 1
    rels = rels.replace("</Relationships>",
        f'<Relationship Id="rId{rid_n}" Type="{_REL}/worksheet" '
        f'Target="worksheets/{part.rsplit("/", 1)[-1]}"/></Relationships>')
    wb = wb.replace("</sheets>",
        f'<sheet xmlns:r="{_REL}" name="{_esc_attr(final)}" sheetId="{sid}" '
        f'r:id="rId{rid_n}"/></sheets>')
    pkg["xl/workbook.xml"] = wb.encode("utf8")
    pkg["xl/_rels/workbook.xml.rels"] = rels.encode("utf8")
    return final


def _ct_parts(pkg: dict) -> set[str]:
    ct = pkg["[Content_Types].xml"].decode("utf8")
    return {m.lstrip("/") for m in re.findall(r'<Override PartName="([^"]+)"', ct)}


def _patch_content_types(pkg: dict, overrides: dict[str, str], exts: set[str]) -> None:
    ct = pkg["[Content_Types].xml"].decode("utf8")
    have_ext = {m.lower() for m in re.findall(r'<Default Extension="([^"]+)"', ct)}
    add = ""
    for e in sorted(exts):
        bare = e.lstrip(".").lower()
        if bare not in have_ext and e in _MEDIA_CT:
            add += f'<Default Extension="{bare}" ContentType="{_MEDIA_CT[e]}"/>'
    have = _ct_parts(pkg)
    for part, typ in overrides.items():
        if part not in have:
            add += f'<Override PartName="/{part}" ContentType="{typ}"/>'
    if add:
        pkg["[Content_Types].xml"] = ct.replace("</Types>", add + "</Types>").encode("utf8")


def _rename_sheet_refs(xml: str, old: str, new: str) -> str:
    """Sayfa adını hücre referanslarında değiştirir; gerekiyorsa tırnaklar eklenir."""
    needs_q = lambda s: bool(re.search(r"[^\wÀ-ɏ]", s))
    new_tok = f"'{new}'" if needs_q(new) else new
    out = xml.replace(f"'{old}'!", f"{new_tok}!")
    out = re.sub(rf"(?<!['\w])({re.escape(old)})!", new_tok + "!", out)
    return out


def _remap_rids(xml: str, rid_map: dict[str, str]) -> str:
    def repl(m: re.Match) -> str:
        attr, rid = m.group(1), m.group(2)
        return f'{attr}="{rid_map.get(rid, rid)}"'
    # iki aşamalı: çakışmayı önlemek için önce geçici işaretle
    tmp = {k: f"@@{v}@@" for k, v in rid_map.items()}
    xml = re.sub(r'(r:(?:id|embed|link))="(rId\d+)"',
                 lambda m: f'{m.group(1)}="{tmp.get(m.group(2), m.group(2))}"', xml)
    return xml.replace("@@", "")


def _anchor_blocks(xml: str) -> list[tuple[int, int, str]]:
    """wsDr'nin doğrudan çocuklarını (anchor blokları) döndürür."""
    root_end = re.search(r"<xdr:wsDr[^>]*>", xml)
    if not root_end:
        return []
    i, n, depth, start, tag = root_end.end(), xml.rfind("</xdr:wsDr>"), 0, None, None
    out = []
    while i < n:
        c = xml.find("<", i)
        if c < 0 or c >= n:
            break
        j = xml.find(">", c)
        if j < 0:
            break
        body = xml[c + 1:j]
        if body.startswith("/"):
            depth -= 1
            if depth == 0 and start is not None:
                out.append((start, j + 1, xml[start:j + 1]))
                start = None
        elif body.endswith("/"):
            if depth == 0:
                out.append((c, j + 1, xml[c:j + 1]))
        elif not body.startswith("?") and not body.startswith("!"):
            if depth == 0:
                start, tag = c, body.split()[0]
            depth += 1
        i = j + 1
    return out


def _filter_anchors(xml: str, drop: callable) -> str:
    blocks = _anchor_blocks(xml)
    keep, pos, out = [], 0, []
    for a, b, blk in blocks:
        out.append(xml[pos:a])
        if not drop(blk):
            out.append(blk)
        pos = b
    out.append(xml[pos:])
    return "".join(out)


def _drop_anchors_with_rids(xml: str, rids: set[str]) -> str:
    if not rids:
        return xml
    pat = re.compile(r'r:(?:id|embed|link)="(' + "|".join(re.escape(r) for r in rids) + r')"')
    return _filter_anchors(xml, lambda b: bool(pat.search(b)))


def _drop_external_textlink_anchors(xml: str) -> str:
    return _filter_anchors(xml, lambda b: bool(re.search(r'textlink="\[?\'?\[\d+\]', b)))


def _replace_shape_text(xml: str, old: str, new: str) -> str:
    """Metni ŞEKİL BAZINDA değiştirir: yalnızca tüm metni `old` olan şekil hedeflenir.

    Etiketler birden çok <a:t> çalışmasına bölünmüş olabildiği için şeklin tüm
    çalışmaları birleştirilip karşılaştırılır; eşleşirse ilk çalışmaya yeni metin
    yazılır, diğerleri boşaltılır. Tam eşleşme şartı, kısa bir etiketin uzun bir
    not metninin içinde yanlışlıkla eşleşmesini engeller.
    """
    target = old.strip()
    hit = False
    out, pos = [], 0
    for a, b, blk in _anchor_blocks(xml):
        runs = list(re.finditer(r"<a:t>(.*?)</a:t>", blk, re.S))
        if not runs or "".join(m.group(1) for m in runs).strip() != target:
            continue
        rebuilt, p2 = [], 0
        for k, m in enumerate(runs):
            rebuilt.append(blk[p2:m.start()])
            rebuilt.append(f"<a:t>{escape(new)}</a:t>" if k == 0 else "<a:t></a:t>")
            p2 = m.end()
        rebuilt.append(blk[p2:])
        out.append(xml[pos:a])
        out.append("".join(rebuilt))
        pos = b
        hit = True
    if not hit:
        log.warning("metin bulunamadı, atlandı: %r", old[:50])
        return xml
    out.append(xml[pos:])
    return "".join(out)


def _replace_chartex_title(xml: str, new: str) -> str:
    """chartEx başlığını değiştirir. Başlık metni <a:t> değil <cx:v> içinde durur."""
    m = re.search(r"<cx:title\b.*?</cx:title>", xml, re.S)
    if not m:
        log.warning("chartEx başlığı bulunamadı")
        return xml
    blk, n = re.subn(r"(<cx:v>)[^<]*(</cx:v>)",
                     lambda t: t.group(1) + escape(new) + t.group(2), m.group(0), count=1)
    if not n:
        log.warning("chartEx başlık metni bulunamadı")
        return xml
    log.info("harita başlığı değiştirildi: %r", new)
    return xml[:m.start()] + blk + xml[m.end():]


def _shrink_card_fonts(xml: str, engine: str, cells: set[str], size: int) -> str:
    """Para KPI kutularının punto boyutunu küçültür (uzun rakam iki satıra taşmasın)."""
    out, pos, n = [], 0, 0
    for a, b, blk in _anchor_blocks(xml):
        tl = re.search(r'textlink="([^"]+)"', blk)
        if not tl:
            continue
        ref = tl.group(1).split("!")[-1].replace("$", "")
        if ref not in cells:
            continue
        out.append(xml[pos:a])
        out.append(re.sub(r'(<a:(?:defRPr|rPr)[^>]*?\bsz=")\d+(")',
                          lambda m: m.group(1) + str(size) + m.group(2), blk))
        pos = b
        n += 1
    if not n:
        log.warning("punto küçültülecek KPI kutusu bulunamadı")
        return xml
    out.append(xml[pos:])
    log.info("%d KPI kutusunun puntosu %.0f pt yapıldı", n, size / 100)
    return "".join(out)


def _write_zip(path: Path, infos: list[zipfile.ZipInfo], data: dict) -> None:
    fd, tmp = tempfile.mkstemp(suffix=path.suffix, dir=path.parent)
    os.close(fd)
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as out:
            written = set()
            for i in infos:
                out.writestr(i, data[i.filename], compress_type=i.compress_type)
                written.add(i.filename)
            for n, b in data.items():
                if n not in written:
                    out.writestr(n, b)
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
