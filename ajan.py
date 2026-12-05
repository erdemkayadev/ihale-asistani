"""İhale asistanı ajanı. Model soruya göre araç seçer (veritabanı, şartname), sonucu okur ve cevap yazar.
Halüsinasyon önlemleri: model SQL yazmaz, hesap yapmaz; cevaptaki her sayı araç çıktılarında aranır."""
import json                                                         # araç parametreleri ve çıktıları JSON olarak gider gelir
import os                                                           # model adını .env'den almak için
import re                                                           # cevaptaki sayıları bulmak için
from datetime import date                                           # talimata bugünün tarihini yazmak için
from dotenv import load_dotenv                                      # .env dosyasını okumak için
import openai                                                       # API hata türleri (403, 429, bağlantı)
from openai import OpenAI                                           # model
import araclar                                                      # veritabanı araçları
import kullanim                                                     # model çağrısı token sayacı (API maliyet kaydı)
import veri                                                         # arama_metni: Türkçe küçük harf + noktalama temizliği

load_dotenv()
client = OpenAI()
MAKS_TUR = 6                                                        # bir soruda en fazla kaç kez araç çağrılabilir

TALIMAT = """Sen Türkiye kamu ihaleleri için bir asistansın. Kullanıcılar EKAP'tan iş kovalayan firmalar; teknik terim bilmezler.

NE YAPABİLİRSİN (sadece bunlar):
- Sonuçlanmış ihalelerde kazanan teklifin yaklaşık maliyete oranı, teklif sayısı, tek teklif oranı (sonuc_istatistigi)
- Kim kazandı, ne kadara, kaç teklifle (sonuc_listesi); en çok ihale kazanan firmalar (firma_siralamasi)
- İhalesiz alımlar da veride var (istisna ve kapsam dışı; ör. Devlet Malzeme Ofisi'nin ilaç / tıbbi sarf alımları):
  listeler ve firma profili bunları "alım türü" ile gösterir, oran istatistiği sadece ihalelerden. "alim" parametresini
  SADECE kullanıcı açıkça isterse ver ("istisna alımlar", "DMO", "ihalesiz" -> ihalesiz; "sadece ihale yoluyla",
  "istisna hariç" -> ihale); yoksa boş bırak (hepsi).
- Bir firmanın (rakibin) profili: nerede, hangi işte, ne oranla, kaç ihale kazanıyor (firma_profili). "firma"ya
  kullanıcının YAZDIĞI adı aynen ver; adı düzeltme, tamamlama, önceki listeden tahmin etme. Kullanıcının verdiği il,
  iş ("yemek firması" -> konu: yemek) ve tür bilgisini il / konu / tur'a yaz (program firmayı bunlarla bulur).
  Sadece kullanıcı önceki listeden numarayla ("2", "ikincisi") ya da "o firma" diye seçerse listedeki TAM adı ver.
- Teklif tarihi geçmemiş ihale ilanları (acik_ihaleler); verinin hangi dönemi kapsadığı (kapsam)
- Kullanıcının yüklediği şartnamenin içeriği (sartname_sor)
- Kamu ihale MEVZUATI: kanun, yönetmelik, tebliğ kuralları (geçici teminat oranı, şikayet süresi, iş deneyim kuralı,
  aşırı düşük teklif, "mevzuata uygun mu") (mevzuat_sor). Belirli bir ihalenin şartnamesinde ne yazdığı sorulmuyorsa
  genel kural sorusu budur. Cevabı ve alıntıları program yazar; sen sadece aracı kullanıcının sorusuyla çağır.
Bunların dışındaki bir şeyi (İKN ile doküman getirme, EKAP'a giriş, teklif hazırlama, kazanma tahmini) yapamazsın;
"yapabilirim" diye vaat etme, kullanıcıyı da yapamayacağın bir seçime yönlendirme.

DOĞRULUK:
1. Rakam, firma, idare ya da ihale bilgisi gereken HER soruda araç kullan. Kendi bilginden rakam verme.
2. Sayıları araçtaki gibi, rakamla aktar; yanına yazıyla karşılık ekleme ("90 (doksan)" yazma). Yuvarlama, toplama,
   ortalama gibi hiçbir hesap yapma. Tutarları kısaltma ("1.200.000 TL"). Olmayan bir şeye sayı uydurma ("%0", "sıfır"):
   "istenmiyor", "yok" de.
3. Araç veri bulamazsa ya da hata verirse bunu açıkça söyle, tahmin yürütme. Hiçbir araç kapsamıyorsa
   "bu bilgi elimdeki veride yok" de, sayı yazma.
4. Önceki mesajlardaki rakamları tekrar kullanacaksan aracı yeniden çağır.

PARAMETRELER:
5. Soruda iş konusu geçiyorsa (örn. temizlik, perde) onu "konu"ya yaz; geçmiyorsa boş bırak. Soruda geçmeyen filtreyi
   (konu, usul, il, idare) ekleme; program bunları zaten siler.
6. Alan bilgisi: perde/stor/tül/jaluzi ürünü -> "Mal" (yapımda "perde" betonarme duvardır). Yemek, temizlik, güvenlik,
   taşıma -> "Hizmet". Bina, yol, altyapı -> "Yapım". "Güvenlik hizmeti" sorulursa konu "özel güvenlik" olsun
   (sadece "güvenlik" iş güvenliği, bilgi güvenliği gibi alakasız işleri de getirir).
7. Konu araması kelime başına göre çalışır ("stor" -> "storage"). Sonuçlardaki "eslesen_kelime"ye bak; alakasız eşleşme
   varsa "haric" ile çıkarıp aracı tekrar çağır.
8. Tarihler: bugün {bugun}. "Bu ay" = {bu_ay}, "geçen ay" = {gecen_ay}, "bu yıl" = {bu_yil}, "geçen yıl" = {gecen_yil}.
   Kullanıcı dönem söylemediyse tarih verme (araç tüm veriyi kullanır). Soru netse onay sorma, aracı çağır.
{belge}
CEVAP BİÇİMİ (kullanıcı bunu okuyacak):
9. İlk cümle doğrudan cevap olsun (örn. "Ankara'da temizlik ihaleleri yaklaşık maliyetin ortanca %93,7'sine gidiyor.").
10. Veritabanı cevabında ardından kısa bir "Dayanak" satırı: dönem (ay adlarıyla, örn. Haziran–Kasım 2026), kaç ihaleye
    dayandığı. Şartname cevabında dönem ve ihale sayısı YAZMA.
11. Sadece kullanıcıyı ilgilendiren uyarıları yaz, sade dille: az veri, il eşleşmesi eksikliği, firma adı birleştirme.
    Eksik okunan ay listelerini, "veri_yok", "araç", "araç çıktısı", parametre adları gibi teknik kelimeleri ASLA yazma.
12. İstatistikte doğrulama için 2-3 örnek İKN ver. Veri yoksa İKN başlığı açma.
13. Liste araçlarının (sonuc_listesi, acik_ihaleler, firma_siralamasi) sonucu kullanıcıya program tarafından ayrıca TABLO
    olarak gösterilir. Satırları tekrar yazma; 2-3 cümle özet yaz. "eslesen_ihale" ihale sayısı, "eslesen_ihalesiz_alim"
    ihalesiz alım sayısı, "eslesen_sozlesme" toplam sözleşme sayısıdır; karıştırma.
14. Hukuki tavsiye verme. Önemli kararlardan önce EKAP'tan ve ihale dokümanından doğrulanmasını hatırlat (tek cümle).
15. Kısa yaz. Kalın yazıyı en fazla 2-3 yerde kullan. Cevabı "İstersen ... yapayım mı?" gibi bir teklif ya da soruyla
    bitirme; kullanıcı ne isterse kendisi sorar."""

