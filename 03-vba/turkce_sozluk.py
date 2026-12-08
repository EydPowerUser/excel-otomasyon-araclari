# SPDX-License-Identifier: MIT
# -*- coding: utf-8 -*-
"""TURKCE YAZIM SOZLUGU — kullaniciya gorunen metinleri dogru Turkce harflerle yazar.

NEDEN: Kullanici (02.10.2026): *"buyuk I kucuk i S ve S gibi harfler hatasiz dimi bunlara
dikkat edelim her sayfayi elden gecir"*. Olcum: kitapta bozuk kodlama (mojibake) YOK ve
veriden gelen metinler (tasinmaz/il adlari) dogru Turkce harfli; ama BIZIM urettigimiz
etiketler ASCII'ye indirilmisti (hucrede 191, dugmede 32 gecis / 28 sozcuk).

NASIL KULLANILIR
    from turkce_sozluk import tr
    tr("TASINMAZ BEDELI")   ->  "TAŞINMAZ BEDELİ"

KURALLAR
  1. Yalniz KULLANICIYA GORUNEN metin cevrilir. Asla cevrilmeyecekler (`tr` zaten dokunmaz,
     cunku bu dizgeler alt cizgi/nokta tasir ya da sozlukte yoktur):
       - sayfa adlari (TASINMAZ_ENVANTER), tanimli adlar (GIRDI_*), tablo adlari (tbl*)
       - makro adlari (Shape.OnAction: Git_Kart, Satis_Kaydet...), VBA yordam/degisken adlari
       - sayi bicimleri (#,##0.00), dosya adlari/uzantilari, hucre adresleri, renk kodlari
  2. Sutun BASLIKLARI cevrilebilir: sutun arayan UC yordamin da IKI TARAFI `Utl_Normal` ile
     normallestirilir (IO_SutunNo · Utl_SutunNo · **Bag_SutunNo**), yani veri yamalari da
     (satis_aktar.ps1 / bb_aktar.ps1) calismaya devam eder. 02.10.2026'da olculdu.
  3. Durum metinlerinde SIMGE BASTA KALIR ("⚠ [V3] ...") — COUNTIF sayaclari ve kosullu
     bicimler simgeye bakar. `tr` simgelere dokunmaz.
  4. Idarenin klon panolarina (ayna_alanlar.py etiketleri) UYGULANMAZ: onlar v8'in kendi
     etiketleridir, kullanici 30.09'da "gorunumu degistirme" dedi.

TURKCE IMLA NOTU (bu dosyanin varlik sebebi): ASCII "I" harfi Turkce'de IKI ayri harfe karsilik
gelir — noktali "İ" (i'nin buyugu) ve noktasiz "I" (ı'nin buyugu). Hangisi oldugu sozcuge gore
degisir ve KURALLA turetilemez: "BILGI" -> "BİLGİ" ama "KIYMET" -> "KIYMET" (ikisi de noktasiz
kalir), "SIRA" -> "SIRA" (noktasiz), "TARIH" -> "TARİH" (noktali). Bu yuzden sozluk ELLE yazilir.
"""

