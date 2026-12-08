# SPDX-License-Identifier: MIT
# -*- coding: utf-8 -*-
"""DÜZEN KİTİ — her tablo bir kutu, hiçbir yazı kutusuna sığmazlık yapmaz.

Kullanıcı isteği (24.09.2026 gece): *"her tablo bir kutucuk olsun, tabloların kutu içinde kendine has"
deseni olsun, kutucuğa sığmayan bir yazı rakam olmasın, kutu içinde tarih yazıyorsa tarih fiyat
yazıyorsa fiyat gibi değerine göre ayarları yapılmış olsun."*"

Üç sorunu birden çözer:

1. **Sığmama.** Sütun genişliği içerikten HESAPLANIR. Sayılar için ekranda görünecek metin
   (`bicimli()`) üretilir, uzunluğu ölçülür; böylece para sütunu asla `###` göstermez.
   Sarmalanan metinlerde satır yüksekliği gereken satır sayısından hesaplanır.

2. **Kutu.** `kutu_tablo()` her tabloyu kalın dış çerçeve + renkli başlık bandı + şeritli gövde
   (kendine has açık tonu) ile çizer. Tablolar birbirine karışmaz.

3. **Değere göre biçim.** Sütun tanımı biçimi taşır (TARIH / TL / YUZDE / TAM / METIN); hücreye
   hem sayı biçimi hem hizalama ondan gelir. Tarih sağa, para sağa, metin sola.

Genişlik ölçüsü: Excel'in sütun genişliği birimi "varsayılan yazı tipinin 0 karakteri kadar".
Calibri 11'de 1 birim ≈ 7 px. Kaba ama güvenli katsayılar aşağıda; ölçüm `tasma_kontrol.ps1`
ile gerçek Excel'de doğrulanır.
"""
import datetime as dt

from openpyxl.styles import Alignment, Border, Font as _Font, PatternFill, Side

# --------------------------------------------------------------------------------------------
# YAZI TIPI — TEK KAYNAK  (kullanici karari, 02.10.2026: "yazi tipleri times new roman olsun")
#
# Kurumsal kimlik kilavuzu "Zurich Cn BT" diyor, ama o ticari bir Bitstream yazi tipidir ve bu
# makinede kurulu 354 yazi tipi arasinda YOK; kurum makinelerinde de bulunma ihtimali dusuktur.
# Eksik yazi tipini Excel sessizce baskasiyla degistirir ve butun sutun genisligi kalibrasyonu
# gecersizlesir. Kullanici bu yuzden Times New Roman'i secti (resmi yazisma usulune de uygundur).
#
# Kitapta 69 font kaydinin 69'u da yazi tipi adini ACIKCA yaziyor (yalniz 15'i temaya atifli),
# bu yuzden TEMAYI degistirmek tek basina yetmez: hucre yazi tipi buradan, sekil/grafik yazi
# tipi temadan gelir. IKISI BIRDEN ayarlanir (tema: kur_xlsm.tema_xml).
#
# Font'u openpyxl'den DOGRUDAN almak yerine bu sarmalayici kullanilir; boylece 76 cagri
# noktasina dokunmadan tek yerden degistirilebilir.
# --------------------------------------------------------------------------------------------
YAZI = "Times New Roman"


def Font(*a, **k):
    """openpyxl Font — adi verilmemisse kitabin yazi tipini kullanir (tek kaynak: YAZI)."""
    k.setdefault("name", YAZI)
    return _Font(*a, **k)

# ------------------------------------------------------------------ biçimler
TL = '#,##0.00\\ "₺"'   # 29.09.2026: TL amblemi + binlik ayrac
TL0 = '#,##0\\ "TL"'
TARIH = "dd.mm.yyyy"
SAAT = "dd.mm.yyyy hh:mm"
YUZDE = "0.0%"
TAM = "#,##0"
M2 = '#,##0\\ "m²"'
METIN = None

# sağa yaslanacak biçimler (sayı/tarih), gerisi sola
SAG = {TL, TL0, TARIH, SAAT, YUZDE, TAM, M2}