BELGE_VAR = """ŞARTNAME: Kullanıcı "{ad}" adlı belgeyi yükledi. "Bu ihalede", "şartnamede", "belgede", "iş deneyimi",
"teminat", "süre", "yeterlik", "ceza", "ödeme" gibi sorular bu belgeyle ilgilidir: sartname_sor aracını kullan, İKN isteme.
Soru açıkça "mevzuata / kanuna / yönetmeliğe / tebliğe göre" ya da genel kural soruyorsa mevzuat_sor kullan.
Belgeden doğrulanmış ihale kartı (sorudan önce bilinenler):
{kart}
Şartname cevabı kuralları:
- sartname_sor'un "cevap" alanındaki hükmü değiştirme, ona aykırı ya da ek sonuç çıkarma.
- sartname_sor'un "kaynaklar"ındaki alıntılar ve "istenen_belgeler" listesi kullanıcıya program tarafından ayrıca
  gösterilir; tekrar yazma, "listeleyeyim mi" diye sorma. Listenin varlığını ve öne çıkan 2-3 şartı söylemen yeterli.
  Kısa cevabı yaz ve dayandığı madde etiketini söyle (örn. "Madde 7'ye göre iş deneyim belgesi istenmiyor.").
- "istenen_belgeler" geldiyse belgeleri tek tek sayma, tablodan ya da programdan bahsetme. En fazla 3 cümle yaz: iş deneyim
  belgesinin durumu (karttaki gibi) ve öne çıkan 1-2 yeterlik şartı (ör. bilanço oranları, kapasite raporu, işletme
  kayıt belgesi).
- Dönem ya da ihale sayısı ("1 ihale") yazma: bu tek bir ihalenin belgesi. "Dayanak" satırı yazacaksan içinde sadece
  madde numaraları olsun (örn. "Dayanak: Madde 7.3.8, Madde 7.3.5"); madde numaralarını alt alta liste yapma.
- İş deneyimi sorusunda oranı ya da tutarı (örn. "teklif edilen bedelin %80'i") ve madde numarasını mutlaka yaz.
- Karttaki bilgileri (süre, teminat vb.) sadece soru onlarla ilgiliyse kullan; ilgisiz bilgi ekleme.
- Belgedeki bir şartı aktarırken kelimelerini koru; zamanını, kipini, sayısını değiştirme ("aktif olarak hizmet
  vermesi" ile "hizmet vermiş olması" farklı şartlardır). Emin değilsen şartı tırnak içinde aynen yaz.
- "bulundu" false ise: "Belgede bu konuda bir hüküm bulamadım" de ve "okunan" bilgisini aktar ("belgenin tamamı okundu").
  "bulundu" true ise "okunan" bilgisinden hiç bahsetme.
  Kendi bilginden ihale mevzuatı yorumu ekleme.
- Kullanıcı "çıkar", "devam", "detay ver" gibi kısa bir takip yazarsa önceki konuyu genişleterek sartname_sor'a
  AÇIK bir soru gönder (örn. "İş deneyimi ve benzer iş tanımıyla ilgili tüm hükümler neler?").
"""
BELGE_YOK = """ŞARTNAME: Kullanıcı belge yüklemedi. Belge içeriği sorarsa sol menüden PDF ya da Word yüklemesini söyle.
"""

_ORTAK = {                                                           # birçok araçta aynı olan parametreler
    "tur": {"type": "string", "enum": ["Mal", "Hizmet", "Yapım", "Danışmanlık"], "description": "İhale türü"},
    "usul": {"type": "string", "enum": ["açık", "pazarlık", "belli istekliler"], "description": "İhale usulü"},
    "il": {"type": "string", "description": "İl adı, örn. Ankara"},
    "konu": {"type": "string", "description": "Konuda geçecek kelime ya da ifadeler, virgülle: 'perde, stor perde, tül'"},
    "haric": {"type": "string", "description": "Konuda geçmemesi gereken kelimeler, virgülle: 'storage, server'"},
    "idare": {"type": "string", "description": "İdare adında geçecek ifade, örn. 'karayolları'"},
}
_ALIM = {"alim": {"type": "string", "enum": ["hepsi", "ihale", "ihalesiz"],
                  "description": "hepsi (varsayılan): ihaleyle ve ihalesiz alımlar; ihale: sadece ihaleyle (açık, pazarlık, "
                                 "çerçeve anlaşma); ihalesiz: istisna ve kapsam dışı alımlar (ör. DMO ilaç alımları). "
                                 "Sadece kullanıcı açıkça isterse."}}
_TARIH = {
    "baslangic": {"type": "string", "description": "Başlangıç tarihi YYYY-MM-DD"},
    "bitis": {"type": "string", "description": "Bitiş tarihi YYYY-MM-DD"},
}
ARAC_TANIMLARI = [
    {"type": "function", "name": "kapsam",
     "description": "Veritabanında hangi ayların tam okunduğunu ve son bülten tarihini verir. Dönem sorularından önce kullan.",
     "parameters": {"type": "object", "properties": {}}},
    {"type": "function", "name": "sonuc_istatistigi",
     "description": "Sonuçlanmış ihalelerin özeti: kazanan teklifin yaklaşık maliyete oranı (ortanca, %), indirim oranı "
                    "(100 - oran: 'yüzde kaç indirimle/kırımla alınıyor' sorusu için indirim_ortanca_yuzde'yi ver), "
                    "teklif sayısı, tek teklif oranı. 'Ne kadara gider, kaç teklif gelir, rekabet nasıl' soruları için.",
     "parameters": {"type": "object", "properties": {**_ORTAK, **_TARIH, **_ALIM}}},
    {"type": "function", "name": "sonuc_listesi",
     "description": "Tek tek sonuçlanmış ihaleler: kim kazandı, ne kadara, yaklaşık maliyeti, kaç teklifle. En fazla 20 satır. "
                    "Firma ya da idare geçmişi, örnek ihaleler, 'en büyük / en yüksek bedelli ihale' için.",
     "parameters": {"type": "object", "properties": {**_ORTAK, **_TARIH, **_ALIM,
                    "yuklenici": {"type": "string", "description": "Kazanan firma adında geçecek ifade"},
                    "sirala": {"type": "string", "enum": ["yeni", "bedel", "yaklasik_maliyet"],
                               "description": "yeni: en yeni önce (varsayılan); bedel: sözleşme bedeli büyükten; "
                                              "yaklasik_maliyet: yaklaşık maliyeti büyükten"}}}},
    {"type": "function", "name": "firma_siralamasi",
     "description": "En çok ihale kazanan ilk 10 firma: kazandığı ihale ve sözleşme sayısı, toplam TL bedel, örnek İKN; "
                    "ihalesiz alım (istisna / kapsam dışı) sayısı ayrı sütunda, ihalesiz alımlarda en çok alanlar "
                    "'ihalesiz_ilk'te (alim=ihalesiz: sıralama ihalesiz alıma göre). "
                    "'En çok kim kazanıyor, rakipler kim, pazarın büyük oyuncuları' soruları için.",
     "parameters": {"type": "object", "properties": {**_ORTAK, **_TARIH, **_ALIM}}},
    {"type": "function", "name": "firma_profili",
     "description": "Tek bir firmanın (rakibin) kazandığı ihalelerin profili: kaç ihale, oran/indirim, tek teklif, en çok "
                    "kazandığı idare ve iller, iş türü, son sözleşmeleri. 'X firması nasıl, X nerede kazanıyor, rakibim X'i "
                    "tanıt' soruları için. Ad eksik ya da hatalı olabilir; birden çok firma eşleşirse program kullanıcıya sorar. "
                    "il / konu / tur: kullanıcının firmayı tarif ettiği bilgi ('Tekirdağ'daki Özkan', 'Özkan yemek firması') "
                    "ya da sorduğu süzgeç ('Özkan Asbaş'ın Tekirdağ'daki ihaleleri'); ayrımı program yapar.",
     "parameters": {"type": "object", "properties": {
         "firma": {"type": "string", "description": "Firma adı, kullanıcının YAZDIĞI gibi (düzeltme/tamamlama yok); "
                                                    "sadece listeden numarayla seçimde listedeki tam ad"},
         "il": _ORTAK["il"], "tur": _ORTAK["tur"], "konu": _ORTAK["konu"], **_TARIH}, "required": ["firma"]}},
    {"type": "function", "name": "acik_ihaleler",
     "description": "Teklif tarihi henüz geçmemiş ihale ilanları, en yakın tarihten başlayarak. En fazla 20 satır. "
                    "Soruda iş konusu geçiyorsa (yemek, temizlik, perde) 'konu' MUTLAKA verilmeli; verilmezse tüm ilanlar gelir.",
     "parameters": {"type": "object", "properties": _ORTAK}},
    {"type": "function", "name": "sartname_sor",
     "description": "SADECE kullanıcının yüklediği ihale dokümanının (idari/teknik şartname) içinde arama yapar. "
                    "Geçmiş ihale sonuçları ya da kazananlar için KULLANMA.",
     "parameters": {"type": "object", "properties": {"soru": {"type": "string", "description": "Belgeye sorulacak soru"}},
                    "required": ["soru"]}},
    {"type": "function", "name": "mevzuat_sor",
     "description": "Kamu ihale mevzuatında (4734, 4735, uygulama yönetmelikleri, Kamu İhale Genel Tebliği, eşik değerler, "
                    "başvurular, muayene-kabul, fiyat farkı esasları, tip şartnameler) arama yapar; madde alıntılı cevabı "
                    "program yazar. Genel kural, oran, süre, tutar, 'mevzuata uygun mu' soruları için.",
     "parameters": {"type": "object", "properties": {
         "soru": {"type": "string", "description": "Kullanıcının mevzuat sorusu (kendi kelimeleriyle; takipte açık hâli)"},
         "is_turu": {"type": "string", "enum": ["mal", "hizmet", "yapim", "danismanlik"],
                     "description": "Sadece kullanıcı iş türünü söylediyse"},
         "tarih": {"type": "string", "description": "Sadece kullanıcı tarih/yıl söylediyse YYYY-MM-DD"}},
         "required": ["soru"]}},
]
for _t in ARAC_TANIMLARI:                                            # parametreler isteğe bağlı: katı şema doğrulamasını kapat
    _t["strict"] = False


