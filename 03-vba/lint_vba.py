# SPDX-License-Identifier: MIT
# -*- coding: utf-8 -*-
"""Uretilen .bas / .cls dosyalarinda derleme oncesi yakalanabilecek hatalari arar.

Neden: VBA derleme hatasi Excel'i VBE kesme moduna sokar; otomasyon orada kilitlenir ve
is 10 dakika timeout ile biter. Bu yuzden hatalar ICE AKTARMADAN ONCE burada yakalanir.

Kontroller
  1. Modul duzeyi bildirim (Dim/Private/Public/Const/Type/Declare) ilk yordamdan SONRA gelemez.
  2. Sinif modulunde (.cls) "Public Const" yasaktir.
  3. Cagrilan ama hicbir modulde tanimlanmayan yordam (yerlesikler haric) -> uyari.
  4. Sub/Function ile End Sub/End Function dengesi.
"""
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BAS_RE = re.compile(r"^\s*(?:Public\s+|Private\s+|Friend\s+)?(?:Static\s+)?(Sub|Function|Property\s+\w+)\s+(\w+)", re.I)
SON_RE = re.compile(r"^\s*End\s+(Sub|Function|Property)\b", re.I)
# Modul duzeyi bildirim. Iki bicim vardir, IKISI de yakalanmalidir:
#   1) anahtar kelimeli  : Public Const X As ... / Dim X / Private Type ...
#   2) anahtar kelimesiz : Public g_GuvHata As String  ya da  Public g_Tas() As clsTasinmaz
# 25.09.2026'da 2. bicim kacirildi; bildirim prosedurler arasina konunca Excel VBE kesme
# kipine girdi ve COM otomasyonu 10 dakika kilitlendi. Asagidaki desen ikisini de gorur.
BILDIRIM_RE = re.compile(
    r"^\s*(?:(?:Public|Private|Global)\s+"
    r"(?:Dim|Const|Type|Declare|Enum|WithEvents|[A-Za-z_]\w*\s+As\s+\w|[A-Za-z_]\w*\s*\()"
    r"|\s*(?:Dim|Const|Type|Declare|Enum|WithEvents)\b)", re.I)
CAGRI_RE = re.compile(r"\b([A-Z][a-z0-9]+_[A-Za-z0-9_]+)\b")   # yordam adi: Onek_Ad
SABIT_RE = re.compile(r"^\s*(?:Public|Private|Global)?\s*Const\s+(\w+)", re.I)
GENEL_RE = re.compile(r"^\s*(?:Public|Global)\s+(?!Type\b|Enum\b|Declare\b|Function\b|Sub\b|Property\b|WithEvents\b)(?:Const\s+)?(\w+)", re.I)   # Public modul degiskeni/sabiti (yalniz .bas)


VBA_ANAHTAR = set("""on to is as and or not if then else elseif for next each in step do loop while wend until with end sub
function property dim set let get call exit goto gosub select case resume new nothing true false me mod xor eqv imp like
byval byref optional paramarray type enum const private public static redim preserve erase stop return open close print
input line date string integer long double boolean variant object single currency byte""".split())


def bildirilen_adlar(duz):
    """Dim / Private / Public / Static bildirimindeki degisken adlari (parantez icindeki virgul bolmez)."""
    m = re.match(r"(?i)^(Dim|Private|Public|Static)\s+(?!(?:Sub|Function|Property|Declare|Type|Enum|Const|WithEvents)\b)(.*)$", duz)
    if not m:
        return []
    govde, parca, derin, tirnak, adlar = m.group(2), "", 0, False, []
    for ch in govde:
        if ch == '"':
            tirnak = not tirnak
        if not tirnak and ch == "'":
            break
        if not tirnak and ch == ":" and derin == 0:
            break
        if not tirnak:
            derin += (ch == "(") - (ch == ")")
        if ch == "," and derin == 0 and not tirnak:
            adlar.append(parca); parca = ""
        else:
            parca += ch
    adlar.append(parca)
    out = []
    for a in adlar:
        mm = re.match(r"\s*([A-Za-z_][A-Za-z0-9_]*)", a)
        if mm:
            out.append(mm.group(1))
    return out