# ------------------------------------------------------------------ renkler
LACIVERT, MAVI, GRI, YESIL, KIRMIZI, SARI = "1F3864", "2F5597", "7F7F7F", "548235", "C00000", "BF8F00"
TURUNCU, MOR, TEAL = "C55A11", "7030A0", "2E75B6"
BEYAZ = "FFFFFF"

# her aksan renginin çok açık gövde tonu (şeritli desen için)
TON = {
    LACIVERT: ("EAEFF7", "F7F9FC"),
    MAVI: ("E6EEF7", "F5F8FC"),
    GRI: ("EFEFEF", "F9F9F9"),
    YESIL: ("EAF2E3", "F6FAF3"),
    KIRMIZI: ("FBEAEA", "FDF6F6"),
    SARI: ("FBF3DE", "FDFAF1"),
    TURUNCU: ("FBEDE3", "FDF8F4"),
    MOR: ("F0EAF7", "F9F6FC"),
    TEAL: ("E7F1F9", "F5FAFD"),
}

ince = Side(style="thin", color="BFBFBF")
kalin = Side(style="medium", color="808080")
IC = Border(left=ince, right=ince, top=ince, bottom=ince)


def _kenar(sol=False, sag=False, ust=False, alt=False):
    return Border(left=kalin if sol else ince, right=kalin if sag else ince,
                  top=kalin if ust else ince, bottom=kalin if alt else ince)


# ------------------------------------------------------------------ genişlik / yükseklik hesabı
def bicimli(v, fmt):
    """Hücrenin EKRANDA görüneceği metin (genişlik ölçmek için)."""
    if v is None or v == "":
        return ""
    if fmt in (TL, TL0):
        try:
            n = float(v)
        except (TypeError, ValueError):
            return str(v)
        s = f"{n:,.2f}" if fmt == TL else f"{n:,.0f}"
        return s.replace(",", "@").replace(".", ",").replace("@", ".") + " TL"
    if fmt == M2:
        try:
            return f"{float(v):,.0f}".replace(",", ".") + " m²"
        except (TypeError, ValueError):
            return str(v)
    if fmt == TAM:
        try:
            return f"{float(v):,.0f}".replace(",", ".")
        except (TypeError, ValueError):
            return str(v)
    if fmt == YUZDE:
        try:
            return f"%{float(v) * 100:,.1f}".replace(".", ",")
        except (TypeError, ValueError):
            return str(v)
    if fmt == TARIH:
        return "31.12.2026" if isinstance(v, (dt.date, dt.datetime)) else str(v)
    if fmt == SAAT:
        return "31.12.2026 23:59" if isinstance(v, (dt.date, dt.datetime)) else str(v)
    return str(v)


def en(metin, punto=11, kalin_mi=False):
    """Metnin kaç sütun genişliği tuttuğu (Excel birimi). Kalın ve büyük punto için pay eklenir.

    Katsayı gerçek ölçümle kalibre edildi. **02.10.2026'da yazı tipi Times New Roman olunca
    yeniden ölçüldü** (gerçek Excel, Normal stil 11 pt, AutoFit):

      metin (39 harf) İL-İLÇE-MAHALLE-ADA-PARSEL biçimli bir ad      Calibri 44,0 → TNR 52,3
      metin (31 harf) büyük harfli bir yapı adı                   Calibri 35,1 → TNR 44,0
      sayı  (12 hane) "1.234.567,89"                              Calibri 11,0 → TNR 10,9

    Ortalama: Calibri **1,095** → Times New Roman **1,324** birim/karakter (%21 artış).
    **Rakamlar değişmez** — sütun genişliği birimi "0" rakamının genişliğiyle tanımlıdır;
    genişleyen BÜYÜK HARFLİ metindir (TNR'de 1,27-1,46 birim/karakter).
    Katsayı aynı oranla ölçeklendi: 1,10 × (1,324/1,095) ≈ **1,33**.
    """
    if metin is None:
        return 0
    u = len(str(metin))
    k = punto / 11.0
    if kalin_mi:
        k *= 1.08
    return u * 1.33 * k + 1.8