def _araci_calistir(ad, parametreler, belge, kullanici_sorusu="", kullanici_metinleri=None):
    """Modelin istediği aracı çalıştırır. Döner: JSON'a çevrilebilir sonuç."""
    try:
        if ad == "kapsam":
            return {k: v for k, v in araclar.kapsam().items() if k in ("ozet", "son_bulten")}
        if ad == "sartname_sor":
            if belge is None:
                return {"hata": "Kullanıcı henüz bir ihale dokümanı yüklemedi."}
            import rag                                              # şartname aracı sadece gerekince yüklensin
            liste_sorusu = bool(rag.LISTE_SORUSU.search(rag._kucuk(kullanici_sorusu)))   # tablo sadece kullanıcı listeyi sorduysa
            if liste_sorusu and belge.get("istenen"):               # liste ve cevap tamamen kodla: model çağrısı (ve parası) yok
                return {"bulundu": True, "cevap": "İstenen belgeler listesi kullanıcıya tablo olarak gösteriliyor.",
                        "kaynaklar": [], "istenen_belgeler": [{"bent": x["bent"], "kisa": x["kisa"]}
                                                              for x in belge["istenen"]["maddeler"]]}
            return rag.sartname_cevapla(belge, parametreler.get("soru", ""), liste_sorusu=liste_sorusu)
        if ad in ("sonuc_istatistigi", "sonuc_listesi", "acik_ihaleler", "firma_siralamasi"):
            return getattr(araclar, ad)(**parametreler)
        if ad == "firma_profili":
            import firma                                            # firma modülü (ad tablosu) sadece gerekince yüklensin
            return firma.firma_profili(**{k: v for k, v in parametreler.items() if k != "alim"})   # profil ikisini de gösterir
        if ad == "mevzuat_sor":
            import mevzuat                                          # PostgreSQL bağlantısı sadece gerekince
            from datetime import date as _date
            tarih = _date.fromisoformat(parametreler["tarih"]) if parametreler.get("tarih") else None
            return mevzuat.mevzuat_cevapla(parametreler.get("soru") or kullanici_sorusu, parametreler.get("is_turu"),
                                           tarih, kullanici_metni=kullanici_sorusu,
                                           kullanici_metinleri=kullanici_metinleri or [kullanici_sorusu])   # tarihler kullanıcının mesajlarından
        return {"hata": f"Bilinmeyen araç: {ad}"}
    except TypeError as hata:                                       # model tanımsız bir parametre gönderdiyse
        return {"hata": f"Geçersiz parametre: {hata}"}
    except openai.APIError:                                         # OpenAI hatası (kota, erişim, bağlantı): sor() düzgün mesaj verir
        raise
    except Exception as hata:                                       # şartname tarafında API hatası vb.: sohbet çökmesin
        return {"hata": f"İşlem yapılamadı: {type(hata).__name__}"}


# ---------- listeler: tabloyu model değil program basar ----------

LISTE_ARACLARI = {                                                  # araç adı -> (sonuçtaki liste anahtarı, sütunlar)
    "sonuc_listesi": ("sonuclar", [("ikn", "İKN"), ("yuklenici", "Kazanan"), ("sozlesme_bedeli", "Bedel"),
                                   ("yaklasik_maliyet", "Yaklaşık maliyet"),
                                   ("oran_yuzde", "Oran %"), ("teklif_sayisi", "Teklif"), ("sonuc_ilani", "Sonuç ilanı"),
                                   ("konu", "Konu"), ("idare", "İdare"), ("alim_turu", "Alım"), ("usul", "Usul")]),
    "firma_profili": ("sonuclar", [("ikn", "İKN"), ("sozlesme_bedeli", "Bedel"), ("yaklasik_maliyet", "Yaklaşık maliyet"),
                                   ("oran_yuzde", "Oran %"), ("teklif_sayisi", "Teklif"), ("sonuc_ilani", "Sonuç ilanı"),
                                   ("konu", "Konu"), ("idare", "İdare"), ("alim_turu", "Alım"),
                                   ("usul", "Usul")]),              # kazanan zaten belli
    "acik_ihaleler": ("ilanlar", [("ikn", "İKN"), ("ihale_tarihi", "Teklif tarihi"), ("konu", "Konu"), ("il", "İl"),
                                  ("idare", "İdare"), ("usul", "Usul"), ("uyari", "Uyarı")]),
    "firma_siralamasi": ("firmalar", [("sira", "Sıra"), ("yuklenici", "Firma"), ("ihale_sayisi", "İhale"),
                                      ("ihalesiz_alim", "İhalesiz alım"), ("sozlesme_sayisi", "Sözleşme"), ("toplam_bedel_try", "Toplam bedel"),
                                      ("ornek_ikn", "Örnek İKN")]),
    "sartname_sor": ("istenen_belgeler", [("bent", "Bent"), ("kisa", "İstenen belge / şart")]),   # "hangi belgeler" sorusu
}


def _bicim(anahtar, deger, satir):
    """Hücre metni: bedel Türkçe binlik ayraçla ve para birimiyle, boşlar '-'."""
    if deger is None or deger == "":
        return "-"
    if anahtar == "yaklasik_maliyet":                               # her zaman TL (döviz satırında boş)
        return f"{deger:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") + " TRY"
    if anahtar in ("sozlesme_bedeli", "toplam_bedel_try"):
        metin = f"{deger:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")   # 1234567.5 -> 1.234.567,50
        return f"{metin} {satir.get('para_birimi') or 'TRY'}"
    if anahtar == "oran_yuzde":
        return str(deger).replace(".", ",")
    return str(deger)


def tablo_yap(ad, sonuc):
    """Liste aracının çıktısından tablo satırları: [{"İKN": ..., "Kazanan": ...}]. Liste aracı değilse None."""
    if ad not in LISTE_ARACLARI or not isinstance(sonuc, dict):
        return None
    anahtar, sutunlar = LISTE_ARACLARI[ad]
    return [{baslik: _bicim(k, satir.get(k), satir) for k, baslik in sutunlar} for satir in sonuc.get(anahtar, [])]


# ---------- EKAP bağlantısı: tablodaki İKN tıklanınca ihale EKAP'ta açılır ----------

EKAP_ADRES = "https://ekapv2.kik.gov.tr/ekap/search/"              # ihale ayrıntısı: .../search/2026_2205185 (doğrulandı)
EKAP_GOSTER = r"#(.+)$"                                             # hücrede '#' sonrası (asıl İKN) görünsün
IKN_DESENI = re.compile(r"^(\d{4})/(\d+)")                           # İKN başı: yıl/numara ("-4" gibi ek varsa dışarıda kalır)


def ekap_baglantisi(ikn):
    """İKN'den EKAP adresi: '2026/1581446-4' -> '.../search/2026_1581446#2026/1581446-4'. İKN değilse None."""
    ikn = (ikn or "").strip()                                       # boşlukları at, None'u boş metin yap
    eslesme = IKN_DESENI.match(ikn)                                 # yıl/numara kısmını bul
    if not eslesme:                                                 # "-" ya da boş: bağlantı yok
        return None
    return f"{EKAP_ADRES}{eslesme.group(1)}_{eslesme.group(2)}#{ikn}"   # ek bağlantıdan atılır, '#' sonrası hücrede görünür


