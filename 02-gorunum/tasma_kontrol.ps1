# SPDX-License-Identifier: MIT
<#
    GORUNUM DENETCISI — "kutucuga sigmayan bir yazi rakam olmasin" (kullanici, 24.09.2026)

    Kullanicinin gozle yakalayabilecegi her kusur sinifini OLCEREK bulur. Sekiz kontrol:

      1. SAYI SIGMIYOR       : hucre "###" gosteriyor (Excel bunu yalniz sayi/tarih icin yapar - kesin gosterge)
      2. METIN SIGMIYOR      : tasma YONU hizalamaya baglidir - sola yasli SAGA, saga yasli SOLA tasar;
                               ilgili komsu doluysa metin kirpilir. Gereken genislik gercek Excel'e
                               AutoFit ile OLCTURULUR, tahmin edilmez.
      3. YAZI SATIRA SIGMIYOR: sarmalanan / birlesik hucrenin metni satir yuksekligini asiyor
      4. SEKIL ALTINDA KALAN : dugme ya da logo, dolu bir hucrenin ustunu ortuyor
      5. BIRLESTIRME SAKLIYOR: birlesik alanin sol ust disindaki bir hucrede veri var (gorunmez)
      6. GIZLI SATIR/SUTUN   : gizlenmis satir ya da sutunda dolu hucre var (kullanici goremez)
      7. BICIM EKSIK         : buyuk sayi "General" bicimde - binlik ayraci ve para birimi yok
      8. YAZDIRMA ALANI DISI : yazdirma alani tanimli ama dolu hucreler disinda kaliyor
     11. TABLO DISINA TASIYOR   : tablo hucresinin metni tablonun kenarini asiyor (komsu bos olsa da) - 28.09.2026
      7b TARIH BICIMI EKSIK      : basligi TARIH olan sutunda seri sayi (46097) - 28.09.2026
     10. SEKILLER CAKISIYOR / CIZGIYI GECIYOR : ust seritteki dugmeler birbirine biniyor ya da dugme/not
                               tur cizgisinin altina sarkiyor (not metni AutoSize ile OLCULUR) - 28.09.2026
      9. YAZI SEKIL ALTINA TASIYOR : komsu hucreler BOS oldugu icin yazi onlarin uzerine tasiyor,
                               ama o bosluklarin ustunde bir dugme/logo duruyor -> cumlenin sonu okunmaz.
                               (4. kontrol yalnizca DOLU hucreyi orten sekli gorur; bu kontrol tasan
                               yaziyi gorur. Kullanici 24.09.2026: "burda gorunmeyen bir yazi var".)

    Kitaba HICBIR SEY YAZMAZ (gecici olcum sayfasi silinir, dosya kaydedilmez).

    Kullanim:
      pwsh -STA -File tasma_kontrol.ps1 -Dosya "...xlsm" [-Sayfalar "ANA_SAYFA;SENARYO"] [-Cikti "rapor.txt"]
      (-STA: agir kitaplarda COM mesaj filtresi ancak STA is parcaciginda calisir)
