# SPDX-License-Identifier: MIT
<#
  sunum_gorsel_kontrol.ps1 - SUNUM / SLAYT GORSEL DENETIMI  (GENEL ARAC)

  "Sunum uretildi" demek "sunum dogru gorunuyor" demek degildir: XML'de sekil "var" gorunur ama
  logo yapistirmasi bos donebilir, yazi bandin altinda kalabilir, tablo serit ile cakisabilir.
  Bu betik sunumu uretir (ya da var olani alir), HER SLAYDI PNG'ye cevirir; sonra goz ile bakilir.

  Kullanim:
    pwsh -File sunum_gorsel_kontrol.ps1 -Dosya "...xlsm"                      # kitaptan uret + goruntule
    pwsh -File sunum_gorsel_kontrol.ps1 -Dosya "...xlsm" -Yordam Sunum_PptAlIc
    pwsh -File sunum_gorsel_kontrol.ps1 -Sunum "...pptx"                      # var olan sunumu goruntule

  Notlar:
   * Kitap SALT OKUNUR acilir, kaydedilmez (uretim yordami hesaplayip yazabilir, dosyaya islemez).
   * Yordam bir KLASOR parametresi alip uretilen dosyanin yolunu dondurmelidir (sessiz cekirdek kurali).
   * Slide.Export en/boy piksel ister; 1200 x 848 A4 yatay icin nettir.
#>
param(
  [string]$Dosya = "",
  [string]$Sunum = "",
  [string]$Yordam = "Sunum_PptAlIc",
  [string]$Cikti = "",
  [int]$En = 1200,
  [int]$Boy = 848
)
$ErrorActionPreference = "Stop"

# Egik bolulu yol COM'u dusurur (Presentations.Open -> 0x80070003 "sistem yolu bulamiyor"), tuzak 75'in
# kardesi. Verilen her yol ters boluye normallestirilir (01.10.2026).
foreach ($d in "Dosya", "Sunum", "Cikti") {
  $v = (Get-Variable $d).Value
  if ($v -ne "") { Set-Variable $d ([IO.Path]::GetFullPath($v.Replace("/", [char]92))) }
}

if ($Cikti -eq "") { $Cikti = Join-Path ([IO.Path]::GetTempPath()) ("sunum_kontrol_" + [Guid]::NewGuid().ToString("N").Substring(0, 6)) }
if (-not (Test-Path $Cikti)) { New-Item -ItemType Directory -Path $Cikti | Out-Null }

if ($Sunum -eq "") {
  if ($Dosya -eq "") { throw "Ya -Dosya (kitap) ya da -Sunum (pptx) verilmeli." }
  $xl = New-Object -ComObject Excel.Application
  $xl.Visible = $false
  $xl.DisplayAlerts = $false
  try {
    $wb = $xl.Workbooks.Open($Dosya, 0, $true)      # 3. parametre: ReadOnly
    while (-not $xl.Ready) { Start-Sleep -Milliseconds 200 }   # calcChain yoksa Excel mesguldur
    $r = "" + $xl.Run($Yordam, $Cikti)
    if ($r -like "HATA*") { throw "uretim yordami hata verdi: $r" }
    "uretildi: $r"
    $wb.Close($false)
  }
  finally {
    $xl.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($xl) | Out-Null
  }
  $Sunum = (Get-ChildItem $Cikti -Filter *.pptx | Sort-Object LastWriteTime -Descending | Select-Object -First 1).FullName
}
if (-not (Test-Path $Sunum)) { throw "sunum bulunamadi: $Sunum" }
"dosya : $Sunum  ($([Math]::Round((Get-Item $Sunum).Length / 1KB)) KB)"

$pp = New-Object -ComObject PowerPoint.Application
try {
  $s = $pp.Presentations.Open($Sunum, $true, $false, $false)   # ReadOnly, Untitled=false, WithWindow=false
  "slayt : $($s.Slides.Count)   olcu: $([Math]::Round($s.PageSetup.SlideWidth)) x $([Math]::Round($s.PageSetup.SlideHeight)) pt"
  for ($i = 1; $i -le $s.Slides.Count; $i++) {
    $s.Slides.Item($i).Export((Join-Path $Cikti ("slayt{0:00}.png" -f $i)), "PNG", $En, $Boy)
  }
  $s.Close()
}
finally {
  $pp.Quit()
  [System.Runtime.InteropServices.Marshal]::ReleaseComObject($pp) | Out-Null
}
"klasor: $Cikti"
Get-ChildItem $Cikti -Filter *.png | ForEach-Object { "  " + $_.Name + "  " + [Math]::Round($_.Length / 1KB) + " KB" }
""
"Simdi PNG'lere GOZ ile bakin: serit / logo yerinde mi, yazi sekil altinda kaliyor mu, tablo tasiyor mu."
