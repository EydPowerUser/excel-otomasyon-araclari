# SPDX-License-Identifier: MIT
"""Sentetik örnek envanter dosyasını üretir: ornekler/ornek_envanter.xlsx

İçindeki BÜTÜN veriler uydurmadır: il, ilçe, mahalle, ada, parsel ve tutarların hiçbiri gerçek bir
taşınmaza ait değildir. Dosya, paketteki araçları güvenle denemek için vardır.

Kullanım:
    python ornek_dosya_uret.py
    pwsh -File ornek_sekil_ekle.ps1        # gerçek Excel ile bir KPI kutusu (şekil) ekler

İkinci adım bilinçli olarak ayrıdır: openpyxl şekil (metin kutusu, textlink'li KPI kutusu) YAZAMAZ ve
var olanı OKUYAMAZ. Şekli gerçek Excel ekler; böylece "openpyxl ile aç-kaydet şekli siler" sorunu bu
dosya üzerinde gösterilebilir (openpyxl_kayip_testi.py).
"""
import os

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

HERE = os.path.dirname(os.path.abspath(__file__))
HEDEF = os.path.join(HERE, "ornek_envanter.xlsx")

BASLIK = ["S.NO", "İL", "İLÇE", "MAHALLE", "ADA", "PARSEL", "YÜZÖLÇÜMÜ (M²)", "TAŞINMAZ DURUMU",
          "KIYMET TAKDİR BEDELİ (TL)", "BİRİM DEĞER (TL/M²)", "TAŞINMAZ ADI"]

# (il, ilçe, mahalle, ada, parsel, yüzölçümü, durum, bedel) - TAMAMEN SENTETİK
KAYITLAR = [
    ("ÖRNEKŞEHİR", "MERKEZ", "ÇINARLI", 101, 1, 1250.00, "SATILDI", 4_375_000),
    ("ÖRNEKŞEHİR", "MERKEZ", "ÇINARLI", 101, 2, 980.50, "SATIŞ AŞAMASINDA", 3_236_000),
    ("ÖRNEKŞEHİR", "YENİKÖY", "AKTEPE", 214, 5, 2310.00, "PLANLAMA", 5_082_000),
    ("ÖRNEKŞEHİR", "YENİKÖY", "AKTEPE", 214, 6, 1875.25, "PLANLAMA", 4_125_000),
    ("KUZEYKENT", "MERKEZ", "GÜLBAHÇE", 37, 12, 640.00, "SATILDI", 2_560_000),
    ("KUZEYKENT", "MERKEZ", "GÜLBAHÇE", 37, 13, 702.75, "EDİNİM", 2_811_000),
    ("KUZEYKENT", "SAHİLKÖY", "LİMAN", 5, 3, 4120.00, "EDİNİM", 8_240_000),
    ("GÜNEYOVA", "MERKEZ", "İSTASYON", 88, 1, 1500.00, "SATIŞ AŞAMASINDA", 6_000_000),
    ("GÜNEYOVA", "MERKEZ", "İSTASYON", 88, 2, 1490.00, "SATILDI", 5_960_000),
    ("GÜNEYOVA", "DAĞYAKA", "ÖRENCİK", 412, 9, 3260.40, "PLANLAMA", 3_912_000),
    ("GÜNEYOVA", "DAĞYAKA", "ÖRENCİK", 412, 10, 2995.00, "EDİNİM", 3_594_000),
    ("ÖRNEKŞEHİR", "MERKEZ", "ŞEHİTLER", 19, 4, 455.00, "SATILDI", 2_275_000),
]
DURUMLAR = ["SATILDI", "SATIŞ AŞAMASINDA", "PLANLAMA", "EDİNİM"]

KOYU, ACIK, KREM = "1F3864", "DDEBF7", "FFF2CC"
INCE = Side(style="thin", color="BFBFBF")


