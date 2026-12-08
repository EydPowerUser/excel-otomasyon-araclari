# SPDX-License-Identifier: MIT
<#
    MAKRO EGZERSIZI v3 — TAM KAPSAM: parametresiz HER Public yordami calistirir, calisma zamani hatasi arar.

    v2'de ileti kutusu (MsgBox/InputBox) acan yordamlar ve onlari cagiranlar ATLANIYORDU (44/77).
    v3 bunlari da calistirir: ayri bir BEKCI sureci Excel'in actigi her iletisim kutusunu gorur ve
      - "Microsoft Visual Basic" baslikli (calisma zamani hatasi) kutu ise hata metnini OKUR, gunluge yazar
        ve Excel'i kapatir; ana betik kitabi yeniden acip kaldigi yerden surer (yordam HATA olarak kayda gecer),
      - baska bir kutu (MsgBox, InputBox, "kaydet?" sorusu) ise once ESC, hala aciksa ENTER gonderir
        (ESC = iptal/hayir, ENTER = varsayilan dugme). Boylece InputBox'lar iptal yolundan, MsgBox'lar
        kapanarak gecilir; yordam bir sonraki adima ulasir.
    Dosya diyaloglari (GetOpenFilename vb.) ESC ile kapanir. Dosyaya yazanlar (PDF/yedek) scratch KOPYA
    uzerinde calistirilir; dosya KAYDEDILMEZ.

    Kullanim: pwsh -File makro_egzersiz.ps1 -Dosya "...\kitap.xlsm" [-Gunluk ilerleme.txt]

    Proje dersleri (olculmus tuzaklar): fonksiyon adi yerlesik takma adla cakismamali
    (Ac = Add-Content), `if` ifade degildir, COM Range fonksiyondan dondurulmez, VBA hata kutusu
    "#32770" sinifi ve "Microsoft Visual Basic" basliklidir, DisplayAlerts onu bastirmaz.
#>
param(
    [Parameter(Mandatory = $true)][string]$Dosya,
    [string]$Gunluk = ""
)
$ErrorActionPreference = "Stop"
$Dosya = [IO.Path]::GetFullPath($Dosya.Replace("/", [char]92))
function Bekle($x) { for ($k = 0; $k -lt 600; $k++) { try { if ($x.Ready) { return } } catch { } Start-Sleep -Milliseconds 250 } }
function Not($m) { if ($Gunluk) { Add-Content -Path $Gunluk -Value ((Get-Date).ToString("HH:mm:ss") + "  " + $m) -Encoding UTF8 } }

# Egzersiz kitabin KOPYASI uzerinde: PDF/yedek yazan yordamlar kitabin yanina dosya birakir
$kopyaDir = Join-Path ([IO.Path]::GetTempPath()) ("makro_egzersiz_" + [Guid]::NewGuid().ToString("N").Substring(0, 8))
New-Item -ItemType Directory -Path $kopyaDir | Out-Null
$kopya = Join-Path $kopyaDir ([IO.Path]::GetFileName($Dosya))
Copy-Item $Dosya $kopya
$hataGunluk = Join-Path $kopyaDir "vba_hata.txt"

