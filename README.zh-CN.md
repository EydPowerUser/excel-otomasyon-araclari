<p align="center">
  <img src="docs/banner.jpg" alt="Excel 自动化工具" width="860">
</p>

<p align="center">
  <a href="README.md">Türkçe</a> · <a href="README.en.md">English</a> · <b>简体中文</b>
</p>

# Excel 自动化工具

[![许可证: MIT](https://img.shields.io/badge/license-MIT-2e7d32.svg)](LICENSE)
![平台: Windows](https://img.shields.io/badge/platform-Windows-555555.svg)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-555555.svg)
![PowerShell 7](https://img.shields.io/badge/powershell-7-555555.svg)

一组小工具：向 Excel 工作簿写入内容而不破坏其中已有的东西，在真实的 Excel 中验证结果，并安全地管理
VBA 模块。每个工具都是在实际工作中遇到真实故障之后写成的，各自只解决一个问题。

本页译自土耳其语的 [README.md](README.md)，以土耳其语版本为准。代码注释、控制台输出和示例工作簿均为土耳其语。

## 问题

用 openpyxl 打开工作簿再保存，会删掉该库不认识的一切：链接到单元格的形状、数据透视表、地图图表、外部链接。
工作簿仍然可以正常打开，不会报错，所以这种丢失往往几天之后才被发现。

这里的引擎不会打开并重写工作簿。它把新工作表直接加入文件的 zip 包，不改动已有的工作表、形状和图表部件，
只更新登记类部件（`workbook.xml`、关系、内容类型、样式）。用本仓库的示例工作簿测得的差别：

| | 部件 | 工作表 | 绘图 | 形状 | 链接到单元格的形状 |
|---|---:|---:|---:|---:|---:|
| 原始工作簿 | 14 | 2 | 1 | 2 | 1 |
| 用 openpyxl 打开并保存 | 10 | 2 | 0 | 0 | 0 |
| 用 `excel_motoru.py` 添加两个工作表 | 16 | 4 | 1 | 2 | 1 |

可以在自己的机器上重现这张表：`python ornekler/openpyxl_kayip_testi.py`

## 快速开始

```
git clone https://github.com/EydPowerUser/excel-otomasyon-araclari.git
cd excel-otomasyon-araclari
python -m pip install -r requirements.txt

python ornekler/openpyxl_kayip_testi.py
copy ornekler\ornek_envanter.xlsx deneme.xlsx
python 01-excel-motoru/excel_motoru.py deneme.xlsx --task "profil"
pwsh -File 04-dogrulama/xlcalc.ps1 -File deneme.xlsx -Out deneme.json
```

第三条命令在 `deneme.xlsx` 中添加 `VERİ PROFİLİ`（数据概况）和 `YAPI ÖZETİ`（结构摘要）两个工作表，
并在旁边留下备份 `deneme.xlsx.bak`。第四条命令在真实的 Excel 中打开工作簿，完整重算，并把结果写入
`deneme.json`；其中应当有 `"opened": true`，并且 `errors` 下每个工作表对应的内容都为空。

只想查看结果而不写入文件，请加 `--dry-run`；其他任务和选项见
`python 01-excel-motoru/excel_motoru.py --help`。

## 环境要求

- Windows 和桌面版 Excel（`.ps1` 脚本通过 COM 驱动 Excel）
- Python 3.10 或更高版本
- PowerShell 7（`pwsh`）
- Node.js（用于测试工作流脚本）

大多数 Python 工具不需要 Excel 也能运行；只有验证脚本和版面脚本需要 Excel。

## 工具

### 01-excel-motoru（引擎）

| 工具 | 作用 |
|---|---|
| `excel_motoru.py` | 生成工作簿的概况、统计、透视或结构摘要，并把结果作为新工作表加入同一个工作簿。 |
| `sil_sayfa.py` | 删除一个工作表，连同它在包内的残留部件。 |
| `kosullu_temizle.py` | 找出含有 `#REF!` 的失效条件格式规则。 |
| `cache_dogrula.py` | 逐个单元格比较写入文件的值与 Excel 计算出的值。 |
| `tablolar.py` | 在包级别生成 Excel 表格。 |
| `kartlar.py` | 生成带超链接的卡片形状。 |

### 02-gorunum（版面）

| 工具 | 作用 |
|---|---|
| `duzen.py` | 建立带边框的表格，并根据内容计算列宽。 |
| `tasma_kontrol.ps1` | 让真实的 Excel 进行测量，找出显示不下的数字、溢出的文字和互相重叠的形状。 |
| `sayfa_pdf.ps1` | 把工作表的指定区域输出为 PDF，供目视检查。 |
| `sunum_gorsel_kontrol.ps1` | 把演示文稿的每张幻灯片导出为 PNG，供目视检查（需要 PowerPoint）。 |

### 03-vba

| 工具 | 作用 |
|---|---|
| `lint_vba.py` | 在导入 `.bas` 文件之前检查编译错误。编译错误会把 Excel 卡在代码编辑器里，所以先做这项检查。 |
| `turkce_sozluk.py` | 把用 ASCII 字母写的标签转换成正确的土耳其语字母。 |
| `sertifika_olustur.ps1`、`IMZALAMA.md` | 生成用于宏签名的证书，并说明操作步骤。 |

### 04-dogrulama（验证）

| 工具 | 作用 |
|---|---|
| `xlcalc.ps1` | 以不修复的方式打开工作簿，完整重算，按工作表统计公式错误，并可按需逐个点击超链接。 |
| `makro_egzersiz.ps1` | 在副本上运行每一个无参数的宏，查找运行时错误。 |
| `yazim_kontrol.py` | 查找字母损坏的土耳其语单词（使用 `turkce_kelimeler.json`）。 |
| `excel_kaydet.ps1` | 在 Excel 中打开工作簿，重算后保存。 |

### 05-pano-harita（仪表板与地图）

| 工具 | 作用 |
|---|---|
| `dashboard_cloner.py` | 把一个仪表板连同形状、图表和媒体克隆到另一个工作簿，并把引用指向新工作簿。 |
| `turkey_map.py` | 根据省界数据离线绘制土耳其矢量地图。 |
| `pano_pptx_olc.py` | 在包级别检测生成的演示文稿是否真的包含仪表板。 |

### 07-ajan-panelleri（多智能体工作流）

供 Claude Code `Workflow` 工具使用的多智能体工作流脚本：设计、审查、来源分析、模型修补、文档生成，以及
“生成、审查、修复”。`wf_denetle.mjs` 和 `wf_calistir.mjs` 可以在不调用任何智能体的情况下测试这些脚本：

```
cd 07-ajan-panelleri
node wf_denetle.mjs .
node wf_calistir.mjs
```

两条命令都应以 `TOPLAM HATA: 0`（错误总数：0）结束。

### ornekler（示例）与 KURALLAR.md

`ornekler/` 中有一个含 12 条记录的合成清单工作簿、生成它的脚本以及引擎的输出。`ornek_dosya_uret.py`
从零生成工作簿，`ornek_sekil_ekle.ps1` 添加链接到单元格的形状。`KURALLAR.md` 是与 AI 助手一起处理
Excel 和 VBA 工作时遵循的工作规则（土耳其语）。

## 设计原则

所有工具都遵循同样的几条规则。

1. 不动已有内容。新内容加入包中，不重写工作簿。
2. 先备份。写入之前先生成 `.bak`；已有的 `.bak` 不会被覆盖，因此第一份备份始终是真正的原始文件。
   写入先落到临时文件，再一步替换到位。
3. 不覆盖。工作表名称冲突时，新工作表加数字后缀；只有明确指定时 `--replace` 才生效。
4. 以 Excel 为准。“文件能打开”不算证据。证据是工作簿在真实的 Excel 中无需修复即可打开、完整重算，
   并且错误扫描结果干净。
5. 无法测量的步骤不算通过。如果某项检查没能运行，结果是“未测量”，而不是“通过”。

## 已知限制

- 这些工具是在土耳其语 Excel 和土耳其语工作表名称下开发的。注释和输出信息为土耳其语。
- 少数文件把最初所针对的工作簿的工作表名称保留为默认值（`kartlar.py` 中的卡片列表、
  `tasma_kontrol.ps1` 中的仪表板名称）。请按自己的工作簿修改。
- `turkey_map.py` 从 GeoJSON 文件读取省界，该文件不在本仓库中。任何包含 81 个省边界的开放数据集都可以使用。
- 没有自动化测试套件。每个工具都在真实的 Excel 中经过手工验证。

## 贡献

欢迎提交错误报告和修复。最有价值的贡献是基于示例工作簿为每个工具编写测试。提交修复时，请说明在哪个
Excel 版本上试过，并确认文件无需修复即可打开。

## 许可证与作者

MIT 许可证，详见 `LICENSE`。作者：Emre Yasin Dündar（[emreyasin.com](https://emreyasin.com)）。

本项目与 Microsoft 没有关联。Excel 是 Microsoft Corporation 的注册商标。
