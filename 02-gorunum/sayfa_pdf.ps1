# SPDX-License-Identifier: MIT
param([string]$File, [string]$Out, [string]$Sheet, [string]$Range, [switch]$Portrait, [string]$SetRef = "", [string]$SetValue = "")
# Herhangi bir sayfanın verilen aralığını PDF'e döker (görsel kontrol). Salt okunur açar, kaydetmez.
# -SetRef/-SetValue: dökümden önce bir hücreye değer yazar (korumalı sayfa bellekte açılır) — ör. TAŞINMAZ KARTI seçimi.
$ErrorActionPreference = "Stop"
$xl = New-Object -ComObject Excel.Application
$xl.Visible = $false; $xl.DisplayAlerts = $false
try {
    $wb = $xl.Workbooks.Open($File, 0, $true)
    for ($k = 0; $k -lt 240; $k++) { $ok = $false; try { $ok = ($xl.Ready -and $wb.Worksheets.Count -gt 0 -and $wb.Worksheets.Item(1).Name) } catch {}; if ($ok) { break }; Start-Sleep -Milliseconds 250 }
    $xl.CalculateFullRebuild()
    $ws = $null
    for ($k = 0; $k -lt 40 -and $null -eq $ws; $k++) {
        try { $ws = $wb.Worksheets.Item($Sheet) } catch { $ws = $null }
        if ($null -eq $ws) { Start-Sleep -Milliseconds 250 }
    }
    if ($null -eq $ws) { throw "sayfa yok: $Sheet" }
    if ($SetRef) { try { if ($ws.ProtectContents) { [void]$ws.Unprotect() } } catch {}; $ws.Range($SetRef).Value2 = $SetValue; $xl.Calculate() }
    $ps = $ws.PageSetup
    $ps.PrintArea = $Range; $ps.Zoom = $false; $ps.FitToPagesWide = 1; $ps.FitToPagesTall = 1
    $ps.Orientation = $(if ($Portrait) { 1 } else { 2 })
    $ws.ExportAsFixedFormat(0, $Out)
    "PDF: $Out"
    $wb.Close($false)
} catch { "HATA: " + $_.Exception.Message } finally { $xl.Quit(); [void][Runtime.InteropServices.Marshal]::ReleaseComObject($xl) }
