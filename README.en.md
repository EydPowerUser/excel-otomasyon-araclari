<p align="center">
  <img src="docs/banner.jpg" alt="Excel Automation Tools" width="860">
</p>

<p align="center">
  <a href="README.md">Türkçe</a> · <b>English</b> · <a href="README.zh-CN.md">简体中文</a>
</p>

# Excel automation tools

[![License: MIT](https://img.shields.io/badge/license-MIT-2e7d32.svg)](LICENSE)
![Platform: Windows](https://img.shields.io/badge/platform-Windows-555555.svg)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-555555.svg)
![PowerShell 7](https://img.shields.io/badge/powershell-7-555555.svg)

Small tools that write to Excel workbooks without destroying what is already in them, verify the
result in real Excel, and handle VBA modules safely. Each one was written after a real failure on a
real job, and each solves one problem.

This page is a translation of the Turkish [README.md](README.md), which is the reference version.
Code comments, console messages and the sample workbook are in Turkish.

## The problem

Opening a workbook with openpyxl and saving it deletes everything the library does not model: shapes
linked to cells, pivot tables, map charts, external links. The workbook still opens without an error,
so the loss is often noticed days later.

The engine here does not open and rewrite the workbook. It adds the new sheet to the file's zip
package and leaves the existing sheet, shape and chart parts alone; only the registry parts
(`workbook.xml`, relationships, content types, styles) are updated. Measured on the sample workbook in
this repository:

| | parts | sheets | drawings | shapes | cell-linked shapes |
|---|---:|---:|---:|---:|---:|
| Source workbook | 14 | 2 | 1 | 2 | 1 |
| Open and save with openpyxl | 10 | 2 | 0 | 0 | 0 |
| Add two sheets with `excel_motoru.py` | 16 | 4 | 1 | 2 | 1 |

You can reproduce the table on your own machine: `python ornekler/openpyxl_kayip_testi.py`

## Quick start

```
git clone https://github.com/EydPowerUser/excel-otomasyon-araclari.git
cd excel-otomasyon-araclari
python -m pip install -r requirements.txt

python ornekler/openpyxl_kayip_testi.py
copy ornekler\ornek_envanter.xlsx deneme.xlsx
python 01-excel-motoru/excel_motoru.py deneme.xlsx --task "profil"
pwsh -File 04-dogrulama/xlcalc.ps1 -File deneme.xlsx -Out deneme.json
```

The third command adds the sheets `VERİ PROFİLİ` (data profile) and `YAPI ÖZETİ` (structure summary)
to `deneme.xlsx` and leaves a `deneme.xlsx.bak` backup next to it. The fourth opens the workbook in
real Excel, recalculates it from scratch and writes the result to `deneme.json`; you should see
`"opened": true`, and every sheet under `errors` should be empty.

Use `--dry-run` to see the result without writing to the file, and
`python 01-excel-motoru/excel_motoru.py --help` for the other tasks and options.

## Requirements

- Windows and desktop Excel (the `.ps1` scripts drive Excel through COM)
- Python 3.10 or later
- PowerShell 7 (`pwsh`)
- Node.js, to test the workflow scripts

Most of the Python tools run without Excel; Excel is needed only for the verification and layout scripts.

## Tools

### 01-excel-motoru (engine)

| Tool | What it does |
|---|---|
| `excel_motoru.py` | Produces a profile, statistics, a pivot or a structure summary of a workbook and adds the result to the same workbook as a new sheet. |
| `sil_sayfa.py` | Deletes a sheet together with its leftovers in the package. |
| `kosullu_temizle.py` | Finds dead conditional formatting rules that contain `#REF!`. |
| `cache_dogrula.py` | Compares the values written to the file with the values Excel calculates, cell by cell. |
| `tablolar.py` | Builds Excel Tables at package level. |
| `kartlar.py` | Builds card shapes with hyperlinks. |

### 02-gorunum (layout)

| Tool | What it does |
|---|---|
| `duzen.py` | Builds boxed tables and computes column widths from the content. |
| `tasma_kontrol.ps1` | Finds numbers that do not fit, text that overflows and shapes that overlap, by having real Excel measure them. |
| `sayfa_pdf.ps1` | Prints a given range of a sheet to PDF for visual inspection. |
| `sunum_gorsel_kontrol.ps1` | Exports every slide of a presentation to PNG for visual inspection (needs PowerPoint). |

### 03-vba

| Tool | What it does |
|---|---|
| `lint_vba.py` | Checks `.bas` files for compile errors before they are imported. A compile error locks Excel in the code editor, so this check runs first. |
| `turkce_sozluk.py` | Converts labels typed in ASCII to correct Turkish letters. |
| `sertifika_olustur.ps1`, `IMZALAMA.md` | Create a certificate for signing macros and describe the steps. |

### 04-dogrulama (verification)

| Tool | What it does |
|---|---|
| `xlcalc.ps1` | Opens the workbook without repair, recalculates everything, counts formula errors per sheet and, on request, follows each hyperlink. |
| `makro_egzersiz.ps1` | Runs every parameterless macro on a copy and looks for runtime errors. |
| `yazim_kontrol.py` | Looks for Turkish words with broken letters (uses `turkce_kelimeler.json`). |
| `excel_kaydet.ps1` | Opens the workbook in Excel, recalculates and saves it. |

### 05-pano-harita (dashboards and maps)

| Tool | What it does |
|---|---|
| `dashboard_cloner.py` | Clones a dashboard with its shapes, charts and media into another workbook and redirects the references to the new workbook. |
| `turkey_map.py` | Draws an offline vector map of Turkey from province boundaries. |
| `pano_pptx_olc.py` | Measures at package level whether a generated presentation really carries the dashboard. |

### 07-ajan-panelleri (agent workflows)

Multi-agent workflow scripts for the Claude Code `Workflow` tool: design, review, source analysis,
model patching, document production, and produce-review-repair. `wf_denetle.mjs` and `wf_calistir.mjs`
test these scripts without calling any agent:

```
cd 07-ajan-panelleri
node wf_denetle.mjs .
node wf_calistir.mjs
```

Both commands should end with `TOPLAM HATA: 0` (total errors: 0).

### ornekler (samples) and KURALLAR.md

`ornekler/` holds a synthetic inventory workbook with 12 records, the scripts that build it and the
engine's output. `ornek_dosya_uret.py` builds the workbook from scratch; `ornek_sekil_ekle.ps1` adds
the cell-linked shape. `KURALLAR.md` is the set of working rules followed when doing Excel and VBA
work with an AI assistant (in Turkish).

## Design principles

All the tools follow the same few rules.

1. Do not touch what exists. New content is added to the package; the workbook is not rewritten.
2. Back up first. A `.bak` is taken before writing; an existing `.bak` is never overwritten, so the
   first backup stays the true original. The write goes to a temporary file and is moved into place in
   one step.
3. Do not overwrite. If a sheet name is taken, the new sheet gets a numeric suffix; `--replace` works
   only when asked for explicitly.
4. Ask Excel. "The file opens" is not evidence. Evidence is the workbook opening in real Excel without
   repair, recalculating from scratch and coming out of the error scan clean.
5. A step that could not be measured has not passed. If a check could not run, the result is "not
   measured", not "passed".

## Known limitations

- The tools were developed with Turkish Excel and Turkish sheet names. Comments and messages are in Turkish.
- A few files keep the sheet names of the workbook they were first written for as default values (the
  card list in `kartlar.py`, the dashboard names in `tasma_kontrol.ps1`). Change them for your own workbook.
- `turkey_map.py` reads province boundaries from a GeoJSON file that is not in this repository. Any
  open dataset with the boundaries of the 81 provinces will do.
- There is no automated test suite. Every tool was verified by hand in real Excel.

## Contributing

Bug reports and fixes are welcome. The most valuable contribution is a test per tool on the sample
workbook. When you send a fix, say which Excel version you tried it on and that the file opened
without repair.

## License and author

MIT license; see `LICENSE`. Written by Emre Yasin Dündar ([emreyasin.com](https://emreyasin.com)).

This project is not affiliated with Microsoft. Excel is a registered trademark of Microsoft Corporation.
