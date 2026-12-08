# SPDX-License-Identifier: MIT
param([string]$File)
# Dosyayı gerçek Excel'de açar (onarımsız), tam hesaplatır, AYNI YERE kaydeder, kapatır.
$ErrorActionPreference = "Stop"
$xl = New-Object -ComObject Excel.Application
$xl.Visible = $false; $xl.DisplayAlerts = $false
$pid_ = $null
try {
    $wb = $xl.Workbooks.Open($File, 0, $false)
    for ($k = 0; $k -lt 240; $k++) { $ok = $false; try { $ok = ($xl.Ready -and $wb.Worksheets.Count -gt 0 -and $wb.Worksheets.Item(1).Name) } catch {}; if ($ok) { break }; Start-Sleep -Milliseconds 250 }
    if ($wb.ReadOnly) { throw "dosya salt okunur açıldı (başka biri açmış olabilir)" }
    function Invoke-Retry([scriptblock]$sb) { for ($k = 0; $k -lt 240; $k++) { try { [void](& $sb); return } catch { if ($_.Exception.Message -match '0x8001010A|0x80010001') { Start-Sleep -Milliseconds 250 } else { throw } } }; throw 'Excel 60 sn mesgul kaldi' }
    Invoke-Retry { $xl.CalculateFullRebuild() }
    $ws1 = $null; for ($k = 0; $k -lt 240 -and $null -eq $ws1; $k++) { try { $ws1 = $wb.Worksheets.Item(1) } catch { $ws1 = $null }; if ($null -eq $ws1) { Start-Sleep -Milliseconds 250 } }
    if ($null -ne $ws1) { Invoke-Retry { $ws1.Activate() } }
    Invoke-Retry { $wb.Save() }
    "kaydedildi: $($wb.FullName)"
    $wb.Close($false)
} catch { "HATA: " + $_.Exception.Message }
finally { $xl.Quit(); [void][Runtime.InteropServices.Marshal]::ReleaseComObject($xl) }