# ---------------------------------------------------------------- BEKCI (ayri surec)
$bekciKod = @'
param([string]$HataGunluk)
Add-Type @"
using System; using System.Text; using System.Runtime.InteropServices; using System.Collections.Generic;
public class Pencere {
  [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc cb, IntPtr l);
  [DllImport("user32.dll")] static extern bool EnumChildWindows(IntPtr h, EnumProc cb, IntPtr l);
  [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetWindowTextW(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] static extern int GetClassName(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] static extern bool PostMessage(IntPtr h, uint msg, IntPtr w, IntPtr l);
  delegate bool EnumProc(IntPtr h, IntPtr l);
  public class Kutu { public IntPtr H; public uint Pid; public string Baslik; public string Metin; }
  public static List<Kutu> Diyaloglar() {
    var r = new List<Kutu>();
    EnumWindows((h, l) => {
      var c = new StringBuilder(64); GetClassName(h, c, 64);
      if (c.ToString() != "#32770" || !IsWindowVisible(h)) return true;
      uint p; GetWindowThreadProcessId(h, out p);
      var t = new StringBuilder(512); GetWindowTextW(h, t, 512);
      var metin = new StringBuilder();
      EnumChildWindows(h, (ch, l2) => { var cc = new StringBuilder(64); GetClassName(ch, cc, 64);
        if (cc.ToString() == "Static") { var tt = new StringBuilder(2048); GetWindowTextW(ch, tt, 2048); if (tt.Length > 0) metin.Append(tt).Append(" | "); }
        return true; }, IntPtr.Zero);
      r.Add(new Kutu { H = h, Pid = p, Baslik = t.ToString(), Metin = metin.ToString() });
      return true; }, IntPtr.Zero);
    return r; }
  public static void Tus(IntPtr h, int vk) { SetForegroundWindow(h); PostMessage(h, 0x0100, (IntPtr)vk, IntPtr.Zero); PostMessage(h, 0x0101, (IntPtr)vk, IntPtr.Zero); }
}
"@
$excelPids = @{}
while ($true) {
  Get-Process EXCEL -ErrorAction SilentlyContinue | ForEach-Object { $excelPids[[uint32]$_.Id] = $true }
  foreach ($k in [Pencere]::Diyaloglar()) {
    if (-not $excelPids.ContainsKey($k.Pid)) { continue }
    if ($k.Baslik -like "*Visual Basic*") {
      Add-Content -Path $HataGunluk -Value ((Get-Date).ToString("HH:mm:ss") + "  VBA HATA KUTUSU: " + $k.Metin) -Encoding UTF8
      Stop-Process -Id $k.Pid -Force -ErrorAction SilentlyContinue
      continue
    }
    Add-Content -Path $HataGunluk -Value ((Get-Date).ToString("HH:mm:ss") + "  kutu kapatildi [" + $k.Baslik + "]: " + $k.Metin) -Encoding UTF8
    [Pencere]::Tus($k.H, 0x1B)            # ESC
    Start-Sleep -Milliseconds 400
    $hala = [Pencere]::Diyaloglar() | Where-Object { $_.H -eq $k.H }
    if ($hala) { [Pencere]::Tus($k.H, 0x0D) }   # ENTER (vbYesNo gibi ESC'siz kutular)
  }
  Start-Sleep -Milliseconds 500
}
'@
$bekciDosya = Join-Path $kopyaDir "bekci.ps1"
Set-Content -Path $bekciDosya -Value $bekciKod -Encoding UTF8
$bekci = Start-Process pwsh -ArgumentList @("-STA", "-NoProfile", "-File", $bekciDosya, "-HataGunluk", $hataGunluk) -WindowStyle Hidden -PassThru

$sonuc = @(); $xl = $null; $wb = $null
Add-Type -Namespace Win -Name Pid -MemberDefinition '[DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);'
function ExcelAc {
    $script:xl = New-Object -ComObject Excel.Application
    $script:xl.Visible = $true                      # gorunur: iletisim kutulari bekcinin gorebildigi pencereler olsun
    $script:xl.DisplayAlerts = $false; $script:xl.AutomationSecurity = 1
    [uint32]$p = 0; [Win.Pid]::GetWindowThreadProcessId([IntPtr]$script:xl.Hwnd, [ref]$p) | Out-Null
    $script:xlPid = $p                              # YALNIZ kendi Excel'imizi kapatiriz (baska otomasyonlar calisiyor olabilir)
    $script:wb = $script:xl.Workbooks.Open($kopya, 0, $false); Bekle $script:xl
}
function ExcelKapat {
    try { if ($script:wb) { $script:wb.Close($false) } } catch { }
    try { if ($script:xl) { $script:xl.Quit() } } catch { }
    $script:wb = $null; $script:xl = $null
    if ($script:xlPid) { Stop-Process -Id $script:xlPid -Force -ErrorAction SilentlyContinue }
}
function SonHataMetni {
    if (-not (Test-Path $hataGunluk)) { return "" }
    $s = Get-Content $hataGunluk -Encoding UTF8 | Where-Object { $_ -like "*VBA HATA KUTUSU*" } | Select-Object -Last 1
    if ($s) { return ($s -replace "^.*VBA HATA KUTUSU: ", "").Trim() } else { return "" }
}
try {
    ExcelAc
    $aday = @()
    foreach ($c in $wb.VBProject.VBComponents) {
        if ($c.Type -eq 100) { continue }          # sayfa/kitap olay modulleri
        $cm = $c.CodeModule; $n = $cm.CountOfLines; $i = 1
        while ($i -le $n) {
            $l = $cm.Lines($i, 1)
            if ($l -match '^\s*Public\s+(Sub|Function)\s+([A-Za-z_]\w*)\s*\(\s*\)') { $aday += [pscustomobject]@{ Modul = $c.Name; Ad = $Matches[2] } }
            $i++
        }
    }
    "aday yordam: " + $aday.Count + "  (hepsi calistirilacak; ileti kutularini bekci kapatir)"
    Not ("baslangic: " + $aday.Count + " yordam · kopya: " + $kopya)
    foreach ($a in $aday) {
        if (-not $xl) { Not "  Excel yeniden aciliyor"; ExcelAc }
        Not ("> " + $a.Modul + "." + $a.Ad)
        $t0 = Get-Date
        try {
            $r = $xl.Run($a.Ad)
            $ms = [int]((Get-Date) - $t0).TotalMilliseconds
            $sonuc += [pscustomobject]@{ Modul = $a.Modul; Ad = $a.Ad; Durum = "OK"; Ms = $ms; Not = ("" + $r).Substring(0, [Math]::Min(60, ("" + $r).Length)) }
        } catch {
            $m = $_.Exception.Message; if ($_.Exception.InnerException) { $m = $_.Exception.InnerException.Message }
            $olu = ($m -match '0x800706BA|0x80010108|0x80010105|0x800706BE|RPC|kullanilamiyor|unavailable|disconnected')
            $notMetni = $m.Substring(0, [Math]::Min(140, $m.Length))
            if ($olu) { $vba = SonHataMetni; $notMetni = "COKTU: " + $(if ($vba) { $vba } else { "VBA calisma zamani hatasi (bekci kapatti)" }) }
            $sonuc += [pscustomobject]@{ Modul = $a.Modul; Ad = $a.Ad; Durum = "HATA"; Ms = 0; Not = $notMetni }
            Not ("  HATA: " + $notMetni)
            if ($olu) { ExcelKapat }
        }
    }
    ""
    "=== HATA VEREN YORDAMLAR"
    $h = @($sonuc | Where-Object Durum -eq "HATA")
    if ($h.Count) { $h | ForEach-Object { "  " + $_.Modul + "." + $_.Ad + " -> " + $_.Not } } else { "  yok" }
    ""
    "=== BEKCININ KAPATTIGI KUTULAR (yordam -> kutu metni)"
    if (Test-Path $hataGunluk) { Get-Content $hataGunluk -Encoding UTF8 | Where-Object { $_ -like "*kutu kapatildi*" } | ForEach-Object { "  " + ($_ -replace "^\d\d:\d\d:\d\d\s+", "").Substring(0, [Math]::Min(150, $_.Length - 10)) } }
    ""
    "=== EN YAVAS 6"
    $sonuc | Where-Object Durum -eq "OK" | Sort-Object Ms -Descending | Select-Object -First 6 | ForEach-Object { "  {0,6} ms  {1}.{2}" -f $_.Ms, $_.Modul, $_.Ad }
    ""
    "calistirilan: " + @($sonuc | Where-Object Durum -eq "OK").Count + "  hata: " + $h.Count + "  toplam: " + $aday.Count
    Not "bitti"
} finally {
    ExcelKapat
    try { Stop-Process -Id $bekci.Id -Force -ErrorAction SilentlyContinue } catch { }
    "kopya klasoru (PDF/yedek ciktilari burada): " + $kopyaDir
}