def sutun_eni(baslik, degerler, fmt, alt=11, ust=63, punto=11):
    """Başlık ve değerlerin en genişine göre sütun genişliği (alt/üst sınır içinde)."""
    g = en(baslik, min(punto, 10), True)
    for v in degerler:
        g = max(g, en(bicimli(v, fmt), punto))
    # Excel'in bildirdigi ColumnWidth, ayarlanan degerden ~0,7 birim kucuktur; AutoFit'in istedigi
    # olcuyu gercekten karsilamak icin ayarlanan degere pay eklenir (taban da dahil).
    # Kenar payi 2,0: Excel'in bildirdigi ColumnWidth ayarlanandan ~0,7 birim KUCUKTUR,
    # ustune yuvarlama payi gerekir. 1,3 ile "KAHRAMANMARAS" gibi sinirdaki degerler
    # 0,9 birim tasiyordu (25.09.2026 olcumu).
    return min(ust, round(max(alt, g) + 2.0, 1))


def satir_yuksekligi(metin, toplam_en, punto=9, taban=15):
    """Sarmalanan metin için gereken satır yüksekliği."""
    if not metin:
        return taban
    karakter = max(10, int(toplam_en / (punto / 11.0) / 1.02))
    satir = -(-len(str(metin)) // karakter)
    return max(taban, satir * (punto + 3.5) + 6)


# ------------------------------------------------------------------ SAYFA ÇERÇEVESİ (framework)
#
# Kullanıcı isteği (24.09.2026): *"tüm sayfaları kutucukların içine koysak, bir framework yapsak,
# görünüm daha sade ve toplu görünse."*
#
# Her sayfa aynı iskelete oturur; kullanıcı hangi sayfada olursa olsun aynı yerde aynı şeyi bulur:
#
#   satır 1 : SAYFA ADI (B1, 14 pt lacivert)   ·   sağ uçta TÜR ROZETİ (bu sayfa ne işe yarar)
#   satır 2 : NE YAPAR — tek cümle, italik, birleştirilmiş
#   satır 2 alt kenarı : TÜR ÇİZGİSİ — sekme rengiyle aynı kalın çizgi (sayfayı üstten kapatır)
#   satır 3+: İÇERİK — her blok `kutu_*` ile çizilmiş bir KUTU
#
# ÖNEMLİ: Çerçeve **satır tüketmez**. Motorun yazdığı sabit adresler (KPI hücreleri, Rapor_Temizle
# başlangıç satırları, A sütununa yazan TASINMAZ_LISTESI) olduğu yerde kalır. Çerçeve yalnızca
# 1-2. satırlara ve bir alt kenar çizgisine dokunur.
TUR_RENK = {"giris": SARI, "hesap": GRI, "izleme": GRI, "sunum": YESIL, "ana": MAVI}
TUR_AD = {"giris": "VERİ GİRİŞİ", "hesap": "HESAP", "izleme": "İZLEME",
          "sunum": "SUNUM", "ana": "ANA SAYFA"}
# rozet metni: kullanıcıya "burada ne yaparım" der, sayfa türünü ezberletmez
TUR_ROZET = {
    "giris": "▸ BURAYA YAZARSINIZ",
    "hesap": "▸ MOTOR YAZAR - değiştirmeyin",
    "izleme": "▸ MOTOR YAZAR - değiştirmeyin",
    "sunum": "▸ DIŞARI VERİLİR",
    "ana": "▸ BAŞLANGIÇ",
}


def cerceve(ws, baslik, tur, alt=None, son_sutun="L"):
    """Sayfanın üst çerçevesini kurar. Satır eklemez; 1. ve 2. satırı düzenler."""
    renk = TUR_RENK.get(tur, GRI)
    son = _sutun_no(son_sutun)
    ws.sheet_view.showGridLines = False

    ws["B1"] = baslik
    ws["B1"].font = Font(bold=True, size=14, color=LACIVERT)
    ws["B1"].alignment = Alignment(vertical="center")
    ws.row_dimensions[1].height = 26

    # Tür rozeti AYRI BİR HÜCREDE DEĞİL, notun başındadır. Denendi ve bırakıldı: 1. satırın sağını
    # sayfa düğmeleri (kur_dugmeler.ps1, H1'den sağa) kaplıyor, 2. satırın sağına da notun kendisi
    # taşıyor — iki yerde de rozet ya şeklin altında kalıyor ya notu kesiyordu.
    if alt and tur != "ana":
        rozet = TUR_ROZET.get(tur, "")
        # not zaten "SALT OKUNUR" diyorsa rozeti tekrarlama
        if rozet and "SALT OKUNUR" not in alt.upper()[:20]:
            alt = rozet + "  ·  " + alt

    if alt:
        ws["B2"] = alt
        ws["B2"].font = Font(italic=True, size=9, color="595959")
        # SARMALAMA YOK: not tek satırdır ve boş komşulara taşarak okunur. Sarmalanırsa satır
        # yüksekliği burada hesaplanamaz (sütun genişlikleri sayfa kurucusunda SONRA verilir).
        ws["B2"].alignment = Alignment(vertical="center")

    # tür çizgisi - 2. satırın altına, sayfa boyunca
    alt_kenar = Border(bottom=Side(style="medium", color=renk))
    for c in range(1, son + 1):
        h = ws.cell(row=2, column=c)
        if h.border is None or h.border.bottom is None or h.border.bottom.style is None:
            h.border = alt_kenar
    return ws


def kutu_cerceve(ws, r0, c0, r1, c1, renk=None, zemin=None):
    """Var olan bir bloğu KUTUYA alır: dışına kalın çerçeve, istenirse içine açık zemin.

    İçerik zaten yazılmışken çağrılır (bant + etiket + değer satırları). Hücrelerin kendi
    ince kenarlarını bozmaz; yalnızca kutunun DIŞ kenarını kalınlaştırır.
    """
    kn = Side(style="medium", color=(renk or "808080"))
    for r in range(r0, r1 + 1):
        for c in range(c0, c1 + 1):
            h = ws.cell(row=r, column=c)
            if zemin and (h.fill is None or h.fill.fgColor.rgb in (None, "00000000")):
                h.fill = PatternFill("solid", fgColor=zemin)
            m = h.border
            ws.cell(row=r, column=c).border = Border(
                left=(kn if c == c0 else m.left), right=(kn if c == c1 else m.right),
                top=(kn if r == r0 else m.top), bottom=(kn if r == r1 else m.bottom))
    return r1 + 1


def _sutun_no(harf):
    n = 0
    for c in str(harf).upper():
        if "A" <= c <= "Z":
            n = n * 26 + (ord(c) - 64)
    return n


def alt_not(ws, r, metin, son_sutun="L"):
    """Sayfanın en altındaki kaynak/uyarı notu."""
    c = ws.cell(row=r, column=2, value=metin)
    c.font = Font(italic=True, size=8, color="808080")
    c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=_sutun_no(son_sutun))
    ws.row_dimensions[r].height = 14
    return r + 1


