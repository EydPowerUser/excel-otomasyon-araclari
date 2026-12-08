# SPDX-License-Identifier: MIT
<#
    ornek_envanter.xlsx'e gerçek Excel ile bir KPI kutusu (şekil) ekler.

    Kutu, ENVANTER!M4 hücresine "textlink" ile bağlıdır: hücre değişince kutunun yazısı da değişir.
    Kurum panolarındaki KPI kutuları bu yöntemle yapılmıştır. openpyxl bu tür şekilleri ne okur ne
    yazar; dosyayı openpyxl ile açıp kaydetmek kutuyu SİLER (bkz. openpyxl_kayip_testi.py).

    Kullanım:
      pwsh -File ornek_sekil_ekle.ps1 [-Dosya ornek_envanter.xlsx]
#>
param([string]$Dosya = (Join-Path $PSScriptRoot "ornek_envanter.xlsx"))
$ErrorActionPreference = "Stop"
$Dosya = [IO.Path]::GetFullPath($Dosya)
if (-not (Test-Path $Dosya)) { throw "Dosya yok: $Dosya  (önce: python ornek_dosya_uret.py)" }

function Bekle($x) { for ($k = 0; $k -lt 240; $k++) { try { if ($x.Ready) { return } } catch { } Start-Sleep -Milliseconds 250 } }

$xl = New-Object -ComObject Excel.Application
$xl.Visible = $false
$xl.DisplayAlerts = $false
try {
    $wb = $xl.Workbooks.Open($Dosya)
    Bekle $xl
    $ws = $wb.Worksheets.Item("ENVANTER")
    foreach ($s in @($ws.Shapes)) { if ($s.Name -like "kpi*") { $s.Delete() } }   # yeniden çalıştırmada ikinci kopya olmasın

    $sol = $ws.Range("M8").Left
    $ust = $ws.Range("M8").Top
    $kutu = $ws.Shapes.AddShape(5, $sol, $ust, 170, 64)      # 5 = yuvarlatılmış dikdörtgen
    $kutu.Name = "kpiToplamBedel"
    $kutu.Fill.ForeColor.RGB = 6567967                        # lacivert 1F3864 (BGR)
    $kutu.Line.Visible = 0
    $kutu.DrawingObject.Formula = "=ENVANTER!`$M`$4"          # textlink: yazı M4'ten gelir
    $kutu.TextFrame2.TextRange.Font.Size = 16
    $kutu.TextFrame2.TextRange.Font.Bold = 1
    $kutu.TextFrame2.TextRange.Font.Fill.ForeColor.RGB = 16777215
    $kutu.TextFrame2.TextRange.ParagraphFormat.Alignment = 2  # orta
    $kutu.TextFrame2.VerticalAnchor = 3                       # orta

    $etiket = $ws.Shapes.AddTextbox(1, $sol, $ust + 68, 170, 20)
    $etiket.Name = "kpiEtiket"
    $etiket.TextFrame2.TextRange.Text = "Toplam kıymet takdir bedeli"
    $etiket.TextFrame2.TextRange.Font.Size = 9
    $etiket.Line.Visible = 0

    $wb.Save()
    "şekil eklendi: kpiToplamBedel (textlink =ENVANTER!M4) + kpiEtiket"
    $wb.Close($false)
}
finally {
    $xl.Quit()
    [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($xl)
}