def denetle():
    hatalar, tanimli, cagrilar = [], set(), {}
    genel = {}          # VBA'da Public ad alani TEK'tir: ayni ad iki modulde tanimlanamaz
    dosyalar = sorted(f for f in os.listdir(HERE) if f.endswith((".bas", ".cls")))
    for ad in dosyalar:
        metin = io.open(os.path.join(HERE, ad), encoding="cp1254").read()
        satirlar = metin.splitlines()
        ilk_yordam, derinlik, acik = 0, 0, []
        for i, s in enumerate(satirlar, start=1):
            duz = s.strip()
            if duz.startswith("'") or not duz:
                continue
            # 13.10.2026: degisken adi VBA ANAHTAR SOZCUGU olamaz - "Dim oN As Long" (VBA buyuk-kucuk harf ayirmaz: On)
            # derleme hatasi verdi, Excel VBE kesme kipinde asili kaldi ve kullanicinin ekraninda acildi.
            for _ad in bildirilen_adlar(duz):
                if _ad.lower() in VBA_ANAHTAR:
                    hatalar.append(f"{ad}:{i} '{_ad}' VBA anahtar sozcugu, degisken adi olamaz: {duz[:60]}")
            m = BAS_RE.match(s)
            if m and derinlik == 0:
                derinlik = 1
                acik.append((i, m.group(2)))
                tanimli.add(m.group(2).lower())
                if not ilk_yordam:
                    ilk_yordam = i
                continue
            if SON_RE.match(s):
                if derinlik == 0:
                    hatalar.append(f"{ad}:{i} eslesmeyen 'End {SON_RE.match(s).group(1)}'")
                derinlik = 0
                if acik:
                    acik.pop()
                continue
            if derinlik == 0:
                ms = SABIT_RE.match(s)
                if ms:
                    tanimli.add(ms.group(1).lower())
                mg = GENEL_RE.match(s) if ad.endswith(".bas") else None
                if mg:          # sinif uyeleri genel ad alaninda degildir, .cls atlanir
                    anahtar = mg.group(1).lower()
                    if anahtar in genel:
                        hatalar.append(f"{ad}:{i} '{mg.group(1)}' zaten {genel[anahtar]} icinde tanimli "
                                       f"(VBA Public ad alani tektir - derleme hatasi)")
                    else:
                        genel[anahtar] = f"{ad}:{i}"
                if ilk_yordam and BILDIRIM_RE.match(s):
                    hatalar.append(f"{ad}:{i} modul duzeyi bildirim ilk yordamdan ({ilk_yordam}. satir) SONRA: {duz[:60]}")
                if ad.endswith(".cls") and re.match(r"^\s*Public\s+Const\b", s, re.I):
                    hatalar.append(f"{ad}:{i} sinif modulunde 'Public Const' kullanilamaz: {duz[:60]}")
            else:
                # Dize sabitleri ve satir sonu yorumu cagri degildir: "World_Imagery" gibi URL parcalari
                # yordam adi sanilmasin (27.09.2026, mod_Kml harita URL'leri).
                kod = re.sub(r'"[^"]*"', '""', s)
                kod = kod.split("'")[0]
                for c in CAGRI_RE.findall(kod):
                    cagrilar.setdefault(c.lower(), (ad, i, c))
        if derinlik != 0 and acik:
            hatalar.append(f"{ad}:{acik[-1][0]} '{acik[-1][1]}' kapatilmamis")

    for anahtar, (ad, i, c) in sorted(cagrilar.items()):
        if anahtar not in tanimli and not anahtar.startswith(("g_", "sh_", "tb_", "vb")):
            hatalar.append(f"{ad}:{i} tanimsiz olabilir: {c}")

    # --- TANIMSIZ SABIT: VBA'da tanimsiz bir SABIT de derleme hatasidir ama yukaridaki cagri denetimi
    #     yalnizca YORDAM arar. 30.09.2026'da uret_pano.py'de sabit ureten yer tutucu, sablonun ICINE duz
    #     metin olarak dustu; GRF_* sabitleri hic uretilmedi ve lint 'temiz' dedi. Bu denetim onu yakalar.
    #     Olcut dar: BUYUK_HARF_ALT_TIRE bicimli, proje sabiti gorunumundeki adlar.
    sabit_re = re.compile(r'\b([A-Z][A-Z0-9]*_[A-Z0-9_]{2,})\b')
    bildirim_re = re.compile(r'^(?:Public|Private|Global|Dim)?\s*(?:Const)?\s*([A-Za-z_]\w*)', re.IGNORECASE)
    bildirilen, kullanilan = set(), {}
    for ad in dosyalar:
        metin = io.open(os.path.join(HERE, ad), encoding='cp1254').read()
        for i, satir in enumerate(metin.splitlines(), 1):
            duz = satir.strip()
            if duz.startswith("'"):
                continue
            # bildirim: sabit / degisken / YORDAM adi (yordam adi da sabit gorunumunde olabilir:
            #           'Private Function HARITA_PAY_ORAN()' - ilk surumde yanlis bulgu vermisti)
            mb = (re.match(r'(?:Public|Private|Global|Friend)\s+(?:Static\s+)?(?:Function|Sub)\s+([A-Za-z_]\w*)', duz)
                 or re.match(r'(?:Function|Sub)\s+([A-Za-z_]\w*)', duz)
                 or re.match(r'(?:Public|Private|Global|Dim)\s+(?:Const\s+)?([A-Za-z_]\w*)', duz)
                 or re.match(r'Const\s+([A-Za-z_]\w*)', duz))
            if mb:
                bildirilen.add(mb.group(1).upper())
            kod = re.sub(r'"[^"]*"', '', satir).split("'")[0]
            for c in sabit_re.findall(kod):
                kullanilan.setdefault(c.upper(), (ad, i, c))
    for c, (ad, i, ham) in sorted(kullanilan.items()):
        if c not in bildirilen and not c.startswith(('VB', 'XL', 'MSO', 'PP', 'WD')):
            hatalar.append(f'{ad}:{i} TANIMSIZ SABIT: {ham}')

    # --- 6) KOD SATIRI VIRGULLE BITEMEZ. VBA'da satir devami ' _' ile yapilir; sonu ',' olan satir
    #     SOZDIZIMI HATASIDIR ve TUM makrolari calisamaz hale getirir ("makro bu kitapta olmayabilir").
    #     02.10.2026: uret_harita.py'de bitisik Python dizeleri birlesince HRT_TANIM satiri
    #     '...",' seklinde bitip yorumu icine aldi; sabit "tanimli" gorundugu icin 5. denetim de
    #     yakalamadi. Zincir 4 tur bosa kostu - bu kural onu ilk turda yakalar.
    for ad in dosyalar:
        metin = io.open(os.path.join(HERE, ad), encoding='cp1254').read()
        for i, satir in enumerate(metin.splitlines(), 1):
            duz = satir.strip()
            if not duz or duz.startswith("'"):
                continue
            kod = re.sub(r'"[^"]*"', '""', duz).split("'")[0].rstrip()
            if kod.endswith(','):
                hatalar.append(f"{ad}:{i} KOD SATIRI VIRGULLE BITIYOR (satir devami ' _' olmali): {duz[:70]}")

    # --- TAZELIK: uret_*.py duzenlenip yeniden calistirilmadiysa .bas dosyalari BAYATTIR.
    #     24.09.2026'da tam olarak bu oldu: ANA_SAYFA yeniden duzenlendi, KPI adresleri uret_io.py'de
    #     degisti ama uret_io.py calistirilmadi; motor eski hucrelere yazdi, panel kaydi. Testler ve
    #     model farki bunu YAKALAMAZ (hesap dogru, yazdigi yer yanlis) - bu yuzden lint yakalar.
    klasor = HERE
    kaynaklar = [f for f in os.listdir(klasor) if f.startswith("uret_") and f.endswith(".py")]
    if dosyalar and kaynaklar:
        en_yeni_bas = max(os.path.getmtime(os.path.join(klasor, f)) for f in dosyalar)
        for f in sorted(kaynaklar):
            if os.path.getmtime(os.path.join(klasor, f)) > en_yeni_bas + 1:
                hatalar.append(f"{f} uretilen VBA dosyalarindan YENI - once 'python {f}' calistirin "
                               f"(bayat .bas ice aktarilirsa motor eski hucrelere yazar)")

    print(f"{len(dosyalar)} dosya denetlendi, {len(tanimli)} yordam")
    for h in hatalar:
        print("  HATA " + h)
    return 1 if hatalar else 0


if __name__ == "__main__":
    sys.exit(denetle())