# ------------------------------------------------------------------ çizim
def L(i):
    s = ""
    while i > 0:
        i, k = divmod(i - 1, 26)
        s = chr(65 + k) + s
    return s


def kutu_baslik(ws, r, c0, c1, metin, renk, punto=11):
    """Kutunun üstündeki renkli bant (birleşik)."""
    for c in range(c0, c1 + 1):
        h = ws.cell(row=r, column=c)
        h.fill = PatternFill("solid", fgColor=renk)
        h.border = _kenar(sol=(c == c0), sag=(c == c1), ust=True)
    h = ws.cell(row=r, column=c0, value=metin)
    h.font = Font(bold=True, size=punto, color=BEYAZ)
    h.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.merge_cells(start_row=r, start_column=c0, end_row=r, end_column=c1)
    ws.row_dimensions[r].height = punto + 9
    return r + 1


def kutu_tablo(ws, r0, c0, sutunlar, satirlar, renk, baslik=None, not_=None,
               toplam=None, en_az=None, kapasite=None):
    """Kutulanmış tablo çizer ve bir sonraki boş satırı döndürür.

    sutunlar : [(başlık, biçim, en_az_genişlik|None), ...]
    satirlar : [[değer, ...], ...]   (boş liste olabilir — motor sonra doldurur)
    kapasite : motorun yazacağı satır sayısı (biçim ve şerit bu kadar satıra kurulur)
    toplam   : [değer|None, ...] toplam satırı
    """
    n_sut = len(sutunlar)
    c1 = c0 + n_sut - 1
    r = r0
    if baslik:
        r = kutu_baslik(ws, r, c0, c1, baslik, renk)

    # --- sütun genişlikleri: başlık + bütün değerlerin en genişi
    for j, (b, fmt, alt) in enumerate(sutunlar):
        degerler = [s[j] for s in satirlar if j < len(s)]
        if toplam and j < len(toplam):
            degerler = degerler + [toplam[j]]
        g = sutun_eni(b, degerler, fmt, alt=(alt or 9))
        mevcut = ws.column_dimensions[L(c0 + j)].width or 0
        ws.column_dimensions[L(c0 + j)].width = max(mevcut, g)

    # --- başlık satırı
    bas_r = r
    for j, (b, fmt, _a) in enumerate(sutunlar):
        h = ws.cell(row=r, column=c0 + j, value=b)
        h.font = Font(bold=True, size=9, color=BEYAZ)
        h.fill = PatternFill("solid", fgColor=GRI if renk != GRI else LACIVERT)
        h.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        h.border = _kenar(sol=(j == 0), sag=(j == n_sut - 1))
    ws.row_dimensions[r].height = 26
    r += 1

    # --- gövde (şeritli desen: kutunun kendi açık tonu)
    koyu, acik = TON.get(renk, TON[GRI])
    n = max(len(satirlar), kapasite or 0, en_az or 0, 1)
    for i in range(n):
        veri = satirlar[i] if i < len(satirlar) else [None] * n_sut
        son = (i == n - 1) and not toplam
        for j, (b, fmt, _a) in enumerate(sutunlar):
            c = ws.cell(row=r, column=c0 + j, value=(veri[j] if j < len(veri) else None))
            if fmt:
                c.number_format = fmt
            c.font = Font(size=9, color="1A1A1A")
            c.fill = PatternFill("solid", fgColor=(koyu if i % 2 == 0 else acik))
            c.alignment = Alignment(horizontal=("right" if fmt in SAG else "left"),
                                    vertical="center", indent=(0 if fmt in SAG else 1))
            c.border = _kenar(sol=(j == 0), sag=(j == n_sut - 1), alt=son)
        ws.row_dimensions[r].height = 15
        r += 1

    # --- toplam satırı
    if toplam:
        for j, (b, fmt, _a) in enumerate(sutunlar):
            c = ws.cell(row=r, column=c0 + j, value=(toplam[j] if j < len(toplam) else None))
            if fmt:
                c.number_format = fmt
            c.font = Font(size=9, bold=True, color=LACIVERT)
            c.fill = PatternFill("solid", fgColor=koyu)
            c.alignment = Alignment(horizontal=("right" if fmt in SAG else "left"),
                                    vertical="center", indent=(0 if fmt in SAG else 1))
            c.border = _kenar(sol=(j == 0), sag=(j == n_sut - 1), alt=True)
        ws.row_dimensions[r].height = 16
        r += 1

    # --- altına açıklama notu
    if not_:
        toplam_en = sum((ws.column_dimensions[L(c0 + j)].width or 10) for j in range(n_sut))
        c = ws.cell(row=r, column=c0, value=not_)
        c.font = Font(italic=True, size=8, color="595959")
        c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.merge_cells(start_row=r, start_column=c0, end_row=r, end_column=c1)
        ws.row_dimensions[r].height = satir_yuksekligi(not_, toplam_en, 8, 12)
        r += 1
    return r + 1, bas_r