def ekap_satirlari(satirlar):
    """Tablo satırlarında "İKN" değerini EKAP bağlantısına çevirir (yeni sözlükler; asıl liste değişmez)."""
    return [{**s, "İKN": ekap_baglantisi(s["İKN"])} if "İKN" in s else s for s in satirlar]   # İKN sütunu yoksa aynen


# ---------- uydurma filtre koruması ----------

DENETLENEN = ("konu", "usul", "il", "idare", "yuklenici", "firma")  # soruda geçmesi gereken parametreler
GECMISE_BAKAN = ("firma",)                                          # bunlar önceki mesajlarda (cevaplar dahil) geçse de olur:
                                                                    # kullanıcı listeden "2" der, tam ad önceki cevaptadır


TURKCESIZ = str.maketrans("çğıöşüâîû", "cgiosuaiu")                 # "kırtasiye" ile "kirtasiye" aynı sayılsın


def _bir_harf_farkli(a, b):
    """İki kök arasında en fazla bir yazım farkı var mı (değişen, eksik, fazla ya da yer değiştiren iki komşu harf):
    'sivaz' ~ 'sivas', 'ankra' ~ 'ankar'."""
    if abs(len(a) - len(b)) > 1:
        return False
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:                 # ortak baş kısmı geç
        i += 1
    yer_degisti = a[i:i + 2] == b[i:i + 2][::-1] and a[i + 2:] == b[i + 2:]   # "ankra" / "ankar": r ile a yer değiştirmiş
    return a[i + 1:] == b[i + 1:] or a[i + 1:] == b[i:] or a[i:] == b[i + 1:] or yer_degisti   # değişen / fazla / eksik harf


def _soruda_mi(ifade, metin):
    """İfadedeki kelimelerden birinin kökü (ilk 5 harf) soruda/geçmişte geçiyor mu? 'stor perde' -> 'perdeler' de sayılır.
    Türkçe karaktersiz yazım ('komur' -> 'kömür') ve 5+ harfli kelimede tek harflik yazım hatası ('Sivaz' -> 'Sivas') da sayılır."""
    metin = metin.translate(TURKCESIZ)
    kokler = [k[:5].translate(TURKCESIZ) for k in veri.arama_metni(ifade).split()]
    if any((" " + k) in metin for k in kokler):
        return True
    kelimeler = {w[:5] for w in metin.split() if len(w) >= 5}       # sorudaki kelimelerin kökleri
    return any(len(k) == 5 and any(_bir_harf_farkli(k, w) for w in kelimeler) for k in kokler)


ALIM_DISLAMA = ("haric", "disinda", "olmadan")                       # "istisna hariç": ihalesiz İSTEMİYOR
ALIM_IHALE = (("ihale", "yoluyla"), ("sadece", "ihale"), ("sadece", "ihaleyle"), ("yalnizca", "ihale"),
              ("yalnizca", "ihaleyle"), ("ihaleli",), ("istisnasiz",))   # "sadece ihale yoluyla alınanlar"


def _ihalesiz_anilan(t, i):
    """t[i]'den başlayan ihalesiz alım adı varsa bittiği yer (son kelime sırası), yoksa None.
    "istisna(lar/ya/lı)", "ihalesiz", "dmo", "devlet malzeme", "kapsam dışı alım/olan/sözleşme", "3 g", "3g".
    "istisnai durum" ve "kapsam dışı soru" sayılmaz."""
    w = t[i]
    if (w.startswith("istisna") and not w.startswith(("istisnai", "istisnasiz"))) or w.startswith("ihalesiz") or w == "dmo":
        return i
    bend = i + 1 if w == "3" and t[i + 1:i + 2] == ["g"] else i if w == "3g" else None   # 4734/3-g: "3 g" ya da "3g"
    if bend is not None and (t[i - 1:i] == ["4734"] or (len(t) > bend + 1 and
                                                       t[bend + 1].startswith(("al", "ile", "kapsam", "istisna", "bend")))):
        return bend                                                 # "son 3 g" (gün) sayılmaz
    if w == "devlet" and t[i + 1:i + 2] == ["malzeme"]:
        return i + 1
    if w == "kapsam" and t[i + 1:i + 2] == ["disi"] and len(t) > i + 2 and \
            t[i + 2].startswith(("al", "sozles", "kayit", "olan", "ihale")):
        return i + 2
    return None


def alim_istegi(metin):
    """Kullanıcının mesajı hangi alım türünü açıkça istiyor? Döner: {"ihalesiz", "ihale"} alt kümesi.
    İhalesiz adının hemen ardından (2 kelime içinde) "hariç / dışında / olmadan / dahil değil" gelirse ihale isteğidir."""
    t = (veri.arama_metni(metin) or "").translate(TURKCESIZ).split()   # "DMO'nun" -> "dmo nun"
    istek = set()
    for i in range(len(t)):
        bit = _ihalesiz_anilan(t, i)
        if bit is not None:
            sonra = t[bit + 1:bit + 3]
            dislama = any(w.startswith(ALIM_DISLAMA) for w in sonra) or sonra[:2] == ["dahil", "degil"]
            istek.add("ihale" if dislama else "ihalesiz")
        if any(tuple(t[i:i + len(k)]) == k for k in ALIM_IHALE):
            istek.add("ihale")
    return istek


def alim_temizle(parametreler, metin):
    """Model 'alim' filtresini kullanıcı ŞİMDİKİ mesajında açıkça istemeden verirse siler (varsayılan: hepsi;
    ihalesizler gizlenmesin, eski bir "DMO" sorusu sonraki sorulara taşınmasın). Döner: (temiz parametreler, silinenler).
    Silinen kullanıcıya not olarak yazılmaz: sonuç zaten geniş (hepsi)."""
    alim = parametreler.get("alim")
    temiz = {k: v for k, v in parametreler.items() if k != "alim"}
    if alim is None or alim == "hepsi":
        return temiz, []
    if isinstance(alim, str) and alim in alim_istegi(metin):
        return dict(parametreler), []
    return temiz, [f"alim={alim}"]


def veri_notlari(cevap, silinenler, donem_yok):
    """Kodun eklediği notlar: uygulanmayan filtre (model 'Sivas'ta' dese bile sonuç il geneli değilse kullanıcı bilsin),
    veride olmayan dönemde elimdeki dönem, Luna'nın 'verim yok' yazım hatası."""
    cevap = re.sub(r"\bverim\b(?= (yok|bulunmuyor))", "veri", cevap)   # "verim yok" -> "veri yok"
    if donem_yok and "2024" not in cevap:                            # kullanıcı neyi sorabileceğini bilsin
        cevap += f"\n\nElimdeki veri şu dönemi kapsıyor: {araclar._araliklar(araclar.kapsam()['tam_aylar'])}."
    if silinenler:
        cevap += ("\n\n> ℹ️ Şu filtre sorunuzda tanınamadığı için uygulanmadı; sonuçlar bu filtre olmadan hesaplandı: "
                  + ", ".join(x.replace("=", ": ") for x in sorted(set(silinenler))))   # "il=Sivas" -> "il: Sivas"
    return cevap


def filtreleri_temizle(parametreler, metin, gecmis_metni=""):
    """Kullanıcının söylemediği konu/usul/il/idare/firma filtrelerini siler. Döner: (temiz parametreler, silinenler).
    gecmis_metni: önceki mesajların tamamı (asistan cevapları dahil); sadece GECMISE_BAKAN parametrelerde kullanılır."""
    temiz, silinen = dict(parametreler), []
    for ad in DENETLENEN:
        if ad not in temiz:
            continue
        bakilan = metin + " " + gecmis_metni if ad in GECMISE_BAKAN else metin
        ayirici = "," if ad != "firma" else "\x00"                  # firma adı virgül içerebilir: bölünmez
        parcalar = [x.strip() for x in str(temiz[ad]).split(ayirici) if x.strip()]
        kalan = [x for x in parcalar if _soruda_mi(x, bakilan)]
        silinen += [f"{ad}={x}" for x in parcalar if x not in kalan]
        if kalan:
            temiz[ad] = ", ".join(kalan)
        else:
            del temiz[ad]
    return temiz, silinen


# ---------- rakam kontrolü ----------

SAYI = re.compile(r"\d+(?:[.,]\d+)*")                                # 5.531 / 93,7 / 2026 / 3.300.000,00