#>
param(
    [Parameter(Mandatory = $true)][string]$Dosya,
    [string]$Sayfalar = "",
    [string]$Cikti = "",
    [int]$EnFazlaSatir = 400
)
$ErrorActionPreference = "Stop"
$Dosya = [IO.Path]::GetFullPath($Dosya.Replace("/", "\"))
if ($Cikti) { $Cikti = [IO.Path]::GetFullPath($Cikti.Replace("/", "\")) }

function Bekle($x) {
    for ($k = 0; $k -lt 600; $k++) { try { if ($x.Ready) { return } } catch { } Start-Sleep -Milliseconds 250 }
    throw "Excel hazir olmadi"
}
function Oku([scriptblock]$sb) {
    # Deger donduren COM cagrisi icin yineleme (Excel mesgulse 0x80010001 / 0x8001010A verir).
    # YALNIZ SKALER icin: COM Range dondurulurse PowerShell onu hucre dizisine duzlestirir.
    for ($k = 0; $k -lt 240; $k++) {
        try { return (& $sb) }
        catch { if ($_.Exception.Message -match '0x8001010A|0x80010001') { Start-Sleep -Milliseconds 250 } else { throw } }
    }
    throw "Excel mesgul kaldi (okuma)"
}

function Yinele([scriptblock]$sb) {
    for ($k = 0; $k -lt 240; $k++) {
        try { [void](& $sb); return }
        catch { if ($_.Exception.Message -match '0x8001010A|0x80010001') { Start-Sleep -Milliseconds 250 } else { throw } }
    }
    throw "Excel mesgul kaldi"
}

# ---------------------------------------------------------------- COM MESAJ FILTRESI
# Agir kitaplarda Excel mesgulken her COM cagrisi 0x80010001 (RPC_E_CALL_REJECTED) verir.
# Her cagriyi tek tek yinelemek yerine standart cozum: IOleMessageFilter kaydet, reddedilen
# cagri OTOMATIK yinelensin. YALNIZ STA is parcaciginda calisir -> betik `pwsh -STA` ile
# cagrilmali; degilse filtre atlanir ve Yinele/Oku sarmalayicilari devreye girer.
$filtreVar = $false
if ([Threading.Thread]::CurrentThread.GetApartmentState() -eq 'STA') {
    if (-not ("ComFiltre.MesajFiltresi" -as [type])) {
        Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
namespace ComFiltre {
  [ComImport, Guid("00000016-0000-0000-C000-000000000046"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  public interface IOleMessageFilter {
    [PreserveSig] int HandleInComingCall(int dwCallType, IntPtr hTaskCaller, int dwTickCount, IntPtr lpInterfaceInfo);
    [PreserveSig] int RetryRejectedCall(IntPtr hTaskCallee, int dwTickCount, int dwRejectType);
    [PreserveSig] int MessagePending(IntPtr hTaskCallee, int dwTickCount, int dwPendingType);
  }
  public class MesajFiltresi : IOleMessageFilter {
    [DllImport("Ole32.dll")] private static extern int CoRegisterMessageFilter(IOleMessageFilter yeni, out IOleMessageFilter eski);
    public static void Kaydet() { IOleMessageFilter eski; CoRegisterMessageFilter(new MesajFiltresi(), out eski); }
    public static void Kaldir() { IOleMessageFilter eski; CoRegisterMessageFilter(null, out eski); }
    int IOleMessageFilter.HandleInComingCall(int a, IntPtr b, int c, IntPtr d) { return 0; }
    int IOleMessageFilter.RetryRejectedCall(IntPtr a, int tick, int tur) {
      if (tur == 2 && tick < 120000) return 150;   // SERVERCALL_RETRYLATER -> 150 ms sonra yeniden dene (en cok 2 dk)
      return -1;                                    // vazgec
    }
    int IOleMessageFilter.MessagePending(IntPtr a, int b, int c) { return 2; }   // PENDINGMSG_WAITDEFPROCESS
  }
}
"@
    }
    [ComFiltre.MesajFiltresi]::Kaydet()
    $filtreVar = $true
}

$rapor = New-Object System.Text.StringBuilder
$istenen = @{}
foreach ($s in $Sayfalar.Split(";")) { if ($s) { $istenen[$s.Trim()] = $true } }

$xl = New-Object -ComObject Excel.Application
$xl.Visible = $false
$xl.DisplayAlerts = $false
$xl.EnableEvents = $false
$xl.AutomationSecurity = 1
$toplam = 0
$sayac = @{}
try {
    $wb = $xl.Workbooks.Open($Dosya, 0, $true)     # salt okunur
    Bekle $xl
    # Agir kitaplarda (v8: 21 sayfa, 120 sutunluk matrisler) acilis hesabi 20+ saniye surer ve o
    # sirada her COM cagrisi 0x80010001 (RPC_E_CALL_REJECTED) ile reddedilir. Hesap BITENE kadar
    # bekle, sonra ELLE hesaba al: olcum sayfasindaki AutoFit'ler yeniden hesap tetiklemesin.
    for ($k = 0; $k -lt 1200; $k++) {
        $durum = -1
        try { $durum = $xl.CalculationState } catch { }
        if ($durum -eq 0) { break }                  # xlDone
        Start-Sleep -Milliseconds 250
    }
    Yinele { $xl.Calculation = -4135 }              # xlCalculationManual (dosya kaydedilmez)

    # Kitap YAPI KORUMASI varsa (lockStructure=1, parolasiz) sayfa eklenemez:
    # "Sheets sinifinin Add ozelligi alinamiyor". Gecici olarak kaldirilir, is bitince geri konur.
    # Dosya SALT OKUNUR acildigi ve KAYDEDILMEDIGI icin kitapta kalici bir degisiklik olmaz.
    $yapiKorumasi = $false
    try { $yapiKorumasi = $wb.ProtectStructure } catch { }
    if ($yapiKorumasi) { try { $wb.Unprotect() } catch { } }

    # olcum sayfasi: metinleri ayni yazi tipiyle yazip AutoFit ile GERCEK olcuyu aliriz
    $olc = $wb.Worksheets.Add()
    $olc.Name = "_OLCUM_GECICI"

    # IDARENIN KLONLANAN PANOLARI DENETIM DISI (30.09.2026). Kullanici: "gorunumu degistirme,
    # birebir aynisi olsun". O panolar idarenin kendi duzenidir; KPI kutulari bilincli olarak birbirine
    # deger, harita renk ornegi kutularinin uzerine biner. Dedektor bulgusu duzeltilemez - duzeltmek
    # "gorunumu degistirme" sartini bozar. Panolarin yazdirma alani ve olcegi v8'in kendisinden gelir.
    $PANO_KLON = @{ "PROTOKOL ÖZETİ" = $true; "SUNUM ÖZETİ 2" = $true; "MAHSUP ÖZETİ" = $true }

    foreach ($ws in $wb.Worksheets) {
        if ($ws.Name -eq "_OLCUM_GECICI") { continue }
        if ($PANO_KLON.ContainsKey($ws.Name)) { "  $($ws.Name) : idarenin klon panosu - denetim disi"; continue }
        if ($istenen.Count -gt 0 -and -not $istenen.ContainsKey($ws.Name)) { continue }
        $gorunur = $ws.Visible
        if ($gorunur -ne -1) { $ws.Visible = -1 }

        # COM Range bir fonksiyondan DONDURULMEZ: PowerShell onu hucrelere duzlestirir (proje dersi).
        # Aralik dogrudan alinir, yalniz SKALER okumalar Oku{} ile yinelenir.
        $kul = $null
        Yinele { $script:kul = $ws.UsedRange }
        $sr = Oku { $kul.Row }; $sc = Oku { $kul.Column }
        $nr = [Math]::Min((Oku { $kul.Rows.Count }), $EnFazlaSatir); $nc = Oku { $kul.Columns.Count }
        if ($nr -lt 1 -or $nc -lt 1) { if ($gorunur -ne -1) { $ws.Visible = $gorunur }; continue }
        $bulgu = @()

        # ---------------------------------------------------------------- 4) SEKIL ALTINDA KALAN
        # Dugme / logo dolu bir hucreyi ortuyorsa icerik okunamaz. Sekil alani hucre araligina cevrilir.
        $ortulu = @{}
        $kapali = @{}          # sekil altinda kalan TUM hucreler (bos olsalar da) - 9. kontrol icin
        foreach ($sh in $ws.Shapes) {
            $r1 = 0
            try {
                $r1 = $sh.TopLeftCell.Row;     $c1 = $sh.TopLeftCell.Column
                $r2 = $sh.BottomRightCell.Row; $c2 = $sh.BottomRightCell.Column
            } catch { continue }
            if ($r1 -eq 0) { continue }
            for ($r = $r1; $r -le $r2; $r++) {
                for ($c = $c1; $c -le $c2; $c++) {
                    $kapali["$r|$c"] = $sh.Name
                    $h = $ws.Cells.Item($r, $c)
                    $vv = $h.Value2
                    if ($null -ne $vv -and $vv -ne "") {
                        $an = $h.Address(0, 0)
                        if (-not $ortulu.ContainsKey($an)) {
                            $ortulu[$an] = $true
                            $bulgu += [pscustomobject]@{
                                Hucre = $an; Sorun = "SEKIL ALTINDA KALIYOR"
                                Mevcut = $sh.Name; Gereken = "-"; Icerik = "" + $h.Text
                            }
                        }
                    }
                }
            }
        }

        # ---------------------------------------------------------------- hucre dongusu
        for ($i = 1; $i -le $nr; $i++) {
            $satirGizli = $ws.Rows.Item($sr + $i - 1).Hidden
            for ($j = 1; $j -le $nc; $j++) {
                $h = $ws.Cells.Item($sr + $i - 1, $sc + $j - 1)
                $v = Oku { $h.Value2 }
                if ($null -eq $v -or $v -eq "") { continue }
                $gorunen = "" + (Oku { $h.Text })
                $adres = Oku { $h.Address(0, 0) }

                # ---- 6) GIZLI SATIR / SUTUN
                # 08.10.2026: satis takibi KAPALI profilde (SATIS_TAKIBI gizli) kartin satis blogu BILEREK gizlidir
                if ($satirGizli -and $ws.Name -eq "TASINMAZ_KARTI" -and $wb.Worksheets.Item("SATIS_TAKIBI").Visible -ne -1) { continue }
                # 12.10.2026 BILINCLI ISTISNA: ÖZET VERİ'nin eski v8 satirlari (hicbir panonun okumadigi) grafik_atolyesi.ps1
                # TabloAktarma tarafindan GIZLENIR; ustte nedeni yazar ("Satır 11–86 gizli: ...")
                if ($satirGizli -and $ws.Name -eq "ÖZET VERİ") { continue }
                if ($satirGizli -or $ws.Columns.Item($sc + $j - 1).Hidden) {
                    $bulgu += [pscustomobject]@{
                        Hucre = $adres; Sorun = "GIZLI SATIR/SUTUNDA VERI"
                        Mevcut = "-"; Gereken = "-"; Icerik = $gorunen
                    }
                    continue
                }

                # ---- 5) BIRLESTIRMENIN SAKLADIGI VERI (sol ust disinda deger)
                if ($h.MergeCells) {
                    $ma = $h.MergeArea
                    if ($ma.Row -ne $h.Row -or $ma.Column -ne $h.Column) {
                        $bulgu += [pscustomobject]@{
                            Hucre = $adres; Sorun = "BIRLESTIRME SAKLIYOR"
                            Mevcut = $ma.Address(0, 0); Gereken = "-"; Icerik = "" + $v
                        }
                        continue
                    }
                }

                # ---- 1) SAYI SIGMIYOR
                if ($gorunen -match '^#+$' -and $v -isnot [string]) {
                    $bulgu += [pscustomobject]@{
                        Hucre = $adres; Sorun = "SAYI SIGMIYOR (###)"
                        Mevcut = [math]::Round($h.ColumnWidth, 1); Gereken = "?"; Icerik = "" + $v
                    }
                    continue
                }

                # ---- 7b) TARIH BICIMI EKSIK: basligi TARIH olan sutunda seri sayi (46097) gorunuyor (FIFO KAPANDIGI TARIH, 28.09.2026)
                if ($v -isnot [string] -and ($h.NumberFormat -eq "General" -or $h.NumberFormat -eq "Genel") -and [double]$v -ge 30000 -and [double]$v -le 80000) {
                    $bas = ""
                    try {
                        $loT = $h.ListObject
                        if ($null -ne $loT) { $bas = "" + $loT.HeaderRowRange.Cells.Item(1, $h.Column - $loT.Range.Column + 1).Value2 }
                    } catch { }
                    if ($bas -eq "") { try { $bas = "" + $ws.Cells.Item(4, $h.Column).Value2 } catch { } }
                    if ($bas.ToUpperInvariant() -like "*TARIH*" -or $bas.ToUpperInvariant() -like "*TARİH*") {
                        $bulgu += [pscustomobject]@{
                            Hucre = $adres; Sorun = "TARIH BICIMI EKSIK (seri sayi)"
                            Mevcut = "General"; Gereken = "dd.mm.yyyy"; Icerik = "" + $v + "  (" + $bas + ")"
                        }
                        continue
                    }
                }
                # ---- 7) BICIM EKSIK: buyuk sayi General bicimde (ada/parsel gibi kucuk sayilar elenir)
                # Turkce Excel NumberFormat icin "Genel" dondurur (28.09.2026'ya kadar bu kural HIC calismamisti)
                if ($v -isnot [string] -and ($h.NumberFormat -eq "General" -or $h.NumberFormat -eq "Genel")) {
                    if ([math]::Abs([double]$v) -ge 100000) {
                        $bulgu += [pscustomobject]@{
                            Hucre = $adres; Sorun = "BICIM EKSIK (General, buyuk sayi)"
                            Mevcut = "General"; Gereken = "#,##0.00"; Icerik = "" + $v
                        }
                    }
                }

                # ---- 3) YUKSEKLIK (yalniz GERCEKTEN sarmalanan hucre)
                #      Birlesik ama WrapText=False olan hucre sarmalanmaz, YATAY tasar -> 2/9. kontrole birak.
                #      (24.09.2026: TASINMAZ_KARTI B2 boyleydi; eski kod onu "sarmalaniyor" sanip olcuyordu.)
                if ($h.WrapText) {
                    $alan = if ($h.MergeCells) { $h.MergeArea } else { $h }
                    $toplamEn = 0
                    foreach ($c in $alan.Columns) { $toplamEn += $c.ColumnWidth }
                    $yuk = 0
                    foreach ($r in $alan.Rows) { $yuk += $r.RowHeight }
                    if ($toplamEn -gt 250) { continue }      # Excel siniri; bu genislikte kirpilmaz
                    $o = $olc.Range("A1")
                    Yinele { $olc.Columns.Item(1).ColumnWidth = $toplamEn }
                    Yinele { $o.WrapText = $true }
                    # Karisik bicimli (rich text) hucrede Font.Bold/Size NULL doner - varsayilana cek.
                    $fb = $h.Font.Bold; if ($null -eq $fb) { $fb = $false }
                    $fs = $h.Font.Size; if ($null -eq $fs) { $fs = 11 }
                    Yinele { $o.Font.Size = $fs }
                    Yinele { $o.Font.Bold = $fb }
                    Yinele { $o.Value2 = $gorunen }
                    Yinele { $olc.Rows.Item(1).AutoFit() }
                    $gereken = $olc.Rows.Item(1).RowHeight
                    if ($gereken -gt $yuk + 1.5) {
                        $bulgu += [pscustomobject]@{
                            Hucre = $adres; Sorun = "YAZI SATIRA SIGMIYOR"
                            Mevcut = [math]::Round($yuk, 1); Gereken = [math]::Round($gereken, 1); Icerik = $gorunen
                        }
                    }
                    continue
                }

                # ---- 2) METIN SIGMIYOR (tasma yonu hizalamaya bagli)
                if ($v -is [string]) {
                    $hiz = $h.HorizontalAlignment
                    $bakSag = ($hiz -eq -4131 -or $hiz -eq 1 -or $hiz -eq -4108)   # xlLeft / General / Center
                    $bakSol = ($hiz -eq -4152 -or $hiz -eq -4108)                  # xlRight / Center

                    # Birlesik (ama sarmalanmayan) hucrede tasma birlesmenin DISINDAN baslar
                    $solSut = $sc + $j - 1
                    $sagSut = $sc + $j - 1
                    $kendiEn = $h.ColumnWidth
                    if ($h.MergeCells) {
                        $ma = $h.MergeArea
                        $solSut = $ma.Column
                        $sagSut = $ma.Column + $ma.Columns.Count - 1
                        $kendiEn = 0
                        foreach ($c in $ma.Columns) { $kendiEn += $c.ColumnWidth }
                    }
                    $engel = $false
                    # Birlesik hucre komsuya tasmaz, birlesme sinirinda KIRPILIR: komsu bos olsa da engel say
                    if ($h.MergeCells) { $engel = $true }
                    if ($bakSag) {
                        $k = $ws.Cells.Item($sr + $i - 1, $sagSut + 1)
                        if ($null -ne $k.Value2 -and $k.Value2 -ne "") { $engel = $true }
                    }
                    if ($bakSol -and ($solSut - 1) -ge 1) {
                        $k = $ws.Cells.Item($sr + $i - 1, $solSut - 1)
                        if ($null -ne $k.Value2 -and $k.Value2 -ne "") { $engel = $true }
                    }
                    # On eleme: kisa yazi hicbir zaman tasmaz (olcum pahalidir, bosuna yapma)
                    if (-not $engel -and ($gorunen.Length * 0.85) -lt $kendiEn) { continue }

                    $o = $olc.Range("A1")
                    Yinele { $o.WrapText = $false }
                    # Karisik bicimli (rich text) hucrede Font.Bold/Size NULL doner - varsayilana cek.
                    $fb = $h.Font.Bold; if ($null -eq $fb) { $fb = $false }
                    $fs = $h.Font.Size; if ($null -eq $fs) { $fs = 11 }
                    Yinele { $o.Font.Size = $fs }
                    Yinele { $o.Font.Bold = $fb }
                    Yinele { $o.Value2 = $gorunen }
                    Yinele { $olc.Columns.Item(1).AutoFit() }
                    $gereken = $olc.Columns.Item(1).ColumnWidth
                    $mevcut = $kendiEn
                    if ($gereken -le $mevcut + 0.6) { continue }

                    if ($engel) {
                        # ---- 2) komsu DOLU: yazi kirpilir
                        $yon = if ($bakSol) { "sola" } else { "saga" }
                        $bulgu += [pscustomobject]@{
                            Hucre = $adres; Sorun = "METIN SIGMIYOR ($yon tasiyor)"
                            Mevcut = [math]::Round($mevcut, 1); Gereken = [math]::Round($gereken, 1); Icerik = $gorunen
                        }
                        continue
                    }

                    # ---- 9) komsu BOS: yazi tasar ve gorunur... SEKIL ALTINA girmiyorsa.
                    #      Tasma seridini yuru, ustunde dugme/logo olan ilk sutunu bul.
                    $rr = $sr + $i - 1
                    $cc = if ($bakSol) { $solSut } else { $sagSut }
                    $kalan = $gereken - $mevcut
                    $adim = if ($bakSol) { -1 } else { 1 }
                    $ustundeki = ""
                    $nerede = ""
                    $k = $cc
                    while ($kalan -gt 0) {
                        $k += $adim
                        if ($k -lt 1 -or $k -gt 16384) { break }
                        if ($kapali.ContainsKey("$rr|$k")) {
                            $ustundeki = $kapali["$rr|$k"]
                            $nerede = $ws.Cells.Item($rr, $k).Address(0, 0)
                            break
                        }
                        $kalan -= $ws.Columns.Item($k).ColumnWidth
                    }
                    if ($ustundeki -ne "") {
                        $bulgu += [pscustomobject]@{
                            Hucre = $adres; Sorun = "YAZI SEKIL ALTINA TASIYOR"
                            Mevcut = "$nerede'den sonrasi gorunmez"; Gereken = $ustundeki; Icerik = $gorunen
                        }
                    }
                    # ---- 11) TABLO DISINA TASIYOR: hucre bir tabloda ve tasma tablonun kenarini asiyor (DURUM metinleri, 28.09.2026)
                    try {
                        $loC = $h.ListObject
                        if ($null -ne $loC -and $ustundeki -eq "") {
                            $loSon = $loC.Range.Column + $loC.Range.Columns.Count - 1
                            $loIlk = $loC.Range.Column
                            $kalan2 = $gereken - $mevcut
                            $k2 = $cc
                            $disari = $false
                            while ($kalan2 -gt 0) {
                                $k2 += $adim
                                if ($k2 -lt 1 -or $k2 -gt 16384) { break }
                                if ($k2 -gt $loSon -or $k2 -lt $loIlk) { $disari = $true; break }
                                $kalan2 -= $ws.Columns.Item($k2).ColumnWidth
                            }
                            if ($disari) {
                                $bulgu += [pscustomobject]@{
                                    Hucre = $adres; Sorun = "TABLO DISINA TASIYOR"
                                    Mevcut = [math]::Round($mevcut, 1); Gereken = [math]::Round($gereken, 1); Icerik = $gorunen
                                }
                            }
                        }
                    } catch { }
                }
            }
        }

        # ---------------------------------------------------------------- 8) YAZDIRMA ALANI DISI
        # BILINCLI ISTISNA (30.09.2026): GRAFIK_PANOSU'nun P/Q sutunlari grafiklerin okudugu VERI AYNASIDIR;
        # yazdirilmamasi duzenin kendisidir (grafik basilir, ham veri basilmaz). Kural o sayfada atlanir.
        $pa = ""
        try { $pa = $ws.PageSetup.PrintArea } catch { }
        if ($pa -and ($ws.Name -eq "GRAFIK_PANOSU" -or $ws.Name -eq "HARITA_PANOSU")) { $pa = "" }
        if ($pa) {
            try {
                $alan = $ws.Range($pa.Replace("$", ""))
                $ar1 = $alan.Row; $ac1 = $alan.Column
                $ar2 = $ar1 + $alan.Rows.Count - 1; $ac2 = $ac1 + $alan.Columns.Count - 1
                $disKalan = 0
                for ($i = 1; $i -le $nr; $i++) {
                    for ($j = 1; $j -le $nc; $j++) {
                        $rr = $sr + $i - 1; $cc = $sc + $j - 1
                        if ($rr -ge $ar1 -and $rr -le $ar2 -and $cc -ge $ac1 -and $cc -le $ac2) { continue }
                        $vv = $ws.Cells.Item($rr, $cc).Value2
                        if ($null -ne $vv -and $vv -ne "") { $disKalan++ }
                    }
                }
                if ($disKalan -gt 0) {
                    $bulgu += [pscustomobject]@{
                        Hucre = "-"; Sorun = "YAZDIRMA ALANI DISINDA VERI"
                        Mevcut = $pa; Gereken = "-"; Icerik = "$disKalan dolu hucre yazdirilmaz"
                    }
                }
            } catch { }
        }

        # ---------------------------------------------------------------- 10) SEKILLER: cakisma / sigmayan yazi / ekran disi / cizgi
        # Kullanici (28.09.2026): "butonlar girismis, yazi cizginin uzerinde... boyle kayma tasma durumlari var mi bul, kalmasin".
        # a) her sekil cifti kesismemeli (kroki_* grubu haric: harita ustune sinir/etiket BILINCLI biner)
        # b) metinli sekilde yazi sekle sigmali (TextRange2.BoundWidth/BoundHeight gercek olcudur)
        # c) sag kenar 1180 pt'yi gecmemeli (yatay kaydirmadan gorunmez - kart dugmeleri 1442'ye uzaniyordu)
        # d) ust seritteki sekil tur cizgisinin (2. satir alti; kartta 3.) altina sarkmamali; not metni AutoSize ile olculur
        try {
            $tumSekil = @($ws.Shapes | Where-Object { $_.Visible -ne 0 })
            $cizgiSatir = 2
            if ($ws.Cells.Item(3, 2).Borders.Item(9).LineStyle -ne -4142 -and $ws.Cells.Item(2, 2).Borders.Item(9).LineStyle -eq -4142) { $cizgiSatir = 3 }
            $cizgiAlt = $ws.Rows.Item($cizgiSatir).Top + $ws.Rows.Item($cizgiSatir).RowHeight + 0.5
            for ($a = 0; $a -lt $tumSekil.Count; $a++) {
                $s1 = $tumSekil[$a]
                $ad1 = "" + $s1.Name
                $alt1 = $s1.Top + $s1.Height
                $ustSerit = $false
                try { $ustSerit = ($s1.TopLeftCell.Row -le 3) } catch { }
                # b) yazi sekle sigiyor mu (dugme, etiket, not, kroki bilgi)
                $metinVar = $false
                try { $metinVar = ($s1.TextFrame2.HasText -ne 0) } catch { }
                if ($metinVar) {
                    $tr = $s1.TextFrame2.TextRange
                    $icEn = $s1.Width - $s1.TextFrame2.MarginLeft - $s1.TextFrame2.MarginRight
                    $icBoy = $s1.Height - $s1.TextFrame2.MarginTop - $s1.TextFrame2.MarginBottom
                    $sarma = $false
                    try { $sarma = ($s1.TextFrame2.WordWrap -ne 0) } catch { }
                    $bw = [double]$tr.BoundWidth; $bh = [double]$tr.BoundHeight
                    if ($ad1 -eq "notSayfa") {
                        $eskiBoy = $s1.Height
                        $s1.TextFrame2.AutoSize = 1
                        $bh = $s1.Height - $s1.TextFrame2.MarginTop - $s1.TextFrame2.MarginBottom
                        $alt1 = $s1.Top + $s1.Height
                        $s1.TextFrame2.AutoSize = 0
                        $s1.Height = $eskiBoy
                    }
                    if (($bh -gt $icBoy + 1.5) -or ((-not $sarma) -and ($bw -gt $icEn + 1.5))) {
                        $bulgu += [pscustomobject]@{
                            Hucre = $ad1; Sorun = "SEKIL YAZISI SIGMIYOR"
                            Mevcut = ([Math]::Round($icEn) + "x" + [Math]::Round($icBoy)); Gereken = ([Math]::Round($bw) + "x" + [Math]::Round($bh))
                            Icerik = ("" + $tr.Text)
                        }
                    }
                }
                # c) ekran disi
                # atl|* = GRAFIK_PANOSU atolyesindeki GERCEK BOYUTLU pano grafigi kopyasi: bilincli olarak genis (12.10.2026)
                if ($s1.Left + $s1.Width -gt 1180.5 -and $ad1 -notlike "kroki_*" -and $ad1 -notlike "atl|*") {
                    $bulgu += [pscustomobject]@{
                        Hucre = $ad1; Sorun = "SEKIL EKRAN DISINDA"
                        Mevcut = [Math]::Round($s1.Left + $s1.Width); Gereken = 1180; Icerik = "sag kenar; yatay kaydirmadan gorunmez"
                    }
                }
                # d) ust seritte cizgiyi gecen
                if ($ustSerit -and ($ad1 -like "btn*" -or $ad1 -eq "notSayfa") -and $alt1 -gt $cizgiAlt) {
                    $bulgu += [pscustomobject]@{
                        Hucre = $ad1; Sorun = "YAZI/SEKIL CIZGIYI GECIYOR"
                        Mevcut = [Math]::Round($alt1); Gereken = [Math]::Round($cizgiAlt); Icerik = "tur cizgisi " + $cizgiSatir + ". satirin altinda"
                    }
                }
                # a) cakisma
                for ($b2 = $a + 1; $b2 -lt $tumSekil.Count; $b2++) {
                    $s2 = $tumSekil[$b2]
                    $ad2 = "" + $s2.Name
                    if ($ad1 -like "kroki_*" -and $ad2 -like "kroki_*") { continue }
                    $kesX = [Math]::Min($s1.Left + $s1.Width, $s2.Left + $s2.Width) - [Math]::Max($s1.Left, $s2.Left)
                    $kesY = [Math]::Min($s1.Top + $s1.Height, $s2.Top + $s2.Height) - [Math]::Max($s1.Top, $s2.Top)
                    if ($kesX -gt 1 -and $kesY -gt 1) {
                        $bulgu += [pscustomobject]@{
                            Hucre = $ad1; Sorun = "SEKILLER CAKISIYOR"
                            Mevcut = $ad2; Gereken = "-"; Icerik = ("kesisim " + [Math]::Round($kesX) + " x " + [Math]::Round($kesY) + " pt")
                        }
                    }
                }
            }
        } catch { }

        if ($bulgu.Count -gt 0) {
            [void]$rapor.AppendLine("")
            [void]$rapor.AppendLine("=== " + $ws.Name + "   (" + $bulgu.Count + " bulgu)")
            foreach ($b in $bulgu) {
                $ic = "" + $b.Icerik; if ($ic.Length -gt 52) { $ic = $ic.Substring(0, 49) + "..." }
                [void]$rapor.AppendLine(("  {0,-9} {1,-34} {2,10}  ->{3,8}   {4}" -f `
                    $b.Hucre, $b.Sorun, $b.Mevcut, $b.Gereken, $ic))
                $k = ($b.Sorun -replace ' \(.*', '')
                if ($sayac.ContainsKey($k)) { $sayac[$k]++ } else { $sayac[$k] = 1 }
            }
            $toplam += $bulgu.Count
        }
        if ($gorunur -ne -1) { $ws.Visible = $gorunur }
    }

    $olc.Delete()
    if ($yapiKorumasi) { try { $wb.Protect($null, $true, $false) } catch { } }
    $wb.Close($false)
}
finally {
    $xl.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($xl) | Out-Null
    if ($filtreVar) { [ComFiltre.MesajFiltresi]::Kaldir() }
}

$ust = "GORUNUM DENETIMI  -  " + [IO.Path]::GetFileName($Dosya)
$metin = $ust + "`r`n" + ("=" * $ust.Length) + $rapor.ToString() + "`r`n"
if ($sayac.Count -gt 0) {
    $metin += "`r`nTURLERE GORE:`r`n"
    foreach ($k in ($sayac.Keys | Sort-Object)) { $metin += ("  {0,-38} {1}`r`n" -f $k, $sayac[$k]) }
}
$metin += "`r`n"
if ($toplam -eq 0) { $metin += "SONUC: gorunum kusuru yok (11 kontrolun hepsi temiz)." }
else { $metin += "SONUC: $toplam bulgu - yukaridaki listeye gore duzeltilmeli." }
if ($Cikti) { [IO.File]::WriteAllText($Cikti, $metin, (New-Object System.Text.UTF8Encoding $false)) }
$metin