def kutu_aciklama(ws, r0, c0, basliklar, genislikler, satirlar, renk, baslik=None):
    """Uzun metinli açıklama tablosu: genişlik SABİT, satır yüksekliği metinden HESAPLANIR.

    Kontrol sözlüğü gibi her hücresi cümle olan tablolar için. `kutu_tablo` genişliği içerikten
    hesaplar; burada cümleler 100 karakteri geçtiği için tablo ekrana sığmaz, o yüzden tersi yapılır.
    """
    n = len(basliklar)
    c1 = c0 + n - 1
    r = r0
    if baslik:
        r = kutu_baslik(ws, r, c0, c1, baslik, renk)
    for j, g in enumerate(genislikler):
        mevcut = ws.column_dimensions[L(c0 + j)].width or 0
        ws.column_dimensions[L(c0 + j)].width = max(mevcut, g)
    for j, b in enumerate(basliklar):
        h = ws.cell(row=r, column=c0 + j, value=b)
        h.font = Font(bold=True, size=9, color=BEYAZ)
        h.fill = PatternFill("solid", fgColor=GRI if renk != GRI else LACIVERT)
        h.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        h.border = _kenar(sol=(j == 0), sag=(j == n - 1))
    ws.row_dimensions[r].height = 24
    r += 1

    koyu, acik = TON.get(renk, TON[GRI])
    for i, veri in enumerate(satirlar):
        son = (i == len(satirlar) - 1)
        yuk = 15
        for j, v in enumerate(veri):
            c = ws.cell(row=r, column=c0 + j, value=v)
            c.font = Font(size=9, bold=(j <= 1), color="1A1A1A")
            c.fill = PatternFill("solid", fgColor=(koyu if i % 2 == 0 else acik))
            c.alignment = Alignment(wrap_text=True, vertical="top",
                                    horizontal=("center" if j <= 1 else "left"), indent=(0 if j <= 1 else 1))
            c.border = _kenar(sol=(j == 0), sag=(j == n - 1), alt=son)
            yuk = max(yuk, satir_yuksekligi(v, genislikler[j], 9, 15))
        ws.row_dimensions[r].height = yuk
        r += 1
    return r + 1