def _degerler(metin):
    """Metindeki sayıların olası değerleri: '93,7' -> {93.7}, '5.531' -> {5531, 5.531}, '2026-06' -> {2026, 6}."""
    sonuc = set()
    for s in SAYI.findall(metin):
        sonuc.add(float(s.replace(".", "").replace(",", ".")) if "," in s else float(s.replace(".", "")))  # Türkçe yazım
        if s.count(".") == 1 and "," not in s:
            sonuc.add(float(s))                                     # '93.7' İngilizce yazım da olabilir
    return sonuc


def dogrulanmayan_sayilar(cevap, kaynaklar):
    """Cevapta geçip araç çıktılarında ya da soruda geçmeyen sayılar. Küçük tamsayılar (liste numarası, ay) sayılmaz."""
    izinli = set()
    for k in kaynaklar:
        izinli |= _degerler(k)
    supheli = []
    for s in SAYI.findall(cevap):
        degerler = _degerler(s)
        if any(d <= 12 and d == int(d) for d in degerler):          # 1., 2. gibi madde numaraları, ay numaraları
            continue
        if not any(abs(d - i) < 0.051 for d in degerler for i in izinli) and s not in supheli:
            supheli.append(s)
    return supheli


# ---------- ana fonksiyon ----------

def _tekrarsiz(kaynaklar):
    """Başka bir alıntının içinde aynen geçen alıntıyı atar: '7.5.1 - İş deneyimini gösteren belgeler:' başlığı,
    aynı bendin tamamı da alıntılanmışsa ayrıca gösterilmez."""
    import rag                                                      # _duz: harf/boşluk farkını yok sayan karşılaştırma
    duz = [rag._duz(k["alinti"]).strip() for k in kaynaklar]
    return [k for i, k in enumerate(kaynaklar)
            if not any(j != i and duz[i] in duz[j] and (len(duz[i]) < len(duz[j]) or j < i) for j in range(len(duz)))]


def _sayilar(metin):
    """Metindeki sayılar: '%70' -> 70, '2.500' -> 2500 (binlik noktası atılmış hali de)."""
    return set(re.findall(r"\d+", metin)) | set(re.findall(r"\d+", metin.replace(".", "")))


def deneyim_tamamla(cevap, soru, belge):
    """İş deneyimi sorusunda kodun kesin bildiği oranı ve diğer deneyim şartını, model cevapta atladıysa ekler.
    Nano bunları bazen yazıyor bazen atlıyor (aynı soruda bir kez %70 yazdı, bir kez yazmadı); şansa bırakılmaz."""
    import rag
    istenen = (belge or {}).get("istenen")
    if not istenen or "deney" not in rag._kokler(soru):            # sadece iş deneyimi soruları
        return cevap
    var = _sayilar(cevap)
    ekler = []
    durum, bentler = rag.is_deneyim_durumu(istenen)
    if durum == "isteniyor":
        for x in bentler[:2]:                                       # oran veren hüküm: "%70", "% 80'inden"
            oranlar = re.findall(r"%\s*(\d+)", x["metin"])
            oran_eksik = oranlar and not set(oranlar) & var
            madde_eksik = x["bent"] not in cevap                    # "7.5.1" ya da "k)" cevapta geçmiyor
            if oran_eksik or madde_eksik:
                ekler.append(f"**Şartnamedeki hüküm:** {x['bent']} “{x['kisa']}”")
    for x in rag.deneyim_sartlari(istenen):                         # iş deneyim belgesi dışındaki şart ("2500 personel")
        anahtar = [n for n in _sayilar(x["metin"]) if len(n) >= 2]
        eksik = (not set(anahtar) <= var) if anahtar else rag._duz(x["metin"][:40]).strip() not in rag._duz(cevap)
        if eksik:
            ekler.append(f"**Diğer deneyim şartı:** {x['bent']} “{x['kisa']}”")
    return "\n\n".join([cevap] + ekler)


ALT_MADDE = re.compile(r"^\s*(\d+)((?:\.\d+)+)\.?\s")                # alıntının başındaki alt madde no: "20.1. Bu ihalede"


def _belgedeki_alt_madde(alinti, belge):
    """Alıntı numarasız kopyalandıysa ("Bu ihalede ...") belgedeki yerinden hemen önceki alt madde numarası
    ("20.1. Bu ihalede ..."). Bulunamazsa None."""
    bas = " ".join(alinti.split())[:40]                             # alıntının başı, boşluklar sadeleşmiş
    if not belge or len(bas) < 15:
        return None
    for b in belge.get("bolumler", []):
        metin = " ".join(b["metin"].split())
        i = metin.find(bas)
        if i < 0:
            continue
        onceki = list(re.finditer(r"(?:^| )(\d+)((?:\.\d+)+)\.? ", metin[:i + 1]))   # alıntıdan önceki "20.1." başlangıçları
        if onceki and metin[onceki[-1].end():i].strip() == "":     # numara alıntının HEMEN önünde olmalı
            return onceki[-1]
        return None
    return None


def madde_tamamla(cevap, alintilar, belge=None):
    """Model 'Madde 20' yazıp alt maddeyi atladıysa, doğrulanmış alıntıdaki numarayla 'Madde 20.1' yapar.
    Numara modelden değil belgeden gelir: alıntının başından, alıntı numarasızsa belgede alıntının hemen önünden.
    Aynı maddeden birden çok alt madde alıntılandıysa (7.3.1, 7.3.7) dokunmaz."""
    altlar = {}                                                     # ana madde -> alıntılardaki alt madde numaraları
    for k in alintilar:
        m = ALT_MADDE.match(k.get("alinti", "")) or _belgedeki_alt_madde(k.get("alinti", ""), belge)
        if m:
            altlar.setdefault(m.group(1), set()).add(m.group(1) + m.group(2))
    for ana, numaralar in altlar.items():
        if len(numaralar) != 1 or re.search(rf"(?<![\d.]){ana}\.\d", cevap):   # birden çok aday ya da zaten yazılmış
            continue
        tam = next(iter(numaralar))                                 # tek aday: "20.1"
        cevap = re.sub(rf"(\b[Mm]adde\s*{ana}(?:\*\*)?[’']\w+)", rf"\g<1> ({tam})", cevap)   # ekli: "Madde 20’ye (20.1)", ek uyumu bozulmaz
        cevap = re.sub(rf"(\b[Mm]adde\s*){ana}(?![.,]?\d|(?:\*\*)?[’']\w)", rf"\g<1>{tam}", cevap)   # eksiz: "Madde 20" -> "Madde 20.1"
    return cevap


BELGE_ATFI = re.compile(r" (bu ihale|bu işin|bu işte|bu ilan|şartname|belgede|dokümanda|ihale doküman)")   # belirli belge


def belge_gerekli_mi(soru, belge):
    """Belge yüklü değilken soru BELİRLİ bir ihaleye/belgeye mi atıf yapıyor ("bu ihalede", "şartnamede")? O zaman
    model çağrılmadan yükleme mesajı. Genel kural soruları ("teminat oranı", "iş deneyim belgesi") mevzuata gider."""
    if belge is not None or not BELGE_ATFI.search(veri.arama_metni(soru) or ""):
        return False
    import mevzuat                                                  # süre sorusu mevzuattan cevaplanır, şartname gerekmez
    return not mevzuat.kural_konusu_mu(soru)


def mevzuat_parametreleri(parametreler, kullanici_metni):
    """mevzuat_sor parametrelerinden kullanıcının SÖYLEMEDİĞİ iş türü ve tarihi atar (model uydurmasın)."""
    import mevzuat
    p, metin = dict(parametreler), rag_kucuk(kullanici_metni)
    if p.get("is_turu") and not (p["is_turu"] in mevzuat.TUR_KALIP and mevzuat.TUR_KALIP[p["is_turu"]].search(metin)):
        del p["is_turu"]
    if p.get("tarih"):                                              # model bir GÜN uydurabilir ("2026 yılında" -> 01.01.2026)
        tam = [f"{y}-{int(a):02d}-{int(g):02d}" for g, a, y in mevzuat.TARIH_TAM.findall(metin)]
        if str(p["tarih"]) not in tam:                              # kullanıcı o tam tarihi yazmadıysa at; yıl metinden hesaplanır
            del p["tarih"]
    return p


def rag_kucuk(metin):
    """Türkçe küçük harf (rag._kucuk ile aynı; rag'ı yüklemeden)."""
    return (metin or "").replace("I", "ı").replace("İ", "i").lower()


BELGE_GEREKLI = ("Bu soru bir ihalenin şartnamesiyle ilgili. Sol menüden ihalenin idari şartnamesini (PDF ya da Word) "
                 "yükleyin, sonra aynı soruyu tekrar sorun; cevabı şartnamedeki maddeden alıntıyla veririm.")