def main():
    wb = Workbook()
    ws = wb.active
    ws.title = "ENVANTER"

    # 1-2. satır başlık ve not: başlık satırı 3'tedir. Motor başlık satırını kendisi bulur
    # (ilk 20 satırda en çok metin hücresi olan satır), "1. satır başlıktır" diye varsaymaz.
    ws["A1"] = "ÖRNEK TAŞINMAZ ENVANTERİ"
    ws["A1"].font = Font(bold=True, size=14, color=KOYU)
    ws["A2"] = "Bu dosyadaki bütün veriler SENTETİKTİR; gerçek bir taşınmaza ait değildir."
    ws["A2"].font = Font(italic=True, size=9, color="595959")

    for j, b in enumerate(BASLIK, start=1):
        c = ws.cell(row=3, column=j, value=b)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor=KOYU)
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = Border(left=INCE, right=INCE, top=INCE, bottom=INCE)
    ws.row_dimensions[3].height = 32

    for i, (il, ilce, mah, ada, parsel, yuz, durum, bedel) in enumerate(KAYITLAR, start=1):
        r = 3 + i
        ws.cell(row=r, column=1, value=i)
        ws.cell(row=r, column=2, value=il)
        ws.cell(row=r, column=3, value=ilce)
        ws.cell(row=r, column=4, value=mah)
        ws.cell(row=r, column=5, value=ada)
        ws.cell(row=r, column=6, value=parsel)
        ws.cell(row=r, column=7, value=yuz).number_format = "#,##0.00"
        ws.cell(row=r, column=8, value=durum).fill = PatternFill("solid", fgColor=KREM)
        ws.cell(row=r, column=9, value=bedel).number_format = '#,##0.00 "₺"'
        ws.cell(row=r, column=10, value=f"=IFERROR(I{r}/G{r},0)").number_format = '#,##0.00 "₺"'
        ws.cell(row=r, column=11, value=f'=B{r}&"-"&C{r}&"-"&D{r}&"-"&E{r}&"-"&F{r}')
        for j in range(1, len(BASLIK) + 1):
            ws.cell(row=r, column=j).border = Border(left=INCE, right=INCE, top=INCE, bottom=INCE)
            if i % 2 == 0 and j != 8:
                ws.cell(row=r, column=j).fill = PatternFill("solid", fgColor="F2F2F2")

    son = 3 + len(KAYITLAR)
    # Özet hücresi: şekil (KPI kutusu) bu hücreye textlink ile bağlanacak
    ws["M3"] = "TOPLAM BEDEL"
    ws["M3"].font = Font(bold=True, color="FFFFFF")
    ws["M3"].fill = PatternFill("solid", fgColor=KOYU)
    ws["M4"] = f"=SUM(I4:I{son})"
    ws["M4"].number_format = '#,##0 "₺"'
    ws["M5"] = "SATILAN ADET"
    ws["M5"].font = Font(bold=True, color="FFFFFF")
    ws["M5"].fill = PatternFill("solid", fgColor=KOYU)
    ws["M6"] = f'=COUNTIF(H4:H{son},"SATILDI")'

    dv = DataValidation(type="list", formula1='"' + ",".join(DURUMLAR) + '"', allow_blank=True,
                        showErrorMessage=True, error="Listeden seçin.", errorTitle="Taşınmaz durumu")
    ws.add_data_validation(dv)
    dv.add(f"H4:H{son + 20}")

    genislik = [6, 14, 12, 14, 7, 8, 15, 20, 22, 18, 40, 2, 18]
    for j, g in enumerate(genislik, start=1):
        ws.column_dimensions[get_column_letter(j)].width = g
    ws.freeze_panes = "C4"
    ws.auto_filter.ref = f"A3:K{son}"

    nt = wb.create_sheet("AÇIKLAMA")
    satirlar = [
        "Bu kitap paket araçlarını denemek içindir.",
        "ENVANTER sayfasındaki il, ilçe, mahalle, ada, parsel ve tutarlar UYDURMADIR.",
        "J ve K sütunları formüldür; M4 ve M6 özet formülleridir.",
        "ornek_sekil_ekle.ps1 çalıştırılınca M4'e bağlı bir KPI kutusu (şekil) eklenir.",
    ]
    for i, s in enumerate(satirlar, start=1):
        nt.cell(row=i, column=1, value=s)
    nt.column_dimensions["A"].width = 90

    wb.properties.creator = "excel-otomasyon-araclari"
    wb.properties.title = "Örnek taşınmaz envanteri (sentetik)"
    wb.save(HEDEF)
    print(f"yazildi: {HEDEF}  ({len(KAYITLAR)} sentetik kayit)")


if __name__ == "__main__":
    main()