# --------------------------------------------------------------------------------------------
# SOZLUK — yalnizca DEGISEN sozcukler. Anahtar ASCII buyuk harf, deger dogru Turkce buyuk harf.
# Degismeyenler (ADA, PARSEL, TOPLAM, TUTAR, ANAPARA, KALAN, SIRA, ORAN, KIYMET, YAPIM, MAHSUP,
# PROTOKOL, HESAP, KAYIT, SUNUM, PLAN, HATA, TAMAM, YOK, VAR, NOT, MOTOR, ARA, BEDEL, SALT,
# OKUNUR, HIZLI, KAPSAMDA, UYARI, KAYDET, EKLE, HESAPLA, SARFINAZAR...) BILINCLI OLARAK YOKTUR.
# --------------------------------------------------------------------------------------------
SOZLUK = {
    # --- A
    "AC": "AÇ", "ACIK": "AÇIK", "ACIKCA": "AÇIKÇA", "ACIKLAMA": "AÇIKLAMA",
    "ACIKLAMASI": "AÇIKLAMASI", "ACIKLAMALI": "AÇIKLAMALI", "ACILIR": "AÇILIR",
    "ACIN": "AÇIN", "ACMAK": "AÇMAK", "ACILDI": "AÇILDI", "ACIKKEN": "AÇIKKEN",
    "ADEDI": "ADEDİ", "AKTIF": "AKTİF", "ALTLIGI": "ALTLIĞI", "ALTINDAKI": "ALTINDAKİ",
    "ALTTAKI": "ALTTAKİ", "ARALIGI": "ARALIĞI", "ARSIV": "ARŞİV", "ARSIVE": "ARŞİVE",
    "ARSIVI": "ARŞİVİ", "ARSIVDEN": "ARŞİVDEN", "ARSIVDEKI": "ARŞİVDEKİ",
    "ASAGIDAKI": "AŞAĞIDAKİ", "ASAMA": "AŞAMA", "ASAMASI": "AŞAMASI",
    "ASAMASINDA": "AŞAMASINDA", "ASAN": "AŞAN", "ASIYOR": "AŞIYOR",
    # --- B
    "BAGIMSIZ": "BAĞIMSIZ", "BAGLANTILI": "BAĞLANTILI", "BAGLAR": "BAĞLAR",
    "BAKIS": "BAKIŞ", "BASLADI": "BAŞLADI", "BASLAMADI": "BAŞLAMADI",
    "BASLANGIC": "BAŞLANGIÇ", "BASLANGICI": "BAŞLANGICI", "BASLAR": "BAŞLAR",
    "BASLAYACAK": "BAŞLAYACAK", "BASLIK": "BAŞLIK", "BASLIGI": "BAŞLIĞI",
    "BASLIGIYLA": "BAŞLIĞIYLA", "BASLIKLA": "BAŞLIKLA", "BASLIKLARI": "BAŞLIKLARI",
    "BASARILI": "BAŞARILI", "BASARISIZ": "BAŞARISIZ", "BASA": "BAŞA", "BASI": "BAŞI",
    "BASINDA": "BAŞINDA", "BEDELI": "BEDELİ", "BEDELINI": "BEDELİNİ",
    "BEDELIYLE": "BEDELİYLE", "BEDELLER": "BEDELLER", "BEKLENEN": "BEKLENEN",
    "BEKLEYEN": "BEKLEYEN", "BEKLIYOR": "BEKLİYOR", "BICIM": "BİÇİM", "BICIMI": "BİÇİMİ",
    "BILESIK": "BİLEŞİK", "BILGI": "BİLGİ", "BILGILER": "BİLGİLER", "BILGISI": "BİLGİSİ",
    "BIR": "BİR", "BIREBIR": "BİREBİR", "BIRLIKTE": "BİRLİKTE",
    "BIRLESTIRME": "BİRLEŞTİRME", "BITIS": "BİTİŞ", "BLOGU": "BLOĞU",
    "BLOGUNDAN": "BLOĞUNDAN", "BUTUN": "BÜTÜN", "BUYUK": "BÜYÜK",
    # --- C
    "CIKAR": "ÇIKAR", "CIKTI": "ÇIKTI", "CIKTISI": "ÇIKTISI", "CIKMALI": "ÇIKMALI",
    "CIZGIYI": "ÇİZGİYİ", "CIZILMEDI": "ÇİZİLMEDİ", "CIFT": "ÇİFT", "COKTU": "ÇÖKTÜ",
    "CAKISIYOR": "ÇAKIŞIYOR", "CALISIR": "ÇALIŞIR", "CALISTIR": "ÇALIŞTIR",
    "CEKILDI": "ÇEKİLDİ",
    # --- D
    "DAGILIM": "DAĞILIM", "DAGITILDI": "DAĞITILDI", "DEFTERI": "DEFTERİ",
    "DEGER": "DEĞER", "DEGERDIR": "DEĞERDİR", "DEGIL": "DEĞİL", "DEGILDIR": "DEĞİLDİR",
    "DEGISTI": "DEĞİŞTİ", "DEGISTIR": "DEĞİŞTİR", "DEGISTIRIR": "DEĞİŞTİRİR",
    "DEGISIKLIGI": "DEĞİŞİKLİĞİ", "DENETIM": "DENETİM", "DENETIMI": "DENETİMİ",
    "DETAYI": "DETAYI", "DEVIR": "DEVİR", "DEVRI": "DEVRİ", "DEVRALINDI": "DEVRALINDI",
    "DIGER": "DİĞER", "DIKEY": "DİKEY", "DISI": "DIŞI", "DISINA": "DIŞINA",
    "DISINDA": "DIŞINDA", "DOKUMANI": "DÖKÜMANI", "DOKUMU": "DÖKÜMÜ",
    "DOKUNMAZ": "DOKUNMAZ", "DONEM": "DÖNEM", "DONEMLERI": "DÖNEMLERİ",
    "DONUS": "DÖNÜŞ", "DOSYASI": "DOSYASI", "DUGME": "DÜĞME", "DUGMELERI": "DÜĞMELERİ",
    "DUSUK": "DÜŞÜK", "DUSULEN": "DÜŞÜLEN", "DUSULECEK": "DÜŞÜLECEK",
    "DUSULUR": "DÜŞÜLÜR", "DUYARLILIGI": "DUYARLILIĞI", "DUZELTME": "DÜZELTME",
    "DUZELTMESI": "DÜZELTMESİ", "DUZELTILMESI": "DÜZELTİLMESİ", "DUZEN": "DÜZEN",
    "DUZENI": "DÜZENİ",
    # --- E
    "EDER": "EDER", "EDERIM": "EDERİM", "EDILDI": "EDİLDİ", "EDILECEK": "EDİLECEK",
    "EDILEN": "EDİLEN", "EDINIM": "EDİNİM", "EDIYOR": "EDİYOR", "EKSI": "EKSİ",
    "EKSIDE": "EKSİDE", "EKSIGI": "EKSİĞİ", "EKSIK": "EKSİK", "EKSIKTIR": "EKSİKTİR",
    "ELLE": "ELLE", "ENVANTERI": "ENVANTERİ", "ERISIMI": "ERİŞİMİ", "ESKI": "ESKİ",
    "ETKIN": "ETKİN", "ETKISI": "ETKİSİ", "EZMEZ": "EZMEZ",
    # --- F
    "FAIZ": "FAİZ", "FAIZI": "FAİZİ", "FAIZLI": "FAİZLİ", "FARKI": "FARKI",
    "FIYAT": "FİYAT", "FIYATI": "FİYATI", "FORMU": "FORMU",
    # --- G
    "GECICI": "GEÇİCİ", "GECIKMIS": "GECİKMİŞ", "GECIKMEDE": "GECİKMEDE",
    "GECIYOR": "GEÇİYOR", "GECMEDI": "GEÇMEDİ", "GECMIS": "GEÇMİŞ", "GECTI": "GEÇTİ",
    "GELISTIRME": "GELİŞTİRME", "GERCEK": "GERÇEK", "GERCEKTEN": "GERÇEKTEN",
    "GEREKEN": "GEREKEN", "GERI": "GERİ", "GETIR": "GETİR", "GIBI": "GİBİ",
    "GIDIYOR": "GİDİYOR", "GIR": "GİR", "GIRDI": "GİRDİ", "GIREN": "GİREN",
    "GIRER": "GİRER", "GIRILEN": "GİRİLEN", "GIRILIR": "GİRİLİR",
    "GIRILMEDI": "GİRİLMEDİ", "GIRIS": "GİRİŞ", "GIRISE": "GİRİŞE", "GIRISI": "GİRİŞİ",
    "GIRMEDI": "GİRMEDİ", "GIRMEZ": "GİRMEZ", "GIZLI": "GİZLİ", "GORE": "GÖRE",
    "GORSEL": "GÖRSEL", "GORSELI": "GÖRSELİ", "GORUNTULEME": "GÖRÜNTÜLEME",
    "GORUNTUSU": "GÖRÜNTÜSÜ", "GORUNUM": "GÖRÜNÜM", "GOVDE": "GÖVDE", "GOZ": "GÖZ",
    "GUN": "GÜN", "GUNU": "GÜNÜ", "GUNCEL": "GÜNCEL", "GUNCELLEME": "GÜNCELLEME",
    "GUNCELLENMIS": "GÜNCELLENMİŞ", "GUNLUK": "GÜNLÜK",
    # --- H
    "HAKEDIS": "HAKEDİŞ", "HAKEDISI": "HAKEDİŞİ", "HAKEDISINI": "HAKEDİŞİNİ",
    "HAKEDISLER": "HAKEDİŞLER", "HARICI": "HARİCİ", "HARITA": "HARİTA",
    "HARITADA": "HARİTADA", "HARITALAR": "HARİTALAR", "HARITASI": "HARİTASI",
    "HASILATI": "HASILATI", "HATASI": "HATASI", "HAZINE": "HAZİNE", "HAZIR": "HAZIR",
    "HENUZ": "HENÜZ", "HESABA": "HESABA", "HESAPTAKI": "HESAPTAKİ",
    "HESAPLANMADI": "HESAPLANMADI", "HICBIR": "HİÇBİR", "HUNISI": "HUNİSİ",
    # --- I
    "ICERIK": "İÇERİK", "ICIN": "İÇİN", "ICINDE": "İÇİNDE", "IHALE": "İHALE",
    "IKI": "İKİ", "ILCE": "İLÇE", "ILK": "İLK", "ILI": "İLİ", "IMAR": "İMAR",
    "INCELE": "İNCELE", "INDIRILDI": "İNDİRİLDİ", "INDIRIM": "İNDİRİM",
    "INDIRIMLI": "İNDİRİMLİ", "IPTAL": "İPTAL", "IRAT": "İRAT", "ISI": "İŞİ",
    "ISIN": "İŞİN", "ISLEM": "İŞLEM", "ISLEMI": "İŞLEMİ", "ISLEMEYE": "İŞLEMEYE",
    "ISLEMEZ": "İŞLEMEZ", "ISLERI": "İŞLERİ", "ISLEYEN": "İŞLEYEN", "ISLIYOR": "İŞLİYOR",
    "ISTEK": "İSTEK", "ITALIK": "İTALİK", "IZLEME": "İZLEME",
    # --- K
    "KALDI": "KALDI", "KALIR": "KALIR", "KALIYOR": "KALIYOR", "KAPANDI": "KAPANDI",
    "KAPANDIGI": "KAPANDIĞI", "KAPANIS": "KAPANIŞ", "KAPATILDI": "KAPATILDI",
    "KAPATTIGI": "KAPATTIĞI", "KAPSAMINDAKI": "KAPSAMINDAKİ", "KARSILIGI": "KARŞILIĞI",
    "KARSILIK": "KARŞILIK", "KARSILIKSIZ": "KARŞILIKSIZ", "KAYDEDILMEZ": "KAYDEDİLMEZ",
    "KAYDEDILMIS": "KAYDEDİLMİŞ", "KAYDI": "KAYDI", "KAYITLAR": "KAYITLAR",
    "KAYITLI": "KAYITLI", "KENDI": "KENDİ", "KILAVUZ": "KILAVUZ", "KILIDI": "KİLİDİ",
    "KILITLI": "KİLİTLİ", "KIMLIK": "KİMLİK", "KIPI": "KİPİ", "KISMI": "KISMİ",
    "KITABA": "KİTABA", "KLASORU": "KLASÖRÜ", "KODU": "KODU", "KOPRUSU": "KÖPRÜSÜ",
    "KRITIK": "KRİTİK", "KULLANICI": "KULLANICI", "KULLANILAN": "KULLANILAN",
    "KUSURU": "KUSURU", "KUTULAR": "KUTULAR", "KUTULARI": "KUTULARI",
    "KUTUSU": "KUTUSU",
    # --- L, M
    "LEHINE": "LEHİNE", "LISTE": "LİSTE", "LISTELERI": "LİSTELERİ",
    "LISTESI": "LİSTESİ", "LISTEYI": "LİSTEYİ", "MADDESI": "MADDESİ",
    "MAHSUBA": "MAHSUBA", "MAHSUBU": "MAHSUBU", "MAHSUPLASMA": "MAHSUPLAŞMA",
    "MALI": "MALİ", "METIN": "METİN", "METNI": "METNİ", "MEVCUT": "MEVCUT",
    "MOTORU": "MOTORU", "MOTORUN": "MOTORUN", "MULKIYET": "MÜLKİYET",
    "MUTABAKAT": "MUTABAKAT", "MUTABAKATI": "MUTABAKATI", "MUZAYEDE": "MÜZAYEDE",
    "MUHAMMEN": "MUHAMMEN",
    # --- N, O
    "NAKIT": "NAKİT", "NORMALDIR": "NORMALDİR", "NOTLARI": "NOTLARI",
    "ODEME": "ÖDEME", "ODEMELERI": "ÖDEMELERİ", "ODEMESI": "ÖDEMESİ",
    "ODENECEK": "ÖDENECEK", "ODENEN": "ÖDENEN", "ODENMIS": "ÖDENMİŞ",
    "OLCULEMEDI": "ÖLÇÜLEMEDİ", "OLCULEMEYEN": "ÖLÇÜLEMEYEN", "OLCULUR": "ÖLÇÜLÜR",
    "OLCUM": "ÖLÇÜM", "OLDUGU": "OLDUĞU", "ONBELLEK": "ÖNBELLEK", "ONCE": "ÖNCE",
    "ONCEKI": "ÖNCEKİ", "ONEKIYLE": "ÖNEKİYLE", "ONERI": "ÖNERİ",
    "ONERILEN": "ÖNERİLEN", "ONIZLEME": "ÖNİZLEME", "ORANI": "ORANI",
    "ORANLARI": "ORANLARI", "ORTALAYAN": "ORTALAYAN", "OZET": "ÖZET", "OZETI": "ÖZETİ",
    # --- P, R
    "PANOSU": "PANOSU", "PANONUN": "PANONUN", "PANOYU": "PANOYU",
    "PARAMETRELERI": "PARAMETRELERİ", "PESIN": "PEŞİN", "PESINAT": "PEŞİNAT",
    "PLANI": "PLANI", "PLANLI": "PLANLI", "PROJEKSIYON": "PROJEKSİYON",
    "PROJEKSIYONU": "PROJEKSİYONU", "PROTOKOLU": "PROTOKOLÜ", "REESKONT": "REESKONT",
    "RESMI": "RESMİ", "RENKLERI": "RENKLERİ",
    # --- S
    "SABIT": "SABİT", "SABITLER": "SABİTLER", "SAGINDA": "SAĞINDA", "SAGLAM": "SAĞLAM",
    "SAKLIYOR": "SAKLIYOR", "SATILAN": "SATILAN", "SATILDI": "SATILDI",
    "SATIS": "SATIŞ", "SATISI": "SATIŞI", "SATISLA": "SATIŞLA", "SATIRI": "SATIRI",
    "SAYFADAKI": "SAYFADAKİ", "SAYFALARI": "SAYFALARI", "SAYISI": "SAYISI",
    "SEBEBI": "SEBEBİ", "SEC": "SEÇ", "SECIM": "SEÇİM", "SECILI": "SEÇİLİ",
    "SEKIL": "ŞEKİL", "SEKILDE": "ŞEKİLDE", "SEKILLER": "ŞEKİLLER", "SEKLI": "ŞEKLİ",
    "SENARYOYU": "SENARYOYU", "SESSIZCE": "SESSİZCE", "SIGMIYOR": "SIĞMIYOR",
    "SIL": "SİL", "SILINECEK": "SİLİNECEK", "SINIF": "SINIF", "SIRADAKI": "SIRADAKİ",
    "SIRASI": "SIRASI", "SIRASINDA": "SIRASINDA", "SISTEM": "SİSTEM",
    "SISTEMDEKI": "SİSTEMDEKİ", "SOGUK": "SOĞUK", "SONRAKI": "SONRAKİ",
    "SONRASI": "SONRASI", "SONUC": "SONUÇ", "SONUCA": "SONUCA",
    "SONUCLARI": "SONUÇLARI", "SONUCU": "SONUCU", "SOZLESME": "SÖZLEŞME",
    "SOZLESMELERI": "SÖZLEŞMELERİ", "SOZLESMESI": "SÖZLEŞMESİ", "SOZLUK": "SÖZLÜK",
    "SUNUMU": "SUNUMU", "SURE": "SÜRE", "SUREC": "SÜREÇ", "SUREN": "SÜREN",
    "SURUYOR": "SÜRÜYOR", "SUTUN": "SÜTUN", "SUTUNU": "SÜTUNU",
    "SUTUNLARI": "SÜTUNLARI", "SUZULEBILMELI": "SÜZÜLEBİLMELİ",
    # --- T
    "TAHSIL": "TAHSİL", "TAHSILAT": "TAHSİLAT", "TAHSILATI": "TAHSİLATI",
    "TAKDIR": "TAKDİR", "TAKDIRI": "TAKDİRİ", "TAKIBI": "TAKİBİ", "TAKIP": "TAKİP",
    "TAKSIT": "TAKSİT", "TAKSITLER": "TAKSİTLER", "TAKSITLERI": "TAKSİTLERİ",
    "TAKSITLI": "TAKSİTLİ", "TAKVIMI": "TAKVİMİ", "TAMAMLANDI": "TAMAMLANDI",
    "TANIMSIZ": "TANIMSIZ", "TARIH": "TARİH", "TARIHI": "TARİHİ",
    "TARIHINDE": "TARİHİNDE", "TASINMAZ": "TAŞINMAZ", "TASINMAZA": "TAŞINMAZA",
    "TASINMAZI": "TAŞINMAZI", "TASINMAZIN": "TAŞINMAZIN", "TASINMAZLAR": "TAŞINMAZLAR",
    "TASIYOR": "TAŞIYOR", "TATIL": "TATİL", "TATILLER": "TATİLLER", "TEMIZLE": "TEMİZLE",
    "TEMINAT": "TEMİNAT", "TESLIM": "TESLİM", "TESTLER": "TESTLER",
    "TESTLERI": "TESTLERİ", "TEVDI": "TEVDİ", "TIKLAYIN": "TIKLAYIN",
    "TOPLAMI": "TOPLAMI", "TUKENME": "TÜKENME", "TUM": "TÜM", "TUR": "TÜR",
    "TUREYEN": "TÜREYEN", "TURKIYE": "TÜRKİYE", "TURU": "TÜRÜ", "TUTARI": "TUTARI",
    "TUTMUYOR": "TUTMUYOR", "TUTMAZSA": "TUTMAZSA",
    # --- U, V, Y, Z
    "UCTAN": "UÇTAN", "UNVANI": "UNVANI", "URETILMEZ": "ÜRETİLMEZ",
    "URETIYOR": "ÜRETİYOR", "URETMEDI": "ÜRETMEDİ", "UYGULANAN": "UYGULANAN",
    "UYGULANMADI": "UYGULANMADI", "UZERINE": "ÜZERİNE", "VADESI": "VADESİ",
    "VARSAYILAN": "VARSAYILAN", "VEREN": "VEREN", "VERI": "VERİ", "VERISI": "VERİSİ",
    "VERIYI": "VERİYİ", "YALNIZ": "YALNIZ", "YAMASI": "YAMASI", "YAPISTIRIN": "YAPIŞTIRIN",
    "YAPISTIRMA": "YAPIŞTIRMA", "YAPILAMADI": "YAPILAMADI", "YAPILDI": "YAPILDI",
    "YATAKHANESI": "YATAKHANESİ", "YAZICI": "YAZICI", "YAZILACAK": "YAZILACAK",
    "YAZILMAZ": "YAZILMAZ", "YAZISI": "YAZISI", "YEDEK": "YEDEK", "YENI": "YENİ",
    "YENIDEN": "YENİDEN", "YENILE": "YENİLE", "YENILENDI": "YENİLENDİ",
    "YERINDE": "YERİNDE", "YERLESIMI": "YERLEŞİMİ", "YIL": "YIL", "YILLIK": "YILLIK",
    "YONTEMI": "YÖNTEMİ", "YORDAMLAR": "YORDAMLAR", "YUKSEK": "YÜKSEK",
    "YUZOLCUM": "YÜZÖLÇÜM", "YUZOLCUMU": "YÜZÖLÇÜMÜ", "ZAMANI": "ZAMANI",
    "ZATEN": "ZATEN",
}

