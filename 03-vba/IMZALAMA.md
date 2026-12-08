# Makro imzalama — "İçeriği Etkinleştir" adımını kaldırmak

Kullanıcı her açılışta **İçeriği Etkinleştir**'e basmak zorunda kalıyorsa sebebi, VBA projesinin
imzasız olmasıdır. Bu belge, kurum ortamında imzanın nasıl kurulacağını ve nelere dikkat edilmesi
gerektiğini anlatır.

> **Bizde sertifika yok.** Kod imzalama sertifikasını kurumun BT birimi verir. Aşağıdaki 1. yol
> yalnızca *deneme* içindir; kurum dağıtımı için 2. yol gerekir.

---

## Neden betikle otomatikleştiremiyoruz

VBA projesine imza atmanın **desteklenen tek yolu VBE arayüzüdür**: `Alt+F11` → *Araçlar → Dijital
İmza*. Microsoft, VBA projesini komut satırından imzalayan bir araç yayımlamaz (`signtool` .exe/.dll
imzalar, `.xlsm` içindeki VBA projesini değil). Bu yüzden aşağıdaki adımların **imza atma kısmı elle**
yapılır; sertifika hazırlama ve güven deposuna ekleme kısmı betikle yapılabilir
(`sertifika_olustur.ps1`).

---

## Yol 1 — Deneme için kendi kendine imzalı sertifika

Yalnızca **aynı bilgisayarda** işe yarar; başka makinede uyarı yine çıkar.

1. `pwsh -File sertifika_olustur.ps1 -Ad "Excel Makro Motoru"`
   Betik sertifikayı oluşturur, *Güvenilen Kök* ve *Güvenilen Yayımcılar* depolarına ekler.
2. `.xlsm` dosyasını açın → `Alt+F11` → **Araçlar → Dijital İmza → Seç** → oluşturulan sertifikayı seçin.
3. Kitabı kaydedin, kapatın, yeniden açın. Uyarı çıkmamalıdır.

## Yol 2 — Kurum dağıtımı (doğru yol)

1. **BT'den kod imzalama sertifikası isteyin.** Talepte şunlar geçmeli:
   - *Code Signing (1.3.6.1.5.5.7.3.3)* anahtar kullanımı,
   - kurumun iç CA'sından verilmiş olması,
   - özel anahtarın dışa aktarılabilir olması gerekmiyor (imza atacak makinede dursa yeter).
2. Sertifikayı imzayı atacak makinenin `CurrentUser\My` deposuna kurun.
3. `Alt+F11` → **Araçlar → Dijital İmza → Seç** → sertifikayı seçin → kaydedin.
4. **Kurumun CA kökü ve bu sertifika, kullanıcıların "Güvenilen Yayımcılar" deposunda olmalıdır.**
   Bunu grup ilkesiyle dağıtmak BT'nin işidir:
   `Bilgisayar Yapılandırması → Windows Ayarları → Güvenlik Ayarları → Ortak Anahtar İlkeleri →
   Güvenilen Yayımcılar`
5. Kullanıcı tarafında Güven Merkezi ayarı: *Dijital olarak imzalanmış makrolar dışındaki tüm
   makroları devre dışı bırak*. Böylece imzalı kitap sorunsuz, imzasız kitap kapalı çalışır.

---

## Dikkat edilecek üç nokta

1. **İmza, VBA'yı her değiştirdiğinizde düşer.** Modülleri yeniden içe aktardığımız her turdan
   sonra imzanın yeniden atılması gerekir. Bu yüzden imzalama, geliştirme bitince yapılacak
   **son adımdır**; `ice_aktar.ps1` çalıştıktan sonra atılmalıdır.
2. **Zaman damgası kullanın.** Sertifika süresi dolduğunda imzanın geçersiz olmaması için imza
   atarken zaman damgası sunucusu seçilmelidir (VBE arayüzü bunu sertifikanın ayarından alır).
3. **İmza, kodun değişmediğini gösterir; kodun doğru olduğunu değil.** Doğruluk güvencemiz
   ayrıdır: 44 motor testi + bağımsız Python modeliyle fark 0 karşılaştırması.

---

## İmza durumunu kontrol etme

```powershell
pwsh -File sertifika_olustur.ps1 -Liste
```

Bu komut `CurrentUser\My` ve `CurrentUser\TrustedPublisher` depolarındaki kod imzalama
sertifikalarını listeler. İmzanın kitaba atılıp atılmadığı ise yalnızca VBE'den görülür
(*Araçlar → Dijital İmza* penceresinde sertifika adı yazıyorsa atılmıştır).