def kutu_alan(ws, r0, c0, sutunlar, satirlar, renk, baslik):
    """Etiket-değer kutusu (iki sütun): [(etiket, değer, biçim), ...]"""
    c1 = c0 + 1
    r = kutu_baslik(ws, r0, c0, c1, baslik, renk)
    koyu, acik = TON.get(renk, TON[GRI])
    e_en = max(en(e, 10) for e, _v, _f in satirlar) if satirlar else 20
    d_en = max(en(bicimli(v, f), 10, True) for _e, v, f in satirlar) if satirlar else 14
    ws.column_dimensions[L(c0)].width = max(ws.column_dimensions[L(c0)].width or 0, e_en)
    ws.column_dimensions[L(c1)].width = max(ws.column_dimensions[L(c1)].width or 0, d_en)
    for i, (etiket, deger, fmt) in enumerate(satirlar):
        son = (i == len(satirlar) - 1)
        a = ws.cell(row=r, column=c0, value=etiket)
        a.font = Font(size=9, color="404040")
        a.alignment = Alignment(vertical="center", indent=1)
        a.fill = PatternFill("solid", fgColor=(koyu if i % 2 == 0 else acik))
        a.border = _kenar(sol=True, alt=son)
        b = ws.cell(row=r, column=c1, value=deger)
        if fmt:
            b.number_format = fmt
        b.font = Font(size=9, bold=True, color="1A1A1A")
        b.alignment = Alignment(horizontal="right", vertical="center")
        b.fill = PatternFill("solid", fgColor=(koyu if i % 2 == 0 else acik))
        b.border = _kenar(sag=True, alt=son)
        ws.row_dimensions[r].height = 15
        r += 1
    return r + 1
