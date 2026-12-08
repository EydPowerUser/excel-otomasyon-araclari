# SPDX-License-Identifier: MIT
"""Excel Analiz ve İşleme Motoru.

DeepReader   : çalışma kitabını hücre + paket düzeyinde derinlemesine okur ve profiller.
SheetAppender: orijinal dosyayı bozmadan içine biçimlendirilmiş yeni sayfa ekler.

CLI:
    python excel_motoru.py dosya.xlsx --list
    python excel_motoru.py dosya.xlsx --task "profil"
    python excel_motoru.py dosya.xlsx --task "pivot" --sheet "ENVANTER" --index "İLÇE" --values "YÜZÖLÇÜMÜ (M²)" --agg sum
    python excel_motoru.py dosya.xlsx --task "istatistik" --dry-run
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import os
import re
import shutil
import sys
import tempfile
import zipfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable, Optional
from xml.sax.saxutils import escape

import numpy as np
import pandas as pd
from openpyxl.utils import get_column_letter

log = logging.getLogger("excel_motoru")

SUPPORTED_EXT = {".xlsx", ".xlsm"}
_ILLEGAL_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_ILLEGAL_SHEET = re.compile(r"[\[\]:*?/\\]")
_EXCEL_EPOCH = dt.datetime(1899, 12, 30)
_REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_WS_CT = "application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"
# Renkli düğme / bant stilleri (Cells.styles anahtarı = sözlük anahtarı): kalın 12 pt beyaz (sarıda koyu) yazı, ortalı.
BUTTON_COLORS = {"btn_blue": "2F5597", "btn_green": "548235", "btn_orange": "C55A11", "btn_teal": "1F7A8C",
                 "btn_purple": "7030A0", "btn_grey": "7F7F7F", "btn_yellow": "FFC000", "btn_red": "C00000"}
INPUT_FILL = "FFF2CC"      # girdi hücresi dolgusu: krem (22.09.2026'ya kadar FFE699 sarıydı; kurumsal palet kararı)
STYLE_BLOCK = 29 + len(BUTTON_COLORS) + 2     # _inject_styles'ın her çalışmada eklediği xf sayısı (calc_text_r + in_wrap)


def _norm(s: str) -> str:
    return s.replace("İ", "i").replace("I", "ı").casefold().strip()


def _is_na(v: Any) -> bool:
    if v is None:
        return True
    try:
        r = pd.isna(v)
        return bool(r) if np.ndim(r) == 0 else False
    except (TypeError, ValueError):
        return False


def _check_path(path: str | os.PathLike) -> Path:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Dosya bulunamadı: {p}")
    if p.suffix.lower() not in SUPPORTED_EXT:
        raise ValueError(f"Desteklenmeyen uzantı {p.suffix!r}; yalnızca {sorted(SUPPORTED_EXT)}")
    return p


# --------------------------------------------------------------------------- #
#  Paket (zip) düzeyi yapı taraması
# --------------------------------------------------------------------------- #
@dataclass
class WorkbookStructure:
    path: str
    size_kb: float
    sheets: list[dict[str, Any]] = field(default_factory=list)
    pivot_caches: list[dict[str, Any]] = field(default_factory=list)
    tables: list[dict[str, Any]] = field(default_factory=list)
    defined_names: list[dict[str, str]] = field(default_factory=list)
    external_links: list[str] = field(default_factory=list)
    charts: int = 0
    chartex: int = 0
    images: int = 0
    shapes: int = 0
    text_linked_shapes: int = 0
    has_data_model: bool = False
    has_vba: bool = False
    has_dv_extensions: bool = False

    @property
    def openpyxl_safe(self) -> bool:
        return not (
            self.shapes or self.chartex or self.has_data_model or self.has_vba
            or self.has_dv_extensions or self.external_links or self.pivot_caches
        )

    def risk_reasons(self) -> list[str]:
        r = []
        if self.shapes:
            r.append(f"{self.shapes} şekil/metin kutusu ({self.text_linked_shapes} tanesi hücreye bağlı)")
        if self.chartex:
            r.append(f"{self.chartex} chartEx (harita/huni/ağaç) grafiği")
        if self.pivot_caches:
            r.append(f"{len(self.pivot_caches)} pivot önbelleği")
        if self.external_links:
            r.append(f"{len(self.external_links)} dış bağlantı")
        if self.has_data_model:
            r.append("Power Pivot veri modeli")
        if self.has_vba:
            r.append("VBA projesi")
        if self.has_dv_extensions:
            r.append("veri doğrulama uzantıları (x14)")
        return r


def scan_structure(path: str | os.PathLike) -> WorkbookStructure:
    p = _check_path(path)
    st = WorkbookStructure(path=str(p), size_kb=round(p.stat().st_size / 1024, 1))
    with zipfile.ZipFile(p) as z:
        names = set(z.namelist())

        def rd(n: str) -> str:
            return z.read(n).decode("utf8", "replace") if n in names else ""

        wb = rd("xl/workbook.xml")
        rels = rd("xl/_rels/workbook.xml.rels")
        rid2t = dict(re.findall(r'Id="([^"]+)"[^>]*Target="([^"]+)"', rels))
        rid2t.update({k: v for v, k in re.findall(r'Target="([^"]+)"[^>]*Id="([^"]+)"', rels)})

        cache_by_rid = {}
        for cid, rid in re.findall(r'<pivotCache cacheId="(\d+)" r:id="([^"]+)"', wb):
            cache_by_rid[cid] = rid2t.get(rid, "")

        for m in re.finditer(r"<sheet\b([^>]*)/?>", wb):
            attrs = dict(re.findall(r'(\w+(?::\w+)?)="([^"]*)"', m.group(1)))
            name = attrs.get("name", "?")
            rid = attrs.get("r:id") or next((v for k, v in attrs.items() if k.endswith(":id")), "")
            target = rid2t.get(rid, "")
            part = "xl/" + target.lstrip("/").removeprefix("xl/")
            srels = rd(part.replace("worksheets/", "worksheets/_rels/") + ".rels")
            sxml = rd(part)
            info = {
                "name": name,
                "part": part,
                "state": attrs.get("state", "visible"),
                "dimension": (re.search(r'<dimension ref="([^"]+)"', sxml) or [None, None])[1],
                "has_drawing": "drawings/drawing" in srels,
                "pivot_tables": len(re.findall(r"pivotTable\d+\.xml", srels)),
                "formula_count": len(re.findall(r"<f[ >]", sxml)),
                "merged_ranges": len(re.findall(r"<mergeCell ", sxml)),
            }
            if "x14:dataValidations" in sxml or "dataValidations" in sxml and "extLst" in sxml:
                st.has_dv_extensions = True
            st.sheets.append(info)

        for n in sorted(x for x in names if re.match(r"xl/pivotCache/pivotCacheDefinition\d+\.xml$", x)):
            x = rd(n)
            ws = re.search(r"<worksheetSource([^/>]*)", x)
            src = dict(re.findall(r'(\w+)="([^"]*)"', ws.group(1))) if ws else {}
            st.pivot_caches.append({
                "part": n.split("/")[-1],
                "source_sheet": src.get("sheet"),
                "source_ref": src.get("ref") or src.get("name"),
                "record_count": int((re.search(r'recordCount="(\d+)"', x) or [0, 0])[1] or 0),
                "fields": len(re.findall(r"<cacheField ", x)),
            })

        for n in sorted(x for x in names if re.match(r"xl/tables/table\d+\.xml$", x)):
            x = rd(n)
            st.tables.append({
                "name": (re.search(r'\bname="([^"]+)"', x) or [None, None])[1],
                "ref": (re.search(r'\bref="([^"]+)"', x) or [None, None])[1],
            })

        for m in re.finditer(r'<definedName name="([^"]+)"[^>]*>(.*?)</definedName>', wb, re.S):
            st.defined_names.append({"name": m.group(1), "refers_to": m.group(2)[:200]})

        for n in names:
            if re.match(r"xl/externalLinks/_rels/externalLink\d+\.xml\.rels$", n):
                t = re.search(r'Target="([^"]+)"', rd(n))
                if t:
                    st.external_links.append(t.group(1))

        for n in names:
            if re.match(r"xl/drawings/drawing\d+\.xml$", n):
                x = rd(n)
                st.shapes += len(re.findall(r"<xdr:sp[ >]", x))
                st.text_linked_shapes += len([t for t in re.findall(r'textlink="([^"]*)"', x) if t])
                st.images += len(re.findall(r"<xdr:pic[ >]", x))
        st.charts = len([n for n in names if re.match(r"xl/charts/chart\d+\.xml$", n)])
        st.chartex = len([n for n in names if re.match(r"xl/charts/chartEx\d+\.xml$", n)])
        st.has_data_model = any(n.startswith("xl/model/") for n in names)
        st.has_vba = "xl/vbaProject.bin" in names
    return st


# --------------------------------------------------------------------------- #
#  DeepReader
# --------------------------------------------------------------------------- #
@dataclass
class Formula:
    """Canlı formül hücresi: Excel formülü + son bilinen değeri (önbellek)."""
    f: str
    cached: Any = None

    def __post_init__(self) -> None:
        self.f = self.f.lstrip("=")


@dataclass
class Block:
    """Bir sayfaya yerleştirilecek tek tablo: başlık + DataFrame + isteğe bağlı köprüler."""
    df: pd.DataFrame
    anchor: str = "A1"                         # başlığın (yoksa başlık satırının) sol üst hücresi
    title: Optional[str] = None
    links: Optional[dict[str, list[Optional[str]]]] = None   # {kolon adı: [hedef | None, ...]}
    note: Optional[str] = None                 # tablonun altına yazılacak açıklama


@dataclass
class Cells:
    """Serbest hücre yerleşimi: tablo yapısına sığmayan panolar/motor sayfaları için."""
    values: dict[str, Any] = field(default_factory=dict)     # "D14" -> değer | Formula
    styles: dict[str, str] = field(default_factory=dict)     # "D13" -> title|header|sub|text|num|int|link
    links: dict[str, str] = field(default_factory=dict)      # "I5"  -> "'Sayfa'!A1"
    widths: dict[str, float] = field(default_factory=dict)   # "D"   -> 28.0
    merges: list[str] = field(default_factory=list)          # ["B3:E3", ...]
    heights: dict[int, float] = field(default_factory=dict)  # 13 -> 45.0 (satır yüksekliği, pt)
    freeze: Optional[str] = None                             # "C14" -> bu hücrenin üstü ve solu donar


@dataclass
class ColumnProfile:
    name: str
    dtype: str
    non_null: int
    null: int
    null_pct: float
    unique: int
    min: Any = None
    max: Any = None
    mean: Any = None
    samples: list[Any] = field(default_factory=list)


@dataclass
class SheetProfile:
    name: str
    header_row: int          # 1-tabanlı Excel satırı
    rows: int
    cols: int
    empty_rows_dropped: int
    columns: list[ColumnProfile] = field(default_factory=list)


class DeepReader:
    """Tüm sayfaları okur, başlık satırını kendisi bulur, eksik veri ve tip profili çıkarır."""

    def __init__(self, path: str | os.PathLike, header_scan_rows: int = 20, sample_size: int = 3):
        self.path = _check_path(path)
        self.header_scan_rows = header_scan_rows
        self.sample_size = sample_size
        self._raw: dict[str, pd.DataFrame] | None = None
        self._frames: dict[str, pd.DataFrame] = {}
        self._headers: dict[str, int] = {}
        self._structure: WorkbookStructure | None = None

    # ---- yapı
    def structure(self) -> WorkbookStructure:
        if self._structure is None:
            self._structure = scan_structure(self.path)
        return self._structure

    def sheet_names(self) -> list[str]:
        return [s["name"] for s in self.structure().sheets]

    # ---- ham okuma
    def _load_raw(self) -> dict[str, pd.DataFrame]:
        if self._raw is None:
            log.info("Okunuyor: %s", self.path.name)
            try:
                self._raw = pd.read_excel(self.path, sheet_name=None, header=None, engine="openpyxl")
            except Exception as e:  # noqa: BLE001
                raise RuntimeError(f"Excel okunamadı ({self.path.name}): {e}") from e
        return self._raw

    def detect_header_row(self, sheet: str) -> int:
        """0-tabanlı ham satır indeksi. İlk N satırda en çok metin hücresi olan satır başlıktır."""
        if sheet in self._headers:
            return self._headers[sheet]
        raw = self._load_raw()[sheet]
        best, best_score = 0, -1
        for i in range(min(self.header_scan_rows, len(raw))):
            row = raw.iloc[i]
            texts = sum(1 for v in row if isinstance(v, str) and v.strip())
            filled = int(row.notna().sum())
            score = texts * 2 + filled
            if texts >= 2 and score > best_score:
                best, best_score = i, score
        self._headers[sheet] = best
        return best

    def read_sheet(self, sheet: str, header_row: Optional[int] = None) -> pd.DataFrame:
        """Başlığı tespit edilmiş, boş satır/sütunları atılmış DataFrame döndürür."""
        key = sheet
        if header_row is None and key in self._frames:
            return self._frames[key]
        raw = self._load_raw()
        if sheet not in raw:
            raise KeyError(f"Sayfa yok: {sheet!r}. Mevcut: {list(raw)}")
        h = self.detect_header_row(sheet) if header_row is None else header_row
        df = raw[sheet]
        if df.empty:
            return df.copy()
        headers = []
        seen: dict[str, int] = {}
        for j, v in enumerate(df.iloc[h].tolist()):
            name = re.sub(r"\s+", " ", str(v)).strip() if not _is_na(v) else f"Sütun{j + 1}"
            if name in seen:
                seen[name] += 1
                name = f"{name}.{seen[name]}"
            else:
                seen[name] = 0
            headers.append(name)
        body = df.iloc[h + 1:].copy()
        body.columns = headers
        before = len(body)
        body = body.dropna(how="all").dropna(axis=1, how="all")
        body = body.reset_index(drop=True)
        body.attrs["header_row"] = h + 1
        body.attrs["empty_rows_dropped"] = before - len(body)
        if header_row is None:
            self._frames[key] = body
        return body

    def read_all(self) -> dict[str, pd.DataFrame]:
        return {s: self.read_sheet(s) for s in self._load_raw()}

    # ---- profil
    @staticmethod
    def _infer_dtype(s: pd.Series) -> str:
        s = s.dropna()
        if s.empty:
            return "boş"
        if pd.api.types.is_bool_dtype(s):
            return "mantıksal"
        if pd.api.types.is_datetime64_any_dtype(s):
            return "tarih"
        num = pd.to_numeric(s, errors="coerce")
        if num.notna().all():
            return "tamsayı" if (num.dropna() % 1 == 0).all() else "ondalık"
        if s.map(lambda v: isinstance(v, (dt.datetime, dt.date, pd.Timestamp))).all():
            return "tarih"
        return "metin" if num.notna().sum() == 0 else "karışık"

    def profile_sheet(self, sheet: str) -> SheetProfile:
        df = self.read_sheet(sheet)
        prof = SheetProfile(
            name=sheet,
            header_row=int(df.attrs.get("header_row", 1)),
            rows=len(df),
            cols=df.shape[1],
            empty_rows_dropped=int(df.attrs.get("empty_rows_dropped", 0)),
        )
        n = len(df)
        for col in df.columns:
            s = df[col]
            dtype = self._infer_dtype(s)
            nn = int(s.notna().sum())
            cp = ColumnProfile(
                name=str(col), dtype=dtype, non_null=nn, null=n - nn,
                null_pct=round(100 * (n - nn) / n, 1) if n else 0.0,
                unique=int(s.dropna().astype(str).nunique()),
                samples=[v for v in s.dropna().astype(str).str.slice(0, 40).unique()[: self.sample_size]],
            )
            if dtype in ("tamsayı", "ondalık"):
                num = pd.to_numeric(s, errors="coerce").dropna()
                if not num.empty:
                    cp.min, cp.max, cp.mean = float(num.min()), float(num.max()), round(float(num.mean()), 2)
            elif dtype == "tarih":
                d = pd.to_datetime(s, errors="coerce").dropna()
                if not d.empty:
                    cp.min, cp.max = d.min().date().isoformat(), d.max().date().isoformat()
            prof.columns.append(cp)
        return prof

    def profile_all(self) -> dict[str, SheetProfile]:
        out = {}
        for s in self._load_raw():
            try:
                out[s] = self.profile_sheet(s)
            except Exception as e:  # noqa: BLE001
                log.warning("Profil çıkarılamadı %r: %s", s, e)
        return out

    def profile_frame(self) -> pd.DataFrame:
        rows = []
        for sp in self.profile_all().values():
            for c in sp.columns:
                rows.append({
                    "Sayfa": sp.name, "Başlık Satırı": sp.header_row, "Kayıt": sp.rows,
                    "Kolon": c.name, "Tip": c.dtype, "Dolu": c.non_null, "Boş": c.null,
                    "Boş %": c.null_pct, "Tekil": c.unique, "Min": c.min, "Max": c.max,
                    "Ortalama": c.mean, "Örnek Değerler": " | ".join(c.samples),
                })
        return pd.DataFrame(rows)

    def structure_frame(self) -> pd.DataFrame:
        st = self.structure()
        rows: list[dict[str, Any]] = []
        for s in st.sheets:
            rows.append({"Öğe": "Sayfa", "Ad": s["name"], "Detay": s["dimension"] or "",
                         "Ek Bilgi": f"formül={s['formula_count']} pivot={s['pivot_tables']} çizim={'evet' if s['has_drawing'] else 'hayır'} durum={s['state']}"})
        for c in st.pivot_caches:
            rows.append({"Öğe": "Pivot Önbelleği", "Ad": c["part"], "Detay": f"{c['source_sheet']}!{c['source_ref']}",
                         "Ek Bilgi": f"kayıt={c['record_count']} alan={c['fields']}"})
        for t in st.tables:
            rows.append({"Öğe": "Tablo", "Ad": t["name"], "Detay": t["ref"], "Ek Bilgi": ""})
        for e in st.external_links:
            rows.append({"Öğe": "Dış Bağlantı", "Ad": Path(e.replace("%20", " ")).name, "Detay": e, "Ek Bilgi": ""})
        for d in st.defined_names:
            rows.append({"Öğe": "Tanımlı Ad", "Ad": d["name"], "Detay": d["refers_to"], "Ek Bilgi": ""})
        rows.append({"Öğe": "Grafik", "Ad": "standart", "Detay": st.charts, "Ek Bilgi": f"chartEx={st.chartex}"})
        rows.append({"Öğe": "Çizim", "Ad": "şekil / görsel", "Detay": st.shapes, "Ek Bilgi": f"görsel={st.images} hücreye bağlı şekil={st.text_linked_shapes}"})
        rows.append({"Öğe": "Diğer", "Ad": "veri modeli / VBA", "Detay": f"model={'var' if st.has_data_model else 'yok'}", "Ek Bilgi": f"vba={'var' if st.has_vba else 'yok'}"})
        return pd.DataFrame(rows)

    def report(self) -> str:
        st = self.structure()
        lines = [f"# {self.path.name}  ({st.size_kb} KB)", ""]
        lines.append(f"Sayfalar: {len(st.sheets)} | Pivot: {len(st.pivot_caches)} | Grafik: {st.charts} (+{st.chartex} chartEx) | "
                     f"Şekil: {st.shapes} | Görsel: {st.images} | Dış bağlantı: {len(st.external_links)}")
        if not st.openpyxl_safe:
            lines.append("openpyxl ile aç-kaydet GÜVENLİ DEĞİL: " + "; ".join(st.risk_reasons()))
        lines.append("")
        for sp in self.profile_all().values():
            lines.append(f"## {sp.name}  — {sp.rows} kayıt × {sp.cols} kolon (başlık satırı {sp.header_row})")
            for c in sp.columns:
                extra = ""
                if c.dtype in ("tamsayı", "ondalık") and c.min is not None:
                    extra = f" [{c.min:,.2f} .. {c.max:,.2f}, ort {c.mean:,.2f}]"
                elif c.dtype == "tarih" and c.min:
                    extra = f" [{c.min} .. {c.max}]"
                lines.append(f"  - {c.name}: {c.dtype}, boş %{c.null_pct}, tekil {c.unique}{extra}  ör: {', '.join(c.samples)}")
            lines.append("")
        return "\n".join(lines)


# --------------------------------------------------------------------------- #
#  SheetAppender
# --------------------------------------------------------------------------- #
class SheetAppender:
    """Mevcut çalışma kitabına, diğer parçaları bayt bayt koruyarak biçimli yeni sayfa ekler."""

    def __init__(self, path: str | os.PathLike, backup: bool = True,
                 header_fill: str = "1F4E78", header_font_color: str = "FFFFFF",
                 number_format: str = "#,##0.00"):
        self.path = _check_path(path)
        self.backup = backup
        self.header_fill = header_fill.upper().removeprefix("#")
        self.header_font_color = header_font_color.upper().removeprefix("#")
        self.number_format = number_format

    # ---- risk
    def risk_report(self) -> dict[str, Any]:
        st = scan_structure(self.path)
        return {"openpyxl_safe": st.openpyxl_safe, "reasons": st.risk_reasons()}

    # ---- genel giriş
    def append_dataframe(self, df: pd.DataFrame, sheet_name: str, *, title: Optional[str] = None,
                         replace: bool = False, index: bool = False) -> str:
        return self.append_frames({sheet_name: df}, title=title, replace=replace, index=index)[0]

    def append_blocks(self, sheet_name: str, blocks: list[Any], *, replace: bool = False,
                      tab_color: Optional[str] = None) -> str:
        """Birden çok tabloyu/hücre kümesini tek sayfaya, verilen çapalara yerleştirir."""
        if not blocks:
            raise ValueError("En az bir blok gerekli")
        for b in blocks:
            if isinstance(b, Cells):
                continue
            if not isinstance(b.df, pd.DataFrame):
                raise TypeError(f"Block.df DataFrame olmalı, {type(b.df).__name__} geldi")
            if b.links:
                for cname, targets in b.links.items():
                    if cname not in b.df.columns:
                        raise KeyError(f"links kolonu tabloda yok: {cname!r}")
                    if len(targets) != len(b.df):
                        raise ValueError(f"links[{cname!r}] uzunluğu {len(targets)}, tablo {len(b.df)} satır")
        return self._inject({sheet_name: blocks}, title=None, replace=replace, index=False,
                            tab_color=tab_color)[0]

    def append_frames(self, frames: dict[str, pd.DataFrame], *, title: Optional[str] = None,
                      replace: bool = False, index: bool = False) -> list[str]:
        if not frames:
            raise ValueError("Eklenecek sayfa yok")
        for name, df in frames.items():
            if not isinstance(df, pd.DataFrame):
                raise TypeError(f"{name!r}: DataFrame bekleniyordu, {type(df).__name__} geldi")
        try:
            return self._inject(frames, title=title, replace=replace, index=index)
        except zipfile.BadZipFile as e:
            raise RuntimeError(f"{self.path.name} geçerli bir OOXML paketi değil: {e}") from e

    # ---- pandas mode='a' yolu (yalnızca düz veri dosyaları)
    def append_with_pandas(self, df: pd.DataFrame, sheet_name: str, force: bool = False) -> str:
        risk = self.risk_report()
        if not risk["openpyxl_safe"] and not force:
            raise RuntimeError("openpyxl aç-kaydet bu dosyada içerik silecek: " + "; ".join(risk["reasons"])
                               + " → append_dataframe() kullanın veya force=True verin")
        self._make_backup()
        from openpyxl import load_workbook
        from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
        with pd.ExcelWriter(self.path, engine="openpyxl", mode="a", if_sheet_exists="new") as w:
            df.to_excel(w, sheet_name=sheet_name[:31], index=False)
            final = w.sheets[list(w.sheets)[-1]].title
        wb = load_workbook(self.path)
        ws = wb[final]
        thin = Side(style="thin", color="BFBFBF")
        for c in ws[1]:
            c.font = Font(bold=True, color=self.header_font_color)
            c.fill = PatternFill("solid", fgColor=self.header_fill)
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            c.border = Border(thin, thin, thin, thin)
        for j, w_ in enumerate(self._column_widths(df, index=False), start=1):
            ws.column_dimensions[get_column_letter(j)].width = w_
        ws.freeze_panes = "A2"
        wb.save(self.path)
        return final

    # ---- iç: yedek
    def _make_backup(self) -> Optional[Path]:
        """İlk yedeği korur: var olan .bak üzerine YAZILMAZ, yoksa orijinal kaybolur."""
        if not self.backup:
            return None
        bak = self.path.with_suffix(self.path.suffix + ".bak")
        if bak.exists():
            log.info("Yedek zaten var, korunuyor: %s", bak.name)
            return bak
        shutil.copy2(self.path, bak)
        log.info("Yedek: %s", bak.name)
        return bak

    # ---- iç: paket düzeyi ekleme
    def _inject(self, frames: dict[str, Any], *, title: Optional[str], replace: bool, index: bool,
                tab_color: Optional[str] = None) -> list[str]:
        with zipfile.ZipFile(self.path) as z:
            infos = z.infolist()
            data = {i.filename: z.read(i.filename) for i in infos}

        req = ["[Content_Types].xml", "xl/workbook.xml", "xl/_rels/workbook.xml.rels", "xl/styles.xml"]
        missing = [r for r in req if r not in data]
        if missing:
            raise RuntimeError(f"Paket eksik parçalar içeriyor: {missing}")

        wb_xml = data["xl/workbook.xml"].decode("utf8")
        rels_xml = data["xl/_rels/workbook.xml.rels"].decode("utf8")
        ct_xml = data["[Content_Types].xml"].decode("utf8")
        styles_xml, xf = _inject_styles(data["xl/styles.xml"].decode("utf8"),
                                        self.header_fill, self.header_font_color, self.number_format)

        existing ={n: rid for n, rid in re.findall(r'<sheet\b[^>]*name="([^"]*)"[^>]*(?:r|\w+):id="([^"]+)"', wb_xml)}
        existing_names = {_unescape_attr(n) for n in existing}
        rid2t = dict(re.findall(r'Id="([^"]+)"[^>]*Target="([^"]+)"', rels_xml))
        sheet_idx = max([int(m) for m in re.findall(r"xl/worksheets/sheet(\d+)\.xml", "\n".join(data))] + [0])
        sheet_id = max([int(m) for m in re.findall(r'sheetId="(\d+)"', wb_xml)] + [0])
        rid_n = max([int(m) for m in re.findall(r'Id="rId(\d+)"', rels_xml)] + [0])

        final_names: list[str] = []
        new_parts: dict[str, bytes] = {}
        for raw_name, df in frames.items():
            name = _sanitize_sheet_name(raw_name)
            target_part = None
            if name in existing_names:
                if replace:
                    rid = next(r for n, r in existing.items() if _unescape_attr(n) == name)
                    part = "xl/" + rid2t[rid].lstrip("/").removeprefix("xl/")
                    relp = part.replace("worksheets/", "worksheets/_rels/") + ".rels"
                    if relp in data:
                        raise RuntimeError(f"{name!r} sayfası çizim/pivot içeriyor; üzerine yazılamaz")
                    target_part = part
                else:
                    name = _unique_name(name, existing_names)
            existing_names.add(name)

            if isinstance(df, list):
                xml = _build_composed_sheet_xml(df, xf, self._column_widths, tab_color=tab_color)
                body = next((b.df for b in df if isinstance(b, Block)), pd.DataFrame())
            else:
                body = df.reset_index() if index else df
                xml = _build_sheet_xml(body, xf, title=title, widths=self._column_widths(body, index=False))
            if target_part is None:
                sheet_idx += 1
                sheet_id += 1
                rid_n += 1
                target_part = f"xl/worksheets/sheet{sheet_idx}.xml"
                rels_xml = rels_xml.replace(
                    "</Relationships>",
                    f'<Relationship Id="rId{rid_n}" Type="{_REL_NS}/worksheet" Target="worksheets/sheet{sheet_idx}.xml"/></Relationships>')
                wb_xml = wb_xml.replace(
                    "</sheets>",
                    f'<sheet xmlns:r="{_REL_NS}" name="{_escape_attr(name)}" sheetId="{sheet_id}" r:id="rId{rid_n}"/></sheets>')
                if f'PartName="/{target_part}"' not in ct_xml:
                    ct_xml = ct_xml.replace("</Types>", f'<Override PartName="/{target_part}" ContentType="{_WS_CT}"/></Types>')
            new_parts[target_part] = xml.encode("utf8")
            final_names.append(name)
            log.info("Sayfa hazırlandı: %r (%d satır × %d kolon)", name, len(body), body.shape[1])

        data["xl/workbook.xml"] = wb_xml.encode("utf8")
        data["xl/_rels/workbook.xml.rels"] = rels_xml.encode("utf8")
        data["[Content_Types].xml"] = ct_xml.encode("utf8")
        data["xl/styles.xml"] = styles_xml.encode("utf8")
        data.update(new_parts)

        self._make_backup()
        fd, tmp = tempfile.mkstemp(suffix=self.path.suffix, dir=self.path.parent)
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
            os.replace(tmp, self.path)
        except Exception:
            if os.path.exists(tmp):
                os.remove(tmp)
            raise
        log.info("Yazıldı: %s ← %s", self.path.name, final_names)
        return final_names

    @staticmethod
    def _column_widths(df: pd.DataFrame, index: bool) -> list[float]:
        widths = []
        sample = df.head(500)
        for col in df.columns:
            lens = [len(str(col))] + [
                len(str(v.cached if isinstance(v, Formula) else v))
                for v in sample[col].tolist() if not _is_na(v)]
            widths.append(min(max(max(lens) * 1.15 + 2, 8), 60))
        return widths


# ---- yardımcı XML üreticiler ----------------------------------------------- #
def _escape_attr(s: str) -> str:
    return escape(s, {'"': "&quot;"})


def _unescape_attr(s: str) -> str:
    return s.replace("&quot;", '"').replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")


def _sanitize_sheet_name(name: str) -> str:
    n = _ILLEGAL_SHEET.sub("_", str(name)).strip().strip("'")
    n = n or "Sayfa"
    return n[:31]


def _unique_name(name: str, taken: set[str]) -> str:
    base = name[:27]
    k = 2
    while f"{base} ({k})" in taken:
        k += 1
    return f"{base} ({k})"


def _count_in_block(xml: str, block: str, child: str) -> int:
    m = re.search(rf"<{block}\b[^>]*>(.*?)</{block}>", xml, re.S)
    if not m:
        raise RuntimeError(f"styles.xml içinde <{block}> bulunamadı")
    return len(re.findall(rf"<{child}[\s/>]", m.group(1)))


def _append_children(xml: str, tag: str, children: str, add_count: int) -> str:
    m = re.search(rf"<{tag}\b[^>]*>", xml)
    if not m:
        raise RuntimeError(f"styles.xml içinde <{tag}> bulunamadı")
    open_tag = m.group(0)
    cm = re.search(r'count="(\d+)"', open_tag)
    if cm:
        new_open = open_tag.replace(cm.group(0), f'count="{int(cm.group(1)) + add_count}"')
        xml = xml.replace(open_tag, new_open, 1)
    close = f"</{tag}>"
    idx = xml.index(close)
    return xml[:idx] + children + xml[idx:]


def _inject_styles(xml: str, fill: str, font_color: str, num_fmt: str) -> tuple[str, dict[str, int]]:
    existing_ids = [int(x) for x in re.findall(r'<numFmt [^>]*numFmtId="(\d+)"', xml)]
    fmt_num = max([163] + existing_ids) + 1
    fmt_date = fmt_num + 1
    fmt_money, fmt_money0 = fmt_date + 1, fmt_date + 2
    fmt_mn, fmt_mr = fmt_date + 3, fmt_date + 4
    fmt_dtime = fmt_date + 5
    numfmts = (f'<numFmt numFmtId="{fmt_num}" formatCode="{_escape_attr(num_fmt)}"/>'
               f'<numFmt numFmtId="{fmt_date}" formatCode="dd.mm.yyyy"/>'
               f'<numFmt numFmtId="{fmt_money}" formatCode="#,##0.00\\ &quot;₺&quot;"/>'
               f'<numFmt numFmtId="{fmt_money0}" formatCode="#,##0\\ &quot;₺&quot;"/>'
               f'<numFmt numFmtId="{fmt_mn}" formatCode="#,##0.0,,\\ &quot;Mn ₺&quot;"/>'
               f'<numFmt numFmtId="{fmt_mr}" formatCode="#,##0.00,,,\\ &quot;Mr ₺&quot;"/>'
               f'<numFmt numFmtId="{fmt_dtime}" formatCode="dd.mm.yyyy\\ hh:mm"/>')
    if re.search(r"<numFmts\b", xml):
        xml = _append_children(xml, "numFmts", numfmts, 7)
    else:
        i = xml.index("<fonts")
        xml = xml[:i] + f'<numFmts count="7">{numfmts}</numFmts>' + xml[i:]

    font_id = _count_in_block(xml, "fonts", "font")
    xml = _append_children(xml, "fonts",
        f'<font><b/><sz val="11"/><color rgb="FF{font_color}"/><name val="Calibri"/></font>'
        f'<font><b/><sz val="13"/><color rgb="FF{fill}"/><name val="Calibri"/></font>'
        f'<font><u/><sz val="11"/><color rgb="FF0563C1"/><name val="Calibri"/></font>'
        f'<font><b/><sz val="11"/><color rgb="FF{fill}"/><name val="Calibri"/></font>'
        f'<font><b/><sz val="12"/><color rgb="FF{font_color}"/><name val="Calibri"/></font>'
        # 5: koyu kalın 12 pt (sarı düğme üstüne)
        f'<font><b/><sz val="12"/><color rgb="FF262626"/><name val="Calibri"/></font>', 6)
    fill_id = _count_in_block(xml, "fills", "fill")
    solid = lambda rgb: f'<fill><patternFill patternType="solid"><fgColor rgb="FF{rgb}"/><bgColor indexed="64"/></patternFill></fill>'  # noqa: E731
    xml = _append_children(xml, "fills",
        solid(fill) + solid("F2F6FA") + solid(INPUT_FILL) + solid("F2F2F2")
        # 4-11: renkli düğme / bant dolguları (mavi, yeşil, turuncu, camgöbeği, mor, gri, sarı, kırmızı)
        + "".join(solid(c) for c in BUTTON_COLORS.values()), 4 + len(BUTTON_COLORS))
    border_id = _count_in_block(xml, "borders", "border")
    side = '<color rgb="FFBFBFBF"/>'
    xml = _append_children(xml, "borders",
        f'<border><left style="thin">{side}</left><right style="thin">{side}</right>'
        f'<top style="thin">{side}</top><bottom style="thin">{side}</bottom><diagonal/></border>', 1)

    base = _count_in_block(xml, "cellXfs", "xf")
    xfs = (
        f'<xf numFmtId="0" fontId="{font_id}" fillId="{fill_id}" borderId="{border_id}" xfId="0" '
        f'applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1">'
        f'<alignment horizontal="center" vertical="center" wrapText="1"/></xf>'
        f'<xf numFmtId="0" fontId="0" fillId="0" borderId="{border_id}" xfId="0" applyBorder="1"/>'
        f'<xf numFmtId="{fmt_num}" fontId="0" fillId="0" borderId="{border_id}" xfId="0" applyNumberFormat="1" applyBorder="1"/>'
        f'<xf numFmtId="3" fontId="0" fillId="0" borderId="{border_id}" xfId="0" applyNumberFormat="1" applyBorder="1"/>'
        f'<xf numFmtId="{fmt_date}" fontId="0" fillId="0" borderId="{border_id}" xfId="0" applyNumberFormat="1" applyBorder="1"/>'
        f'<xf numFmtId="0" fontId="{font_id + 1}" fillId="0" borderId="0" xfId="0" applyFont="1"/>'
        f'<xf numFmtId="0" fontId="{font_id + 2}" fillId="0" borderId="{border_id}" xfId="0" '
        f'applyFont="1" applyBorder="1"/>'
        f'<xf numFmtId="0" fontId="{font_id + 3}" fillId="{fill_id + 1}" borderId="{border_id}" xfId="0" '
        f'applyFont="1" applyFill="1" applyBorder="1"/>'
        f'<xf numFmtId="{fmt_money}" fontId="0" fillId="0" borderId="{border_id}" xfId="0" '
        f'applyNumberFormat="1" applyBorder="1"/>'
        f'<xf numFmtId="{fmt_money0}" fontId="0" fillId="0" borderId="{border_id}" xfId="0" '
        f'applyNumberFormat="1" applyBorder="1"/>'
        f'<xf numFmtId="{fmt_mn}" fontId="0" fillId="0" borderId="{border_id}" xfId="0" '
        f'applyNumberFormat="1" applyBorder="1"/>'
        f'<xf numFmtId="{fmt_mr}" fontId="0" fillId="0" borderId="{border_id}" xfId="0" '
        f'applyNumberFormat="1" applyBorder="1"/>'
        # 12-15: yüzde, sarı girdi (yüzde / tarih / tutar) — girdi hücreleri KİLİTSİZ (sayfa korumasında yazılabilir)
        f'<xf numFmtId="10" fontId="0" fillId="0" borderId="{border_id}" xfId="0" '
        f'applyNumberFormat="1" applyBorder="1"/>'
        f'<xf numFmtId="10" fontId="0" fillId="{fill_id + 2}" borderId="{border_id}" xfId="0" '
        f'applyNumberFormat="1" applyFill="1" applyBorder="1" applyProtection="1"><protection locked="0"/></xf>'
        f'<xf numFmtId="{fmt_date}" fontId="0" fillId="{fill_id + 2}" borderId="{border_id}" xfId="0" '
        f'applyNumberFormat="1" applyFill="1" applyBorder="1" applyProtection="1"><protection locked="0"/></xf>'
        f'<xf numFmtId="{fmt_money}" fontId="0" fillId="{fill_id + 2}" borderId="{border_id}" xfId="0" '
        f'applyNumberFormat="1" applyFill="1" applyBorder="1" applyProtection="1"><protection locked="0"/></xf>'
        # 16-17: kaydırılan metin (not), kalın para (toplam)
        f'<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1">'
        f'<alignment vertical="top" wrapText="1"/></xf>'
        f'<xf numFmtId="{fmt_money}" fontId="{font_id + 3}" fillId="{fill_id + 1}" borderId="{border_id}" xfId="0" '
        f'applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1"/>'
        # 18-19: sarı girdi — metin (@: "2026-3" gibi kodlar tarihe dönmesin) ve tamsayı (kilitsiz)
        f'<xf numFmtId="49" fontId="0" fillId="{fill_id + 2}" borderId="{border_id}" xfId="0" '
        f'applyNumberFormat="1" applyFill="1" applyBorder="1" applyProtection="1"><protection locked="0"/></xf>'
        f'<xf numFmtId="1" fontId="0" fillId="{fill_id + 2}" borderId="{border_id}" xfId="0" '
        f'applyNumberFormat="1" applyFill="1" applyBorder="1" applyProtection="1"><protection locked="0"/></xf>'
        # 20-24: formülle dolan (elle yazılmayan) hücreler — açık gri
        f'<xf numFmtId="{fmt_money}" fontId="0" fillId="{fill_id + 3}" borderId="{border_id}" xfId="0" '
        f'applyNumberFormat="1" applyFill="1" applyBorder="1"/>'
        f'<xf numFmtId="{fmt_date}" fontId="0" fillId="{fill_id + 3}" borderId="{border_id}" xfId="0" '
        f'applyNumberFormat="1" applyFill="1" applyBorder="1"/>'
        f'<xf numFmtId="3" fontId="0" fillId="{fill_id + 3}" borderId="{border_id}" xfId="0" '
        f'applyNumberFormat="1" applyFill="1" applyBorder="1"/>'
        f'<xf numFmtId="0" fontId="0" fillId="{fill_id + 3}" borderId="{border_id}" xfId="0" '
        f'applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>'
        f'<xf numFmtId="10" fontId="0" fillId="{fill_id + 3}" borderId="{border_id}" xfId="0" '
        f'applyNumberFormat="1" applyFill="1" applyBorder="1"/>'
        # 25: sarı girdi — tarih ve saat (kilitsiz)
        f'<xf numFmtId="{fmt_dtime}" fontId="0" fillId="{fill_id + 2}" borderId="{border_id}" xfId="0" '
        f'applyNumberFormat="1" applyFill="1" applyBorder="1" applyProtection="1"><protection locked="0"/></xf>'
        # 26: kenarlıklı kaydırmalı metin (kılavuz tabloları)
        f'<xf numFmtId="0" fontId="0" fillId="0" borderId="{border_id}" xfId="0" applyBorder="1" applyAlignment="1">'
        f'<alignment vertical="top" wrapText="1"/></xf>'
        # 27-28: gezinme düğmesi (köprülü hücre) — koyu / açık
        f'<xf numFmtId="0" fontId="{font_id + 4}" fillId="{fill_id}" borderId="{border_id}" xfId="0" '
        f'applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1">'
        f'<alignment horizontal="center" vertical="center"/></xf>'
        f'<xf numFmtId="0" fontId="{font_id + 3}" fillId="{fill_id + 1}" borderId="{border_id}" xfId="0" '
        f'applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1">'
        f'<alignment horizontal="center" vertical="center"/></xf>'
        # 29..: renkli düğme / bant (btn_<renk>): kalın 12 pt, ortalı, kaydırmalı; sarıda koyu yazı
        + "".join(
            f'<xf numFmtId="0" fontId="{font_id + (5 if name == "btn_yellow" else 4)}" fillId="{fill_id + 4 + k}" '
            f'borderId="{border_id}" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1">'
            f'<alignment horizontal="center" vertical="center" wrapText="1"/></xf>'
            for k, name in enumerate(BUTTON_COLORS))
        # son: formülle dolan metin, sağa yaslı (TAŞINMAZ KARTI değerleri)
        + f'<xf numFmtId="0" fontId="0" fillId="{fill_id + 3}" borderId="{border_id}" xfId="0" '
        f'applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="center" wrapText="1"/></xf>'
        # son: sarı girdi — SARMALANAN metin (uzun açıklama/not girdileri; kilitsiz). 25.09.2026:
        # in_text sarmalamadığı için uzun açıklamalı girdiler kırpılıyordu.
        + f'<xf numFmtId="49" fontId="0" fillId="{fill_id + 2}" borderId="{border_id}" xfId="0" '
        f'applyNumberFormat="1" applyFill="1" applyBorder="1" applyAlignment="1" applyProtection="1">'
        f'<alignment vertical="top" wrapText="1"/><protection locked="0"/></xf>'
    )
    xml = _append_children(xml, "cellXfs", xfs, STYLE_BLOCK)
    keys = {"header": base, "text": base + 1, "num": base + 2, "int": base + 3, "date": base + 4,
            "title": base + 5, "link": base + 6, "sub": base + 7, "money": base + 8,
            "money0": base + 9, "money_mn": base + 10, "money_mr": base + 11,
            "pct": base + 12, "in_pct": base + 13, "in_date": base + 14, "in_money": base + 15,
            "wrap": base + 16, "total": base + 17, "in_text": base + 18, "in_int": base + 19,
            "calc_money": base + 20, "calc_date": base + 21, "calc_int": base + 22,
            "calc_text": base + 23, "calc_pct": base + 24, "in_datetime": base + 25, "wrap_box": base + 26,
            "button": base + 27, "button_light": base + 28}
    for k, name in enumerate(BUTTON_COLORS):
        keys[name] = base + 29 + k
    keys["calc_text_r"] = base + 29 + len(BUTTON_COLORS)
    keys["in_wrap"] = base + 29 + len(BUTTON_COLORS) + 1
    return xml, keys


def _cell_xml(ref: str, v: Any, xf: dict[str, int]) -> str:
    if isinstance(v, Formula):
        c = v.cached
        body = f"<f>{escape(v.f)}</f>"
        if isinstance(c, bool):
            return f'<c r="{ref}" s="{xf["text"]}" t="b">{body}<v>{int(c)}</v></c>'
        if isinstance(c, (int, float)) and not isinstance(c, bool):
            style = xf["int"] if float(c).is_integer() and abs(c) < 1e15 else xf["num"]
            return f'<c r="{ref}" s="{style}">{body}<v>{repr(float(c) if not float(c).is_integer() else int(c))}</v></c>'
        if c is None:
            return f'<c r="{ref}" s="{xf["text"]}">{body}</c>'
        s = _ILLEGAL_XML.sub("", str(c))[:32767]
        return f'<c r="{ref}" s="{xf["text"]}" t="str">{body}<v>{escape(s)}</v></c>'
    if _is_na(v):
        return ""
    if isinstance(v, np.generic):
        v = v.item()
    if isinstance(v, bool):
        return f'<c r="{ref}" s="{xf["text"]}" t="b"><v>{int(v)}</v></c>'
    if isinstance(v, (int, float)):
        if isinstance(v, float) and (np.isnan(v) or np.isinf(v)):
            return ""
        style = xf["int"] if float(v).is_integer() and abs(v) < 1e15 else xf["num"]
        return f'<c r="{ref}" s="{style}"><v>{repr(v)}</v></c>'
    if isinstance(v, (pd.Timestamp, dt.datetime, dt.date)):
        d = v.to_pydatetime() if isinstance(v, pd.Timestamp) else v
        if isinstance(d, dt.date) and not isinstance(d, dt.datetime):
            d = dt.datetime(d.year, d.month, d.day)
        if d.tzinfo is not None:
            d = d.replace(tzinfo=None)
        serial = (d - _EXCEL_EPOCH).total_seconds() / 86400
        return f'<c r="{ref}" s="{xf["date"]}"><v>{serial}</v></c>'
    s = _ILLEGAL_XML.sub("", str(v))[:32767]
    return f'<c r="{ref}" s="{xf["text"]}" t="inlineStr"><is><t xml:space="preserve">{escape(s)}</t></is></c>'


def _build_composed_sheet_xml(blocks: list["Block"], xf: dict[str, int], width_fn, *,
                              tab_color: Optional[str] = None) -> str:
    """Birden çok tabloyu tek sayfaya yerleştirir; hücre haritası kurup satırları tek seferde yazar."""
    from openpyxl.utils.cell import coordinate_to_tuple

    cells: dict[tuple[int, int], str] = {}
    links: list[tuple[str, str]] = []
    widths: dict[int, float] = {}
    merges: list[str] = []
    heights: dict[int, float] = {}
    freeze: Optional[str] = None
    max_r = max_c = 1

    def put(r: int, c: int, xml_frag: str) -> None:
        nonlocal max_r, max_c
        cells[(r, c)] = xml_frag
        max_r, max_c = max(max_r, r), max(max_c, c)

    for b in blocks:
        if isinstance(b, Cells):
            for coord, v in b.values.items():
                r, c = coordinate_to_tuple(coord)
                key = b.styles.get(coord)
                if coord in b.links:
                    s = _ILLEGAL_XML.sub("", "" if _is_na(v) else str(v))[:32767]
                    lk = xf[key] if key in xf else xf["link"]      # düğme vb. için açık stil, yoksa mavi altı çizili
                    put(r, c, f'<c r="{coord}" s="{lk}" t="inlineStr">'
                              f'<is><t xml:space="preserve">{escape(s)}</t></is></c>')
                    links.append((coord, b.links[coord]))
                elif key and key in xf and not isinstance(v, (int, float, Formula, dt.date, pd.Timestamp)):
                    s = _ILLEGAL_XML.sub("", "" if _is_na(v) else str(v))[:32767]
                    put(r, c, f'<c r="{coord}" s="{xf[key]}" t="inlineStr">'
                              f'<is><t xml:space="preserve">{escape(s)}</t></is></c>')
                else:
                    frag = _cell_xml(coord, v, xf)
                    if frag:
                        if key and key in xf:
                            frag = re.sub(r's="\d+"', f's="{xf[key]}"', frag, count=1)
                        put(r, c, frag)
            for col, w in b.widths.items():
                ci_ = coordinate_to_tuple(f"{col}1")[1]
                widths[ci_] = max(widths.get(ci_, 0), w)
            merges.extend(b.merges)
            heights.update(b.heights)
            freeze = b.freeze or freeze
            continue
        r0, c0 = coordinate_to_tuple(b.anchor)
        df = b.df
        r = r0
        if b.title:
            put(r, c0, f'<c r="{get_column_letter(c0)}{r}" s="{xf["title"]}" t="inlineStr">'
                       f'<is><t xml:space="preserve">{escape(_ILLEGAL_XML.sub("", str(b.title)))}</t></is></c>')
            r += 1
        for j, cname in enumerate(df.columns):
            put(r, c0 + j, f'<c r="{get_column_letter(c0 + j)}{r}" s="{xf["header"]}" t="inlineStr">'
                           f'<is><t xml:space="preserve">{escape(_ILLEGAL_XML.sub("", str(cname)))}</t></is></c>')
        r += 1
        link_idx = {cn: list(tg) for cn, tg in (b.links or {}).items()}
        for i, rec in enumerate(df.itertuples(index=False, name=None)):
            for j, v in enumerate(rec):
                col = c0 + j
                ref = f"{get_column_letter(col)}{r}"
                cname = df.columns[j]
                target = link_idx.get(cname, [None] * len(df))[i] if cname in link_idx else None
                if target:
                    s = _ILLEGAL_XML.sub("", "" if _is_na(v) else str(v))[:32767]
                    put(r, col, f'<c r="{ref}" s="{xf["link"]}" t="inlineStr">'
                                f'<is><t xml:space="preserve">{escape(s)}</t></is></c>')
                    links.append((ref, target))
                else:
                    frag = _cell_xml(ref, v, xf)
                    if frag:
                        put(r, col, frag)
            r += 1
        if b.note:
            put(r, c0, f'<c r="{get_column_letter(c0)}{r}" s="{xf["text"]}" t="inlineStr">'
                       f'<is><t xml:space="preserve">{escape(_ILLEGAL_XML.sub("", str(b.note)))}</t></is></c>')
            r += 1
        for j, w in enumerate(width_fn(df, index=False)):
            widths[c0 + j] = max(widths.get(c0 + j, 0), w)

    by_row: dict[int, list[int]] = {}
    for r2, cc in cells:
        by_row.setdefault(r2, []).append(cc)
    rows_xml = []
    for rr in sorted(set(by_row) | set(heights)):
        frags = "".join(cells[(rr, cc)] for cc in sorted(by_row.get(rr, [])))
        ht = f' ht="{heights[rr]:.2f}" customHeight="1"' if rr in heights else ""
        rows_xml.append(f'<row r="{rr}"{ht}>{frags}</row>')

    cols_xml = "".join(
        f'<col min="{c}" max="{c}" width="{w:.2f}" customWidth="1"/>'
        for c, w in sorted(widths.items()))
    hyper = ""
    if links:
        hyper = "<hyperlinks>" + "".join(
            f'<hyperlink ref="{ref}" location="{_escape_attr(t)}" display="{_escape_attr(t)}"/>'
            for ref, t in links) + "</hyperlinks>"
    merge_xml = ""
    if merges:
        merge_xml = (f'<mergeCells count="{len(merges)}">'
                     + "".join(f'<mergeCell ref="{m}"/>' for m in merges) + "</mergeCells>")
    tab = f'<sheetPr><tabColor rgb="FF{tab_color.upper().removeprefix("#")}"/></sheetPr>' if tab_color else ""
    view = '<sheetView showGridLines="0" workbookViewId="0"/>'
    if freeze:
        fr, fc = coordinate_to_tuple(freeze)
        split = (f' xSplit="{fc - 1}"' if fc > 1 else "") + (f' ySplit="{fr - 1}"' if fr > 1 else "")
        pane = ("bottomRight" if fr > 1 and fc > 1 else "bottomLeft" if fr > 1 else "topRight")
        view = (f'<sheetView showGridLines="0" workbookViewId="0">'
                f'<pane{split} topLeftCell="{freeze}" activePane="{pane}" state="frozen"/>'
                f'<selection pane="{pane}" activeCell="{freeze}" sqref="{freeze}"/></sheetView>')
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        f'xmlns:r="{_REL_NS}">{tab}'
        f'<dimension ref="A1:{get_column_letter(max_c)}{max_r}"/>'
        f'<sheetViews>{view}</sheetViews>'
        '<sheetFormatPr defaultRowHeight="15"/>'
        f'<cols>{cols_xml}</cols>'
        f'<sheetData>{"".join(rows_xml)}</sheetData>'
        f'{merge_xml}{hyper}'
        '<pageMargins left="0.7" right="0.7" top="0.75" bottom="0.75" header="0.3" footer="0.3"/>'
        '</worksheet>'
    )


def _build_sheet_xml(df: pd.DataFrame, xf: dict[str, int], *, title: Optional[str], widths: list[float]) -> str:
    ncols = max(df.shape[1], 1)
    last_col = get_column_letter(ncols)
    rows: list[str] = []
    r = 1
    if title:
        rows.append(f'<row r="{r}" ht="22" customHeight="1">'
                    f'<c r="A{r}" s="{xf["title"]}" t="inlineStr"><is><t>{escape(str(title))}</t></is></c></row>')
        r += 2
    header_row = r
    cells = "".join(
        f'<c r="{get_column_letter(j)}{r}" s="{xf["header"]}" t="inlineStr"><is><t xml:space="preserve">{escape(_ILLEGAL_XML.sub("", str(c)))}</t></is></c>'
        for j, c in enumerate(df.columns, start=1))
    rows.append(f'<row r="{r}" ht="30" customHeight="1">{cells}</row>')
    r += 1
    for rec in df.itertuples(index=False, name=None):
        cells = "".join(_cell_xml(f"{get_column_letter(j)}{r}", v, xf) for j, v in enumerate(rec, start=1))
        rows.append(f'<row r="{r}">{cells}</row>')
        r += 1
    last_row = r - 1
    cols = "".join(f'<col min="{j}" max="{j}" width="{w:.2f}" customWidth="1"/>' for j, w in enumerate(widths, start=1))
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        f'xmlns:r="{_REL_NS}">'
        f'<dimension ref="A1:{last_col}{last_row}"/>'
        '<sheetViews><sheetView workbookViewId="0">'
        f'<pane ySplit="{header_row}" topLeftCell="A{header_row + 1}" activePane="bottomLeft" state="frozen"/>'
        f'<selection pane="bottomLeft" activeCell="A{header_row + 1}" sqref="A{header_row + 1}"/>'
        '</sheetView></sheetViews>'
        '<sheetFormatPr defaultRowHeight="15"/>'
        f'<cols>{cols}</cols>'
        f'<sheetData>{"".join(rows)}</sheetData>'
        f'<autoFilter ref="A{header_row}:{last_col}{max(last_row, header_row)}"/>'
        '<pageMargins left="0.7" right="0.7" top="0.75" bottom="0.75" header="0.3" footer="0.3"/>'
        '</worksheet>'
    )


# --------------------------------------------------------------------------- #
#  Görevler
# --------------------------------------------------------------------------- #
def _resolve_task(text: Optional[str]) -> str:
    t = _norm(text or "profil")
    if "pivot" in t:
        return "pivot"
    if any(k in t for k in ("istatistik", "describe", "tanımlayıcı")):
        return "describe"
    if any(k in t for k in ("yapı", "structure", "liste", "list")):
        return "list"
    return "profile"


def _split(s: Optional[str]) -> list[str]:
    return [x.strip() for x in s.split(",")] if s else []


def _pick_columns(df: pd.DataFrame, wanted: list[str]) -> list[str]:
    cols = list(df.columns)
    out = []
    for w in wanted:
        hit = next((c for c in cols if _norm(str(c)) == _norm(w)), None) or \
              next((c for c in cols if _norm(w) in _norm(str(c))), None)
        if hit is None:
            raise KeyError(f"Kolon bulunamadı: {w!r}. Mevcut: {cols}")
        out.append(hit)
    return out


def run_task(path: str, task: str, *, sheet: Optional[str], index: list[str], columns: list[str],
             values: list[str], agg: str, out_sheet: Optional[str], dry_run: bool, replace: bool,
             backup: bool) -> pd.DataFrame | dict[str, pd.DataFrame] | None:
    reader = DeepReader(path)
    if task == "list":
        print(reader.report())
        return None

    if task == "profile":
        frames = {out_sheet or "VERİ PROFİLİ": reader.profile_frame(), "YAPI ÖZETİ": reader.structure_frame()}
    elif task == "describe":
        names = [sheet] if sheet else reader.sheet_names()
        rows = []
        for s in names:
            df = reader.read_sheet(s)
            num = df.apply(pd.to_numeric, errors="coerce")
            num = num.loc[:, num.notna().any()]
            if num.empty:
                continue
            d = num.describe().T.reset_index().rename(columns={"index": "Kolon"})
            d.insert(0, "Sayfa", s)
            rows.append(d)
        if not rows:
            raise RuntimeError("Sayısal kolon bulunamadı")
        frames = {out_sheet or "İSTATİSTİK": pd.concat(rows, ignore_index=True)}
    elif task == "pivot":
        if not sheet:
            raise ValueError("pivot için --sheet gerekli")
        if not index or not values:
            raise ValueError("pivot için --index ve --values gerekli")
        df = reader.read_sheet(sheet)
        idx, vals = _pick_columns(df, index), _pick_columns(df, values)
        cols = _pick_columns(df, columns) if columns else None
        for v in vals:
            df[v] = pd.to_numeric(df[v], errors="coerce") if agg != "count" else df[v]
        pv = pd.pivot_table(df, index=idx, columns=cols, values=vals, aggfunc=agg,
                            margins=True, margins_name="Genel Toplam", fill_value=0)
        if isinstance(pv.columns, pd.MultiIndex):
            pv.columns = [" | ".join(str(x) for x in t if str(x)) for t in pv.columns]
        pv = pv.reset_index()
        frames = {out_sheet or f"PIVOT {sheet}"[:31]: pv}
    else:
        raise ValueError(f"Bilinmeyen görev: {task}")

    for name, df in frames.items():
        print(f"\n=== {name} ({len(df)} satır × {df.shape[1]} kolon) ===")
        with pd.option_context("display.max_columns", 20, "display.width", 200):
            print(df.head(25).to_string(index=False))
    if dry_run:
        print("\n[dry-run] dosyaya yazılmadı")
        return frames

    app = SheetAppender(path, backup=backup)
    written = app.append_frames(frames, replace=replace)
    print(f"\nEklendi → {Path(path).name}: {written}")
    return frames


def main(argv: Optional[list[str]] = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Excel Analiz ve İşleme Motoru")
    ap.add_argument("file", help="Girdi .xlsx/.xlsm dosyası")
    ap.add_argument("--task", default="profil", help='Görev: "profil" | "pivot" | "istatistik" | "yapı"')
    ap.add_argument("--list", action="store_true", help="Yalnızca yapı + profil raporunu yazdır, dosyaya yazma")
    ap.add_argument("--sheet", help="Kaynak sayfa adı")
    ap.add_argument("--index", help="Pivot satır alanları (virgülle)")
    ap.add_argument("--columns", help="Pivot sütun alanları (virgülle)")
    ap.add_argument("--values", help="Pivot değer alanları (virgülle)")
    ap.add_argument("--agg", default="sum", help="Pivot toplama fonksiyonu: sum|count|mean|min|max")
    ap.add_argument("--out-sheet", help="Yazılacak sayfa adı")
    ap.add_argument("--replace", action="store_true", help="Aynı adlı (çizimsiz) sayfanın üzerine yaz")
    ap.add_argument("--dry-run", action="store_true", help="Sonucu göster, dosyaya yazma")
    ap.add_argument("--no-backup", action="store_true", help=".bak yedeği alma")
    ap.add_argument("--json", action="store_true", help="Yapı taramasını JSON olarak bas")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args(argv)

    logging.basicConfig(level=logging.DEBUG if a.verbose else logging.INFO,
                        format="%(levelname)s %(message)s", stream=sys.stderr)
    try:
        if a.json:
            print(json.dumps(asdict(scan_structure(a.file)), ensure_ascii=False, indent=2, default=str))
            return 0
        task = "list" if a.list else _resolve_task(a.task)
        run_task(a.file, task, sheet=a.sheet, index=_split(a.index), columns=_split(a.columns),
                 values=_split(a.values), agg=a.agg, out_sheet=a.out_sheet, dry_run=a.dry_run,
                 replace=a.replace, backup=not a.no_backup)
        return 0
    except (FileNotFoundError, ValueError, KeyError, RuntimeError) as e:
        log.error("%s", e)
        return 1
    except Exception:  # noqa: BLE001
        log.exception("Beklenmeyen hata")
        return 2


if __name__ == "__main__":
    sys.exit(main())
