# SPDX-License-Identifier: MIT
param([string]$File, [string]$Out, [string]$Sheets = "", [string]$Actions = "", [switch]$Links)
# Gerçek Excel'de aç (CorruptLoad varsayılanı = 0 → onarım gerekirse Open hata verir), tam hesapla,
# istenen sayfaların formül değerlerini ve tüm sayfaların hata sayılarını JSON'a yaz. Kaydetmeden kapatır.
$ErrorActionPreference = "Stop"
# Excel göreli yolu kendi klasörüne göre arar; dosya varsa tam yola çevir (yoksa hata aşağıda JSON'a yazılır)
if ($File -and (Test-Path -LiteralPath $File)) { $File = (Resolve-Path -LiteralPath $File).Path }
function Invoke-Void([scriptblock]$sb) {       # yalnız değer döndürmeyen çağrılar (Excel meşgulse yinele)
    for ($k = 0; $k -lt 240; $k++) {
        try { [void](& $sb); return }
        catch { if ($_.Exception.Message -match '0x8001010A|0x80010001') { Start-Sleep -Milliseconds 250 } else { throw } }
    }
    throw "Excel 60 sn boyunca meşgul kaldı"
}
function ColName([int]$n) { $s = ""; while ($n -gt 0) { $m = ($n - 1) % 26; $s = [string][char](65 + $m) + $s; $n = [math]::Floor(($n - 1) / 26) }; $s }
$sw = [Diagnostics.Stopwatch]::StartNew()
$xl = New-Object -ComObject Excel.Application
$xl.Visible = $false
$xl.DisplayAlerts = $false
$res = [ordered]@{ opened = $false; t = [ordered]@{}; errors = [ordered]@{}; sheets = [ordered]@{}; actions = @(); links = [ordered]@{} }
try {
    $wb = $xl.Workbooks.Open($File, 0, $true)
    $res.opened = $true
    # Açılışta Excel zinciri yeniden kurarken COM özellikleri sessizce $null döner → hazır olana kadar bekle
    for ($k = 0; $k -lt 240; $k++) {
        $ok = $false
        try { $ok = ($xl.Ready -and $null -ne $wb.Worksheets -and $wb.Worksheets.Count -gt 0 -and $wb.Worksheets.Item(1).Name) } catch {}
        if ($ok) { break }
        Start-Sleep -Milliseconds 250
    }
    $res.t.open = $sw.Elapsed.TotalSeconds
    if ($Actions) {
        # $Actions = UTF-8 JSON dosyası: [["Sayfa adı","A1",değer|null], ...]  (null → ClearContents)
        foreach ($p in @(Get-Content $Actions -Raw -Encoding utf8 | ConvertFrom-Json -NoEnumerate)[0]) {
            $tws = $null
            for ($q = 1; $q -le $wb.Worksheets.Count; $q++) { $w = $wb.Worksheets.Item($q); if ($w.Name -eq $p[0]) { $tws = $w } }
            if ($null -eq $tws) { throw "sayfa yok: $($p[0])" }
            $rg = $tws.Range($p[1])
            if ($null -eq $p[2]) { [void]$rg.ClearContents() } elseif ($p[2] -is [string]) { $rg.Value2 = $p[2] } else { $rg.Value2 = [double]$p[2] }
            $res.actions += "$($p[0])!$($p[1])=$($p[2])"
        }
    }
    $t0 = $sw.Elapsed.TotalSeconds
    Invoke-Void { $xl.CalculateFullRebuild() }
    $res.t.calc = $sw.Elapsed.TotalSeconds - $t0
    for ($k = 0; $k -lt 240; $k++) { $ok = $false; try { $ok = ($xl.Ready -and $wb.Worksheets.Count -gt 0) } catch {}; if ($ok) { break }; Start-Sleep -Milliseconds 250 }
    $nws = [int]$wb.Worksheets.Count; if ($nws -lt 1) { throw 'Worksheets.Count boş (COM meşgul)' }
    $want = @{}
    foreach ($s in $Sheets.Split(";")) { if ($s) { $want[$s] = $true } }
    $t0 = $sw.Elapsed.TotalSeconds
    for ($si = 1; $si -le $nws; $si++) {
        $ws = $null; try { $ws = $wb.Worksheets.Item($si) } catch {}
        $wsName = $null; for ($k = 0; $k -lt 120 -and -not $wsName; $k++) { try { $wsName = $ws.Name } catch {}; if (-not $wsName) { Start-Sleep -Milliseconds 250; try { $ws = $wb.Worksheets.Item($si) } catch {} } }
        if (-not $wsName) { throw "sayfa adi okunamadi (COM mesgul): $si" }
        # UsedRange'in başlangıcı bazen değer dizisiyle bir satır kayıyor → aralık her zaman A1'den son hücreye
        try { if ($ws.ProtectContents) { [void]$ws.Unprotect() } } catch {}   # korumalı sayfa: bellekte aç (kaydedilmez)
        # COM meşgulken son hücre / Value2 / Formula eksik dönebilir → istenen sayfada tam okunana kadar yinele
        $lastCell = $null; $ur = $null; $vals = $null; $forms = $null
        for ($try = 0; $try -lt 12; $try++) {
            $lastCell = $null; try { $lastCell = $ws.Cells.SpecialCells(11) } catch {}
            if ($null -ne $lastCell) { try { $ur = $ws.Range($ws.Cells.Item(1, 1), $lastCell); $vals = $ur.Value2; if ($want.ContainsKey($wsName)) { $forms = $ur.Formula } } catch {} }
            if (-not $want.ContainsKey($wsName)) { break }
            if ($null -ne $lastCell -and $null -ne $vals -and $null -ne $forms -and ($ur.Rows.Count * $ur.Columns.Count) -gt 1) { break }
            Start-Sleep -Milliseconds 400
        }
        if ($null -eq $lastCell) { continue }
        if ($want.ContainsKey($wsName) -and ($null -eq $forms -or ($ur.Rows.Count * $ur.Columns.Count) -le 1)) { throw "sayfa dökümü alınamadı (COM meşgul): $wsName" }
        $r0 = 1; $c0 = 1
        $nr = [int]$ur.Rows.Count; $nc = [int]$ur.Columns.Count
        $isArr = $vals -is [System.Array]
        $cnt = [ordered]@{}
        $dump = [ordered]@{}
        for ($i = 1; $i -le $nr; $i++) {
            for ($j = 1; $j -le $nc; $j++) {
                $v = if ($isArr) { $vals[$i, $j] } else { $vals }
                $isErr = ($v -is [int]) -and ($v -lt -2146820000)
                if ($isErr) {
                    $txt = $ws.Cells.Item($r0 + $i - 1, $c0 + $j - 1).Text
                    if (-not $cnt.Contains($txt)) { $cnt[$txt] = 0 }
                    $cnt[$txt]++
                }
                if ($null -ne $forms) {
                    $f = if ($isArr) { $forms[$i, $j] } else { $forms }
                    if ($f -is [string] -and $f.StartsWith("=")) {
                        $addr = (ColName ($c0 + $j - 1)) + ($r0 + $i - 1)
                        if ($isErr) { $v = "#ERR:" + $ws.Range($addr).Text }
                        $dump[$addr] = $v
                    }
                }
            }
        }
        $res.errors[$wsName] = $cnt
        if ($null -ne $forms) { $res.sheets[$wsName] = $dump }
        if ($Links -and $want.ContainsKey($wsName)) {
            $ok = 0; $fail = @()
            $nh = $ws.Hyperlinks.Count
            for ($hi = 1; $hi -le $nh; $hi++) {
                # COM ara sıra "çağrı reddedildi" (0x80010001) döner → aynı köprüyü yinele
                $done = $false
                for ($try = 0; $try -lt 20 -and -not $done; $try++) {
                    try {
                        $h = $ws.Hyperlinks.Item($hi); if ($null -eq $h) { throw 'COM null (0x80010001)' }
                        $isShape = $false; try { $from = $h.Range.Address($false, $false) } catch { $isShape = $true; $from = 'şekil ' + $h.Shape.Name }
                        [void]$ws.Activate(); if (-not $isShape) { [void]$h.Range.Select() }
                        $h.Follow()
                        $asn = $xl.ActiveSheet.Name; if (-not $asn) { throw 'COM null (0x80010001)' }
                        $sel = $null; try { $sel = $xl.Selection.Address($false, $false) } catch {}; if (-not $sel) { $sel = $xl.ActiveCell.Address($false, $false) }
                        $dst = $asn + "!" + $sel
                        $exp = $h.SubAddress -replace "'", "" -replace '\$', ''; if (-not $exp) { throw 'COM null (0x80010001)' }
                        $dst1 = $asn + "!" + $xl.ActiveCell.Address($false, $false)
                        if ($dst -eq $exp -or $dst1 -eq $exp -or $exp.StartsWith($dst1 + ':')) { $ok++ } else { $fail += "$from → $dst (beklenen $exp)" }
                        $done = $true
                    } catch {
                        if ($_.Exception.Message -match '0x8001010A|0x80010001|Null|null') { Start-Sleep -Milliseconds 300 }
                        else { $fail += "köprü $hi → HATA $($_.Exception.Message)"; $done = $true }
                    }
                }
                if (-not $done) { $fail += "köprü $hi → 20 denemede COM meşgul" }
            }
            $res.links[$wsName] = [ordered]@{ ok = $ok; fail = $fail }
        }
    }
    $res.t.dump = $sw.Elapsed.TotalSeconds - $t0
    $wb.Close($false)
}
catch { $res.error = $_.Exception.Message + " @satır " + $_.InvocationInfo.ScriptLineNumber + ": " + $_.InvocationInfo.Line.Trim() }
finally {
    try { Invoke-Void { $xl.Quit() } } catch {}
    [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($xl)
}
$res | ConvertTo-Json -Depth 6 -Compress | Set-Content -Path $Out -Encoding utf8

