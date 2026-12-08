# SPDX-License-Identifier: MIT
"""openpyxl ile "aç -> kaydet" yapınca dosyadan ne kaybolduğunu GÖSTERİR.

İki kopya üretir ve paketlerini (zip) karşılaştırır:
  1. openpyxl_kopya.xlsx : openpyxl ile açılıp aynen kaydedildi
  2. motor_kopya.xlsx    : excel_motoru.py ile içine yeni sayfa eklendi (bozmadan yazma)

Kaynak dosyaya dokunmaz. Kullanım:
    python openpyxl_kayip_testi.py [ornek_envanter.xlsx]
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
MOTOR = os.path.join(os.path.dirname(HERE), "01-excel-motoru", "excel_motoru.py")


def ozet(yol):
    """Paketteki parça sayıları ve şekil metinleri."""
    with zipfile.ZipFile(yol) as z:
        adlar = z.namelist()
        cizimler = [a for a in adlar if a.startswith("xl/drawings/") and a.endswith(".xml")]
        sekil = 0
        textlink = 0
        for a in cizimler:
            x = z.read(a).decode("utf-8", "replace")
            sekil += len(re.findall(r"<xdr:sp\b", x))
            textlink += len(re.findall(r'\btextlink="[^"]+"', x))
        return {"parça": len(adlar), "çizim": len(cizimler), "şekil": sekil, "textlink": textlink,
                "sayfa": len([a for a in adlar if re.match(r"xl/worksheets/sheet\d+\.xml$", a)])}


def main():
    kaynak = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "ornek_envanter.xlsx"))
    gecici = tempfile.mkdtemp(prefix="kayip_testi_")
    a = os.path.join(gecici, "openpyxl_kopya.xlsx")
    b = os.path.join(gecici, "motor_kopya.xlsx")
    shutil.copyfile(kaynak, a)
    shutil.copyfile(kaynak, b)

    from openpyxl import load_workbook
    wb = load_workbook(a)
    wb.save(a)

    subprocess.run([sys.executable, MOTOR, b, "--task", "profil", "--no-backup"],
                   check=True, capture_output=True)

    satirlar = [("kaynak", ozet(kaynak)), ("openpyxl aç-kaydet", ozet(a)), ("excel_motoru + yeni sayfa", ozet(b))]
    print(f"{'':28}{'parça':>7}{'sayfa':>7}{'çizim':>7}{'şekil':>7}{'textlink':>10}")
    for ad, o in satirlar:
        print(f"{ad:28}{o['parça']:>7}{o['sayfa']:>7}{o['çizim']:>7}{o['şekil']:>7}{o['textlink']:>10}")
    print(f"\nKopyalar: {gecici}")
    if ozet(kaynak)["şekil"] and not ozet(a)["şekil"]:
        print("SONUÇ: openpyxl kopyasında şekiller KAYBOLDU; motor kopyasında korundu.")


if __name__ == "__main__":
    main()
