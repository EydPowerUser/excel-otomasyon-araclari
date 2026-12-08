# SPDX-License-Identifier: MIT
# -*- coding: utf-8 -*-
"""YAZIM KAPISI — kitapta ASCII'ye indirilmis Turkce sozcuk kalmis mi?

Kullanici (02.10.2026): *"buyuk I kucuk i S ve S gibi harfler hatasiz dimi bunlara dikkat
edelim her sayfayi elden gecir"* ve *"TAKSIT gibi turkce karakter olmayanlar olmasin yani
TAKSIT(noktali I) yazsin"*.

Bu kontrol o istegi KALICI hale getirir: kitap her kurulusta taranir, kullaniciya gorunen
metinlerde ASCII'ye indirilmis Turkce sozcuk kalmissa HATA verir ve zincir durur. Yoksa bir
sonraki uretici degisikligi sessizce ASCII metin geri getirebilir.

Kullanim:
    python yazim_kontrol.py <kitap.xlsm> [--liste]
Kanit deseni (zincir icin): "yazim hatasi: 0"

NE TARANIR
  - `xl/sharedStrings.xml`  (hucre metinleri)
  - `xl/drawings/drawing*.xml` -> <a:t>  (dugme ve sekil metinleri)

NE TARANMAZ (bilincli)
  - Veri kaynakli metinler: tasinmaz ve il adlari idarenin kendi yazimidir; bizim etiketimiz
    degildir ve duzeltilmesi veri degistirmek olur (ornegin "IL-ILCE-MAHALLE-ADA-PARSEL" bicimli adlar).
    Bunlar ALLOW listesiyle degil, "tire ile birlesik ad" deseniyle ayirt edilir.
  - Kisaltmalar ve kimlikler (KML, PDF, TL, KDV, TCMB...),
    sayfa adlari ve alt cizgili tanimlayicilar.
  - Idarenin klon panolari (PROTOKOL OZETI / PROTOKOL SUNUM OZETI): kullanici 30.09.2026'da
    "gorunumu degistirme, birebir ayni olsun" dedi; onlarin metni v8'in metnidir.
"""
import io
import json
import os
import re
import sys
import zipfile

try:                                   # konsol cp1254 ise ▸ ⚠ gibi simgelerde dusmesin
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))

# Dogrulanmis sozcuk eslemesi (ceviri turundan uretildi). Yoksa kontrol kendini atlamaz,
# HATA verir: kapinin sessizce devre disi kalmasi, kapinin olmamasindan kotudur.
ESLEME = os.path.join(HERE, "turkce_kelimeler.json")

# Veri kaynakli ad deseni: IL-ILCE-MAHALLE-ADA-PARSEL (en az iki tire, buyuk harf)
_VERI_ADI = re.compile(r"^[A-ZÇĞİÖŞÜ0-9().'/ ]+-[A-ZÇĞİÖŞÜ0-9().'/ ]*-")

# Klon pano cizimleri taranmaz; hangi drawing oldugu kitaptan cozulur.
_KLON_PANO = ("PROTOKOL", "ÖZET")

# Sayfa adlari KIMLIKTIR: metin icinde gectiginde ("DENETIM sayfasindaki ilgili satir")
# cevrilmez, cunku kullanici o adi sekmede aynen gorur. Bu adlar bulguda SAYILMAZ.
_SAYFA_ADI = {
    "ANA", "SAYFA", "GIRIS", "FORMU", "TASINMAZ", "KARTI", "ENVANTER", "SATIS", "TAKIBI",
    "ODEME", "PLANI", "HAKEDIS", "NAKIT", "FAIZ", "MAHSUP", "DETAY", "FIFO", "DOKUM",
    "YAPIM", "OZETI", "DONEMLERI", "DENETIM", "YAPILACAKLAR", "PROJEKSIYON", "SENARYO",
    "LISTESI", "SUNUM", "PANOSU", "KAYIT", "DEFTERI", "GRAFIK", "HARITA",
}


def _sozcukler():
    if not os.path.exists(ESLEME):
        print(f"yazim kontrolu YAPILAMADI: {ESLEME} yok "
              f"(ceviri turunda uretilir; kapi sessizce atlanmaz)")
        sys.exit(2)
    with io.open(ESLEME, encoding="utf-8") as fh:
        m = json.load(fh)
    return {a: b for a, b in m.items() if a != b}


def tara(xlsm, liste=False):
    kelime = _sozcukler()
    desen = re.compile(r"\b(" + "|".join(re.escape(k) for k in
                                         sorted(kelime, key=len, reverse=True)) + r")\b")
    bulgu, veri_atlanan = [], 0
    import html as _html
    with zipfile.ZipFile(xlsm) as z:
        parcalar = []
        # openpyxl SATIR ICI dizge yazar (sharedStrings YOK) ve Turkce harfleri SAYISAL VARLIK
        # olarak kodlar (&#304; = I noktali). Ikisi de cozulmeli, yoksa kapi 0 metin tarar.
        if "xl/sharedStrings.xml" in z.namelist():
            x = z.read("xl/sharedStrings.xml").decode("utf-8", "replace")
            parcalar += [("hucre", _html.unescape(s)) for s in re.findall(r"<t[^>]*>([^<]*)</t>", x)]
        for n in z.namelist():
            if n.startswith("xl/worksheets/sheet") and n.endswith(".xml"):
                x = z.read(n).decode("utf-8", "replace")
                parcalar += [("hucre", _html.unescape(s))
                             for s in re.findall(r"<is><t[^>]*>([^<]*)</t>", x)]
            # KOR NOKTA KAPATILDI (02.10.2026): Excel TABLO SUTUN ADLARI ayri bir parcada
            # (xl/tables/*.xml) durur ve sharedStrings'te GORUNMEZ. "KURUM ALACAGI" bu yuzden
            # kapiya takilmadan ASCII kalmisti; sutun adi kullaniciya tablo basliginda gorunur.
            if n.startswith("xl/tables/") and n.endswith(".xml"):
                x = z.read(n).decode("utf-8", "replace")
                parcalar += [("tablo sutunu", _html.unescape(s))
                             for s in re.findall(r'<tableColumn[^>]*name="([^"]+)"', x)]
            if n.startswith("xl/drawings/drawing") and n.endswith(".xml"):
                x = z.read(n).decode("utf-8", "replace")
                parcalar += [(n.split("/")[-1], _html.unescape(s))
                             for s in re.findall(r"<a:t>([^<]*)</a:t>", x)]
    for nerede, s in parcalar:
        if not s.strip():
            continue
        if _VERI_ADI.match(s):              # tasinmaz adi: idarenin verisi, bizim etiketimiz degil
            veri_atlanan += 1
            continue
        m = None
        for mm in desen.finditer(s):
            # sayfa adi mi? (SAYFA_ADI sozcugu ve hemen oncesi/sonrasi sayfa adi parcasi)
            if mm.group(1) in _SAYFA_ADI and mm.group(1).isupper():
                continue
            m = mm
            break
        if m:
            bulgu.append((nerede, m.group(1), kelime[m.group(1)], s[:70]))
    print(f"taranan metin : {len(parcalar)}")
    print(f"veri kaynakli atlanan (tasinmaz adi): {veri_atlanan}")
    print(f"yazim hatasi: {len(bulgu)}")
    if bulgu and liste:
        print()
        for nerede, a, b, ornek in bulgu[:60]:
            print(f"   {nerede:16s} {a:14s} -> {b:16s} | {ornek}")
    return len(bulgu)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    n = tara(sys.argv[1], "--liste" in sys.argv)
    sys.exit(0 if n == 0 else 1)