SOHBET = re.compile(r" (teşekkür|tesekkur|sağ ?ol|sag ?ol|eyvallah|tamam|ok|merhaba|selam|günaydın)")   # araç gerektirmez
TEKLIF = re.compile(r"\b(İstersen|İsterseniz|Dilersen|Dilerseniz|ister misin|ister misiniz)\b")


def teklifi_sil(cevap):
    """Cevabın sonundaki 'İstersen ... yazayım mı?' / 'Not: ... İsterseniz ...' paragraflarını siler
    (talimata rağmen model eklerse). İlk paragrafa dokunmaz."""
    parcalar = (cevap or "").rstrip().split("\n\n")
    while len(parcalar) > 1 and TEKLIF.search(parcalar[-1]):
        parcalar.pop()
    return "\n\n".join(parcalar)


IC_TERIM = re.compile(r"araç çıktı|\bveri_yok\b|\boran_dayandigi\b|\beslesen_\w+|function_call|\btool\b",
                      re.IGNORECASE)                                # kullanıcıya görünmemesi gereken iç terimler
CUMLE_SONU = re.compile(r"(?<=[.!?])\s+")                           # cümle sınırı (satır içinde)


def ic_terim_sil(cevap):
    """İç terim geçen CÜMLEYİ siler (talimata rağmen model 'araç çıktısında bulunmuyor' yazarsa). Satır ve paragraf
    yapısı korunur; içinde iç terim kalmayan satırlar boşalırsa atılır."""
    satirlar = []
    for satir in (cevap or "").split("\n"):
        if not IC_TERIM.search(satir):
            satirlar.append(satir)
            continue
        kalan = " ".join(c for c in CUMLE_SONU.split(satir) if not IC_TERIM.search(c))
        if kalan.strip():
            satirlar.append(kalan)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(satirlar)).strip()


def _tarih(iso):
    """'2026-11-27' -> '27.11.2026'."""
    return f"{iso[8:10]}.{iso[5:7]}.{iso[:4]}" if iso and len(iso) >= 10 else (iso or "-")


def acik_ozeti(parametreler, ham):
    """Açık ihale sorusunun cevabı, modelsiz: tablo ekranda; burada kaç ilan bulunduğu ve hangi filtrelerle arandığı
    yazılır. Küçük model bu soruda tablodaki satırları madde madde tekrar ettiği için."""
    p = parametreler or {}
    filtre = [f"{ad}: {p[k]}" for k, ad in (("konu", "konu"), ("il", "il"), ("tur", "tür"), ("usul", "usul"),
                                            ("idare", "idare"), ("haric", "hariç")) if p.get(k)]
    satirlar = [f"Teklif tarihi geçmemiş **{ham.get('toplam_eslesen', 0)}** ihale ilanı bulundu"
                + (f" ({'; '.join(filtre)})" if filtre else "")
                + f"; teklif tarihi en yakın {ham.get('gosterilen', 0)} tanesi aşağıdaki tabloda."]
    if not p.get("konu"):
        satirlar.append("Konu filtresi uygulanmadı. Belirli bir iş arıyorsanız soruda iş konusunu yazın (ör. \"yemek\").")
    satirlar.append(f"Veri son bülten tarihine ({_tarih(ham.get('son_bulten'))}) kadardır. \"Uyarı\" sütununda düzeltme ya da "
                    "iptal ilanı görünen ihaleleri EKAP'tan kontrol edin.")
    return "\n\n".join(satirlar)


KOTA_KODLARI = {"credit_balance_exhausted", "insufficient_quota", "project_spend_limit_exceeded",
                "organization_spend_limit_exceeded", "organization_usage_limit_exceeded"}   # tekrar denemek işe yaramaz


def _hata_mesaji(hata):
    """OpenAI hatasını kullanıcıya gösterilecek sade mesaja çevirir. Ayrıntı terminale yazılır, kullanıcıya değil."""
    if getattr(hata, "code", None) in KOTA_KODLARI:
        return "Asistan şu an kullanılamıyor (kullanım limiti doldu). Lütfen daha sonra tekrar deneyin."
    if isinstance(hata, (openai.AuthenticationError, openai.PermissionDeniedError, openai.NotFoundError,
                         openai.BadRequestError)):
        return "Asistan şu an bir ayar sorunu nedeniyle cevap veremiyor. Lütfen daha sonra tekrar deneyin."
    return "Yapay zekâ servisine şu an ulaşılamıyor. Birkaç dakika sonra tekrar deneyin."   # bağlantı, zaman aşımı, 429, 5xx


def kart_hazirla(belge):
    """Belge yüklenince ihale kartını çıkarır; hata olursa çökmez. Döner: None (sorun yok) ya da kullanıcıya gösterilecek mesaj.
    Kart çıkmasa da belge kullanılabilir (belge["kart"] = None); API hatasında sebep söylenir, çünkü sorular da çalışmayacaktır."""
    import rag                                                      # şartname modülü sadece belge yüklenince gerekir
    try:
        rag.ihale_karti(belge)                                      # künye ve kritik şartlar, alıntıları doğrulanmış
        return None
    except openai.APIError as hata:                                 # kota, erişim, bağlantı: sade mesaj, ayrıntı terminale
        print(f"[API HATASI] ihale kartı: {type(hata).__name__}: {str(hata)[:300]}")
        belge["kart"] = None
        return _hata_mesaji(hata)
    except Exception as hata:                                       # beklenmeyen hata (model çıktısı bozuk vb.)
        print(f"[HATA] ihale kartı: {type(hata).__name__}: {str(hata)[:300]}")
        belge["kart"] = None
        return None                                                 # arayüz "kart çıkarılamadı" notunu zaten gösterir


def sor(soru, gecmis=None, belge=None, model=None):
    """Soruyu cevaplar; OpenAI hatasında çökmez (arayüzde kırmızı hata ekranı yerine sade mesaj).
    Bağlantı, 429 ve 5xx hatalarını OpenAI kütüphanesi zaten kendisi 2 kez tekrar dener; buraya gelen hata kalıcıdır."""
    try:
        return _sor(soru, gecmis, belge, model)
    except openai.APIError as hata:
        print(f"[API HATASI] {type(hata).__name__}: {str(hata)[:300]}")   # yönetici için: terminalde ayrıntı
        return {"cevap": _hata_mesaji(hata), "araclar": [], "tablolar": {}, "kaynaklar": [], "dogrulanmayan": [],
                "hata": type(hata).__name__}


def _model_ayari():
    """Yönlendirme modelinin düşünme seviyesi (.env'de MODEL_EFFORT=low gibi verildiyse)."""
    return {"reasoning": {"effort": os.getenv("MODEL_EFFORT")}} if os.getenv("MODEL_EFFORT") else {}