# Cevrilmeyecek dizgeler: kimlik tasiyanlar. `tr` bunlara hic dokunmaz.
_KIMLIK_ISARET = ("_", "\\", "/", "{", "}", "#", "%", "$")


def tr(s):
    """Kullaniciya gorunen metni dogru Turkce harflerle yazar.

    Kimlik tasiyan dizgeler (alt cizgi, yol ayraci, bicim kodu, degisken yer tutucu iceren)
    OLDUGU GIBI birakilir — sayfa adlari, tanimli adlar, makro adlari ve sayi bicimleri
    boylece kazara cevrilmez.
    """
    if not isinstance(s, str) or not s:
        return s
    if any(k in s for k in _KIMLIK_ISARET):
        return s
    out, kelime = [], []
    for ch in s:
        if ch.isalpha():
            kelime.append(ch)
        else:
            if kelime:
                out.append(_kelime_cevir("".join(kelime)))
                kelime = []
            out.append(ch)
    if kelime:
        out.append(_kelime_cevir("".join(kelime)))
    return "".join(out)


def _kelime_cevir(w):
    buyuk = w.upper()
    if buyuk not in SOZLUK:
        return w
    y = SOZLUK[buyuk]
    if w.isupper():
        return y
    if w[:1].isupper():                      # Baslik Bicimi
        return y[:1] + _kucult(y[1:])
    return _kucult(y)


def _kucult(s):
    """Turkce'ye duyarli kucultme: I -> ı (noktasiz), İ -> i (noktali)."""
    out = []
    for ch in s:
        if ch == "I":
            out.append("ı")
        elif ch == "İ":
            out.append("i")
        else:
            out.append(ch.lower())
    return "".join(out)
