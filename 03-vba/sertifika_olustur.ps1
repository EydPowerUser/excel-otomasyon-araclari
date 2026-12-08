# SPDX-License-Identifier: MIT
<#
    Makro imzalama icin DENEME sertifikasi olusturur ve guven depolarina ekler.

    Kullanim:
      pwsh -File sertifika_olustur.ps1 -Ad "Excel Makro Motoru"
      pwsh -File sertifika_olustur.ps1 -Liste

    UYARI: kendi kendine imzali sertifika YALNIZCA bu bilgisayarda gecerlidir. Kurum dagitimi icin
    BT'den kod imzalama sertifikasi alinmalidir - ayrinti: IMZALAMA.md

    Imzanin kendisi bu betikle ATILAMAZ: VBA projesine imza atmanin desteklenen tek yolu
    VBE arayuzudur (Alt+F11 > Araclar > Dijital Imza). Betik yalnizca sertifikayi hazirlar.
#>
param(
    [string]$Ad = "Excel Makro Motoru",
    [int]$Yil = 5,
    [switch]$Liste
)
$ErrorActionPreference = "Stop"

function Goster($baslik, $depo) {
    "--- $baslik"
    $bulunan = Get-ChildItem $depo -ErrorAction SilentlyContinue |
               Where-Object { $_.EnhancedKeyUsageList.ObjectId -contains "1.3.6.1.5.5.7.3.3" }
    if (-not $bulunan) { "    (kod imzalama sertifikasi yok)"; return }
    foreach ($c in $bulunan) {
        "    {0}" -f $c.Subject
        "       parmak izi : {0}" -f $c.Thumbprint
        "       gecerlilik : {0:dd.MM.yyyy} - {1:dd.MM.yyyy}" -f $c.NotBefore, $c.NotAfter
        "       ozel anahtar: {0}" -f $c.HasPrivateKey
    }
}

if ($Liste) {
    Goster "CurrentUser\My (imza atmak icin gereken)" "Cert:\CurrentUser\My"
    Goster "CurrentUser\TrustedPublisher (acarken uyari cikmamasi icin gereken)" "Cert:\CurrentUser\TrustedPublisher"
    return
}

$var = Get-ChildItem Cert:\CurrentUser\My -ErrorAction SilentlyContinue |
       Where-Object { $_.Subject -eq "CN=$Ad" -and $_.NotAfter -gt (Get-Date) }
if ($var) {
    "Bu adla gecerli bir sertifika zaten var: " + $var[0].Thumbprint
    "Yenisini istiyorsaniz once eskisini silin (Certmgr.msc)."
    return
}

"Sertifika olusturuluyor: CN=$Ad  ($Yil yil)"
$cert = New-SelfSignedCertificate `
    -Subject "CN=$Ad" `
    -Type CodeSigningCert `
    -KeyUsage DigitalSignature `
    -KeyAlgorithm RSA `
    -KeyLength 2048 `
    -CertStoreLocation "Cert:\CurrentUser\My" `
    -NotAfter (Get-Date).AddYears($Yil)
"olusturuldu: " + $cert.Thumbprint

# Kendi kendine imzali sertifikanin gecerli sayilmasi icin KOK ve YAYIMCI depolarina da eklenir.
foreach ($depo in @("Root", "TrustedPublisher")) {
    $s = New-Object System.Security.Cryptography.X509Certificates.X509Store($depo, "CurrentUser")
    $s.Open("ReadWrite")
    $s.Add($cert)
    $s.Close()
    "eklendi: CurrentUser\$depo"
}

""
"SIRADAKI ADIM (elle yapilir):"
"  1. .xlsm dosyasini acin"
"  2. Alt+F11  ->  Araclar  ->  Dijital Imza  ->  Sec  ->  '$Ad'"
"  3. Kitabi kaydedin, kapatin, yeniden acin - uyari cikmamali"
""
"NOT: VBA'yi her degistirdiginizde imza duser; ice_aktar.ps1'den SONRA yeniden imzalayin."