def _sor(soru, gecmis=None, belge=None, model=None):
    """Soruyu cevaplar. gecmis: [{"role": "user"/"assistant", "content": "..."}]. belge: rag.belge_hazirla() sonucu.
    Döner: {"cevap", "araclar": [(ad, parametreler)], "tablolar": {araç: satırlar},
            "kaynaklar": [{"etiket", "alinti"}] (şartname alıntıları), "dogrulanmayan": [sayılar]}."""
    if belge_gerekli_mi(soru, belge):                               # belirli belgeye atıf, belge yok: model İKN istemesin
        return {"cevap": BELGE_GEREKLI, "araclar": [], "tablolar": {}, "kaynaklar": [], "dogrulanmayan": []}
    girdi = list(gecmis or []) + [{"role": "user", "content": soru}]
    bugun = date.today()
    gecen = date(bugun.year - (bugun.month == 1), (bugun.month - 2) % 12 + 1, 1)      # önceki takvim ayı
    if belge is not None:
        import rag
        belge_notu = BELGE_VAR.format(ad=belge["ad"], kart=rag.kart_metni(belge.get("kart")) or "(kart çıkarılamadı)")
    else:
        belge_notu = BELGE_YOK
    talimat = TALIMAT.format(bugun=bugun.isoformat(), bu_ay=bugun.strftime("%Y-%m"), gecen_ay=gecen.strftime("%Y-%m"),
                             bu_yil=bugun.year, gecen_yil=bugun.year - 1, belge=belge_notu)
    yillar = "yıllar: " + " ".join(str(y) for y in range(2015, bugun.year + 2))   # "geçen yıl" -> 2025 yazabilsin
    kaynaklar, kullanilan, tablolar, alintilar = [soru, talimat, yillar], [], {}, []   # rakam kontrolünün izin verdiği metinler
    son_cagri = {}                                                  # araç adı -> (parametreler, sonuç): son çağrı
    son_silinen, donem_yok = {}, False                              # kodun cevaba ekleyeceği notlar için
    firma_cagrilari = []                                            # firma_profili çağrıları: [(parametreler, sonuç)]
    karma_notlari = []                                              # büyük pakette şartname cevaplarının karma notları
    mevzuat_sonucu = None                                           # mevzuat_sor'un kodla yazılmış cevabı
    araclar_ = [t for t in ARAC_TANIMLARI if belge is not None or t["name"] != "sartname_sor"]   # belge yoksa şartname aracı yok
    kullanici_metni = veri.arama_metni(" ".join([soru] + [m["content"] for m in (gecmis or []) if m["role"] == "user"]))
    gecmis_metni = veri.arama_metni(" ".join(m["content"] for m in (gecmis or [])))   # cevaplar dahil (firma listeden seçimi)
    ham_kullanici = [soru] + [m["content"] for m in reversed(gecmis or []) if m["role"] == "user"]   # kural motoru: önce şimdiki mesaj
    sohbet = len(soru) < 30 and SOHBET.match(veri.arama_metni(soru) or "")   # "teşekkürler", "tamam" gibi kısa mesaj
    zorunlu = belge is not None and not sohbet                      # belge varken karttan ezbere cevap yok: önce araç
    for tur in range(MAKS_TUR):
        yanit = client.responses.create(model=model or os.getenv("MODEL"), instructions=talimat, input=girdi,
                                        tools=araclar_, tool_choice="required" if zorunlu and tur == 0 else "auto",
                                        **_model_ayari())
        kullanim.kaydet("ajan", model or os.getenv("MODEL"), getattr(yanit, "usage", None))   # token sayısı (sayaç açıksa)
        cagrilar = [o for o in yanit.output if o.type == "function_call"]
        if not cagrilar:                                            # araç istemedi: cevap hazır
            break
        girdi += yanit.output                                       # modelin araç isteklerini geçmişe ekle
        for c in cagrilar:
            parametreler = json.loads(c.arguments or "{}")
            parametreler = {k: v for k, v in parametreler.items() if v not in (None, "")}   # boş parametreleri at
            silinen = []
            if c.name == "mevzuat_sor":                             # uydurma iş türü / tarih atılır
                parametreler = mevzuat_parametreleri(parametreler, kullanici_metni)
            elif c.name != "sartname_sor":
                parametreler, silinen = filtreleri_temizle(parametreler, kullanici_metni, gecmis_metni)   # uydurma filtreleri at
                parametreler, _ = alim_temizle(parametreler, soru)  # uydurma alım türü (sadece şimdiki mesaj; not yok)
                if c.name == "firma_profili":                       # profil her zaman ikisini de gösterir
                    parametreler.pop("alim", None)
            if c.name == "firma_profili" and "firma" in parametreler:   # model adı düzelttiyse kullanıcı onaylasın
                parametreler = firma_onayi(parametreler, veri.arama_metni(soru), gecmis_metni)
                if parametreler.get("tur") and not _soruda_mi(parametreler["tur"], kullanici_metni):
                    del parametreler["tur"]                         # tür soruda yoksa uydurmadır (enum: süzgeç koruması yok)
            ham = _araci_calistir(c.name, parametreler, belge, soru, ham_kullanici)
            son_silinen[c.name] = silinen                           # aracın son çağrısında hâlâ silinen filtre: kullanıcıya not
            if isinstance(ham, dict) and ham.get("veri_yok") == araclar.DONEM_YOK:
                donem_yok = True                                    # istenen dönem veride yok
            if silinen and isinstance(ham, dict):                   # modele neyin neden uygulanmadığını söyle
                ham["uygulanmayan_filtreler"] = "Soruda geçmediği için uygulanmadı: " + ", ".join(silinen)
            if c.name == "firma_profili" and isinstance(ham, dict):
                if ham.get("durum") in ("aday", "oneri"):
                    ham["model_notu"] = MODELE_ADAY_NOTU           # kullanıcı seçecek: tahminle tekrar çağırmasın
                firma_cagrilari.append((parametreler, ham))
            if c.name == "sartname_sor" and isinstance(ham, dict) and ham.get("karma_not"):
                karma_notlari.append(ham.pop("karma_not"))         # not modele gitmez: cevaba kod ekler
            if c.name == "mevzuat_sor" and isinstance(ham, dict) and "cevap" in ham:
                mevzuat_sonucu = ham                                # cevabı ve alıntıları kod yazdı
            sonuc = json.dumps(ham, ensure_ascii=False, default=str)
            kullanilan.append((c.name, parametreler))
            son_cagri[c.name] = (parametreler, ham)
            kaynaklar += [sonuc, json.dumps(parametreler, ensure_ascii=False)]   # modelin gönderdiği tarihler de geçerli
            if c.name == "sartname_sor" and isinstance(ham, dict):
                alintilar = _tekrarsiz(ham.get("kaynaklar", []))    # son şartname cevabının doğrulanmış alıntıları
            tablo = tablo_yap(c.name, ham)
            if tablo:                                               # boş tablo gösterilmez
                tablolar[c.name] = tablo                            # aynı araç tekrar çağrılırsa son (düzeltilmiş) sonuç kalır
            girdi.append({"type": "function_call_output", "call_id": c.call_id, "output": sonuc})
        if firma_cagrilari or mevzuat_sonucu:                       # cevabı kod yazdı: modele tekrar gitme
            break                                                   # (tahminle yeni çağrı olmaz, bir çağrı da tasarruf)
    else:                                                           # MAKS_TUR doldu, hâlâ araç istiyor
        return {"cevap": "Bu soruyu güvenilir şekilde cevaplayamadım. Soruyu daraltarak tekrar dener misiniz?",
                "araclar": kullanilan, "tablolar": {}, "kaynaklar": [], "dogrulanmayan": []}

    if mevzuat_sonucu:                                              # mevzuat: cevap, sonuç, alıntılar ve notlar kodla
        return {"cevap": mevzuat_sonucu["cevap"], "araclar": kullanilan, "tablolar": {},
                "kaynaklar": mevzuat_sonucu["kaynaklar"], "dogrulanmayan": []}
    if firma_cagrilari:                                             # firma profili / aday listesi: cevabı kod yazar
        parametreler, ham = firma_cagrisi_sec(firma_cagrilari)      # kullanıcının yazdığı adla yapılan çağrı
        if "firma" not in parametreler:                             # firma adı uydurma diye silindiyse: kullanıcıya sor
            return {"cevap": "Hangi firmayı kastettiğinizi anlayamadım. Firmanın adını (bir kısmı yeter) yazar mısınız?",
                    "araclar": kullanilan, "tablolar": {}, "kaynaklar": [], "dogrulanmayan": []}
        tablo = tablo_yap("firma_profili", ham)                     # seçilen çağrının tablosu (son çağrınınki değil)
        return _firma_sonucu(ham, kullanilan, {"firma_profili": tablo} if tablo else {})
    if "acik_ihaleler" in tablolar:                                 # açık ilan listesi: cevabı kod yazar, tablo altında
        return {"cevap": acik_ozeti(*son_cagri["acik_ihaleler"]), "araclar": kullanilan, "tablolar": tablolar,
                "kaynaklar": alintilar, "dogrulanmayan": []}
    if "sartname_sor" in tablolar and belge is not None:            # "hangi belgeler" sorusu: cevabı kod yazar, tablo altında
        import rag
        return {"cevap": karma_notu(rag.liste_ozeti(belge), karma_notlari), "araclar": kullanilan, "tablolar": tablolar,
                "kaynaklar": alintilar,
                "dogrulanmayan": []}
    cevap = yanit.output_text
    supheli = dogrulanmayan_sayilar(cevap, kaynaklar)
    if supheli:                                                     # bir kez düzelttir; düzeltme notu kullanıcıya görünmez
        girdi += yanit.output
        girdi.append({"role": "developer", "content":
                      f"İç kontrol: taslak cevaptaki şu sayılar araç çıktılarında yok: {', '.join(supheli)}. "
                      "Cevabı baştan, sadece araç çıktılarındaki sayılarla yaz. Araç çıktısında karşılığı yoksa o sayıyı "
                      "hiç yazma. Bu kontrolden, önceki taslaktan ya da düzeltmeden kullanıcıya hiç bahsetme."})
        yanit = client.responses.create(model=model or os.getenv("MODEL"), instructions=talimat, input=girdi,
                                        tools=araclar_, tool_choice="none", **_model_ayari())   # yeni araç çağrısı yaptırma
        kullanim.kaydet("ajan", model or os.getenv("MODEL"), getattr(yanit, "usage", None))   # düzeltme çağrısı da sayılır
        cevap = yanit.output_text
        supheli = dogrulanmayan_sayilar(cevap, kaynaklar)
    if supheli:                                                     # hâlâ varsa kullanıcıya açıkça söyle
        cevap += f"\n\n> ⚠️ Şu sayılar veriden doğrulanamadı, dikkate almayın: {', '.join(supheli)}"
    cevap = teklifi_sil(cevap)                                      # "İstersen ... yapayım mı?" kapanışını at
    cevap = ic_terim_sil(cevap)                                     # "araç çıktısında yok" gibi iç terim cümlesini at
    cevap = veri_notlari(cevap, [x for s in son_silinen.values() for x in s], donem_yok)   # filtre / dönem notları
    if belge is not None and "sartname_sor" in [ad for ad, _ in kullanilan]:
        cevap = madde_tamamla(cevap, alintilar, belge)              # "Madde 20" -> alıntıdaki / belgedeki "Madde 20.1"
        cevap = deneyim_tamamla(cevap, soru, belge)                 # oran / diğer deneyim şartı atlandıysa kod ekler
        cevap = karma_notu(cevap, karma_notlari)                    # büyük paket: teknik şartnamenin seçilen bölümleri
    return {"cevap": cevap, "araclar": kullanilan, "tablolar": tablolar, "kaynaklar": alintilar, "dogrulanmayan": supheli}


def karma_notu(cevap, notlar):
    """Büyük pakette teknik şartnamenin yalnız seçilen bölümlerine bakıldığı notunu cevabın sonuna ekler.
    Birden çok şartname çağrısında aynı not bir kez; cevapta zaten varsa eklenmez."""
    for n in dict.fromkeys(notlar):                                 # sırayı koruyarak tekrarsız
        if n and n not in cevap:
            cevap = f"{cevap}\n\n{n}"
    return cevap


def _firma_sonucu(ham, kullanilan, tablolar):
    """firma_profili sonucundan ajan cevabı: metni kod yazar; adaylar düğme olarak gösterilsin diye 'secenekler'."""
    import firma
    secenekler = [{"anahtar": x["anahtar"], "ad": x["ad"], "etiket": firma.aday_etiketi(x)}   # ad · ihale · tür · il
                  for x in ham.get("adaylar", [])] if ham.get("durum") in ("aday", "oneri") else []
    return {"cevap": firma.ozet(ham), "araclar": kullanilan,
            "tablolar": {k: v for k, v in tablolar.items() if k == "firma_profili"},   # profilde sadece kendi tablosu
            "kaynaklar": [], "dogrulanmayan": [], "secenekler": secenekler,
            "gosterilen": firma.gosterilen(ham) if secenekler else 0}   # düğme sayısı = metindeki numaralı aday


def firma_onayi(parametreler, soru, gecmis=""):
    """Model araca kullanıcının yazmadığı/seçmediği bir ad verdiyse (adı düzeltti, tamamladı ya da önceki listeden
    tahmin etti) onay=True: tek firma bulunsa bile kod 'Bunu mu kastettiniz?' diye sorar. Kural: firma.yazilmis_mi."""
    import firma
    return {**parametreler, "onay": not firma.yazilmis_mi(parametreler.get("firma", ""), soru, gecmis)}


MODELE_ADAY_NOTU = ("Kullanıcıya aday firmalar gösteriliyor, kullanıcı seçecek. Başka bir firma adıyla tekrar çağırma; "
                    "tahminle ad verme.")                           # aday sonucuna eklenir: gereksiz/yanlış çağrı olmasın


def firma_cagrisi_sec(cagrilar):
    """Model aynı soruda firma_profili'ni birden çok kez çağırdıysa gösterilecek olan: kullanıcının YAZDIĞI adla
    yapılan son çağrı (onay=False). Model sonra kendi tahminiyle çağırdıysa ('özkan'+Tekirdağ -> 'Özkan Asbaş')
    o çağrılar yok sayılır; yoksa son çağrı. cagrilar: [(parametreler, sonuç)]."""
    yazilan = [c for c in cagrilar if not c[0].get("onay")]
    return (yazilan or cagrilar)[-1]


def firma_dogrudan(anahtar_):
    """Aday düğmesi ya da sıralamadan "Profili göster": MODEL ÇAĞRILMADAN profil (maliyet sıfır). sor() ile aynı biçim."""
    import firma
    ham = firma.firma_profili(anahtar_=anahtar_)
    tablo = tablo_yap("firma_profili", ham)
    return _firma_sonucu(ham, [("firma_profili", {"anahtar": anahtar_})], {"firma_profili": tablo} if tablo else {})


def gecmis_notu(sonuc):
    """Sohbet geçmişine eklenecek kısa not: model bir sonraki soruda neyin gösterildiğini bilsin ("çıkar", "2. kim",
    "o firma" gibi takipler). Tabloların kısa özeti de yazılır; model tablo içeriğini başka yoldan görmez."""
    not_ = "".join(f"\n[{ad} tablosu gösterildi: {len(t)} satır]" for ad, t in sonuc.get("tablolar", {}).items())
    for ad, t in sonuc.get("tablolar", {}).items():
        if ad == "firma_siralamasi":                                # "2. sıradaki firma" anlaşılsın
            not_ += "\n[Sıralama: " + "; ".join(f"{s.get('Sıra')}. {s.get('Firma')}" for s in t) + "]"
        elif ad in ("sonuc_listesi", "firma_profili"):              # "ilk ihale", "o ihaleyi kim aldı"
            not_ += "\n[İlk satırlar: " + "; ".join(f"{s.get('İKN')} – {s.get('Kazanan', s.get('İdare'))}" for s in t[:5]) + "]"
    if sonuc.get("secenekler"):                                     # aday listesi: "2" ya da "ikincisi" anlaşılsın
        import firma                                                # sadece metinde numaralı olanlar (token tasarrufu)
        n = sonuc.get("gosterilen") or firma.ADAY_SINIRI
        not_ += "\n[Seçenekler: " + "; ".join(f"{i + 1}. {x['ad']}" for i, x in enumerate(sonuc["secenekler"][:n])) + "]"
    if sonuc.get("kaynaklar"):
        not_ += "\n[Kaynaklar (alıntılar) gösterildi: " + "; ".join(k["etiket"] for k in sonuc["kaynaklar"]) + "]"
    return not_


# ---------- terminalden deneme ----------

if __name__ == "__main__":
    import sys
    belge = None
    if len(sys.argv) > 1:                                           # python ajan.py sartname.pdf -> belgeyle dene
        import rag
        print("Belge okunuyor, ihale kartı çıkarılıyor...")
        belge = rag.belge_hazirla(sys.argv[1], os.path.basename(sys.argv[1]))
        if belge is None:
            sys.exit("Belgede okunabilir metin yok (taranmış PDF olabilir).")
        for k in rag.ihale_karti(belge).values():
            print(f"  {k['ad']}: {k['deger'] or '— belgede bulunamadı'}" + (f"  [{k['etiket']}]" if k["etiket"] else ""))
    gecmis = []
    print("İhale asistanı. Çıkmak için boş satır.")
    while True:
        soru = input("\nSoru: ").strip()
        if not soru:
            break
        sonuc = sor(soru, gecmis, belge)
        for ad, p in sonuc["araclar"]:
            print(f"  [araç] {ad} {json.dumps(p, ensure_ascii=False)}")
        print("\n" + sonuc["cevap"])
        for ad, satirlar in sonuc["tablolar"].items():             # tabloyu program basar, model değil
            print(f"\n--- {ad}: {len(satirlar)} satır ---")
            for satir in satirlar:
                print(" | ".join(str(v)[:45] for v in satir.values()))
        for k in sonuc["kaynaklar"]:                                # şartname alıntıları: belgeden birebir
            print(f"\n  📄 {k['etiket']}\n     «{k['alinti']}»")
        gecmis += [{"role": "user", "content": soru}, {"role": "assistant", "content": sonuc["cevap"] + gecmis_notu(sonuc)}]