"""Şartname yükleme ve işleme. Dosya kontrolü web sürecinde, okuma/kart/vektör işçide."""
import hashlib                                                        # sha256
import io                                                             # bellekte dosya
import logging                                                        # hata kaydı
import os                                                             # geçici dosya silme
import tempfile                                                       # çekirdek dosya yolu ister
import zipfile                                                        # docx (zip) kontrolü

from django.conf import settings                                      # sınırlar
from django.core.files.base import ContentFile                        # dosyayı depolamaya yazmak
from django.db import transaction                                     # kilit + commit sonrası iş
from django.db.models import F, Q                                     # atomik sayaç, koşul
from django.utils import timezone                                     # zaman

import ajan                                                           # ihale kartı
import kullanim                                                       # sayaç + embedding
import rag                                                            # belge okuma

from ortak.metin import derin_temizle                                 # NUL temizliği
from tuketim import servis                                            # kullanım kaydı, kota

from .models import BelgeIcerik, BelgeParca, BelgeYukleme

log = logging.getLogger(__name__)
MAKS_BAYT = 10 * 1024 * 1024                                          # 10 MB (app.py ile aynı)
MAKS_SAYFA = 150                                                      # PDF sayfa sınırı (app.py ile aynı)
MAKS_ACIK_DOCX = 20 * 1024 * 1024                                     # docx açılınca en çok 20 MB (zip bombası / işçiyi yorma)
NOTR_AD = "belge"                                                     # ortak içerikte dosya adı tutulmaz
TARALI = "Belgede okunabilir metin bulunamadı. Taranmış (resim) PDF olabilir."
OKUNAMADI = "Belge okunamadı. Lütfen tekrar yükleyin."
COK_UZUN = "Belge metni çok uzun; en fazla 150 sayfalık şartname yüklenebilir."
MAKS_METIN = 3_000_000                                                # karakter (150 sayfanın birkaç katı)
MAKS_DENEME = 3                                                       # bir içerik en çok kaç kez işlenir (para sınırı)


class DosyaGecersiz(Exception):
    """Kullanıcıya gösterilecek sade mesajla."""


UZANTILAR = (".pdf", ".docx", ".doc", ".zip")                         # PDF, Word, EKAP HTML .doc, EKAP paketi
SAKLANAN = {"pdf": ".pdf", "docx": ".docx", "html": ".doc", "zip": ".zip"}   # içerik imzasından saklanan uzantı
BUYUK_PAKET = ("Dosya 10 MB'tan büyük. EKAP paketindeki proje/çizim dosyaları büyütüyor olabilir: paketin içinden idari "
               "şartnameyi (…_idari_sartname.doc) ve teknik şartnameyi ayrı yükleyebilirsiniz.")


def buyuk_mesaji(ad):
    """10 MB üstü dosya mesajı; zip'te ne yapılacağı da söylenir."""
    return BUYUK_PAKET if (ad or "").lower().endswith(".zip") else "Dosya 10 MB'tan büyük."


def dosya_dogrula(bayt, ad):
    """Uzantı, içerik imzası (paket.on_kontrol: tek kaynak), boyut, sayfa. Döner: (saklanan uzantı, sayfa ya da None).
    Uzantı içerikten belirlenir: .doc uzantılı EKAP HTML'i ".doc", zip ".zip" olarak saklanır."""
    import paket                                                      # imza ve zip sınırları çekirdekte
    uzanti = os.path.splitext(ad or "")[1].lower()
    if uzanti not in UZANTILAR:
        raise DosyaGecersiz("Sadece PDF, Word (.docx) ya da EKAP ihale dokümanı (.zip / .doc) yüklenebilir.")
    if len(bayt) > MAKS_BAYT:
        raise DosyaGecersiz(buyuk_mesaji(ad))
    try:
        tur = paket.on_kontrol(bayt, ad)                              # eski Word, bomba, okunabilir belgesiz paket -> hata
    except paket.PaketHatasi as e:
        raise DosyaGecersiz(str(e))
    if tur == "pdf":
        try:
            from pypdf import PdfReader                               # sayfa sayısı
            okuyucu = PdfReader(io.BytesIO(bayt))
            if okuyucu.is_encrypted:
                raise DosyaGecersiz("PDF şifreli; şifresiz hâlini yükleyin.")
            sayfa = len(okuyucu.pages)
        except DosyaGecersiz:
            raise
        except Exception:
            raise DosyaGecersiz("PDF okunamadı. Dosya bozuk ya da şifreli olabilir.")
        if sayfa == 0:
            raise DosyaGecersiz("PDF'te sayfa yok.")
        if sayfa > MAKS_SAYFA:
            raise DosyaGecersiz(f"Belge {sayfa} sayfa; en fazla {MAKS_SAYFA} sayfa yüklenebilir.")
        return SAKLANAN[tur], sayfa
    if tur == "docx":
        try:
            with zipfile.ZipFile(io.BytesIO(bayt)) as z:
                if sum(i.file_size for i in z.infolist()) > MAKS_ACIK_DOCX:   # açılınca devleşen dosya
                    raise DosyaGecersiz("Word belgesi çok büyük.")
                if "word/document.xml" not in z.namelist():
                    raise DosyaGecersiz("Dosya geçerli bir Word (.docx) belgesi değil.")
        except zipfile.BadZipFile:
            raise DosyaGecersiz("Word belgesi okunamadı.")
    return SAKLANAN[tur], None


def yukle(kullanici, bayt, ad):
    """Hesaba şartname ekler. Döner: (BelgeYukleme, yeni_mi). Kota: yeni yükleme kaydı ayın belge hakkından düşer.
    Aynı içerik ortaksa tekrar işlenmez; 'hata' durumundaki içerik yeniden işlenir."""
    from ortak.yetki import ApiHatasi                                 # kota hatası
    from django.contrib.auth import get_user_model
    uzanti, sayfa = dosya_dogrula(bayt, ad)
    sha = hashlib.sha256(bayt).hexdigest()
    with transaction.atomic():
        get_user_model().objects.select_for_update().get(pk=kullanici.pk)   # aynı hesabın istekleri sıraya
        onceki = BelgeYukleme.tum.filter(kullanici=kullanici, icerik__sha256=sha).first()
        if onceki is None:
            _, belge_siniri, _ = servis.sinirlar(kullanici)
            if servis.belge_kullanilan(kullanici, timezone.now()) >= belge_siniri:
                raise ApiHatasi("kota_doldu", "Bu ayki şartname yükleme hakkınız doldu.", 429)
        icerik, olustu = BelgeIcerik.objects.get_or_create(
            sha256=sha, defaults={"boyut": len(bayt), "sayfa": sayfa, "uzanti": uzanti})   # benzersiz: eşzamanlıda tek
        icerik = BelgeIcerik.objects.select_for_update().get(pk=icerik.pk)   # durum değişikliği tek elden
        if olustu:
            icerik.dosya.save(f"{sha}{uzanti}", ContentFile(bayt), save=False)   # dosya adı sha (kullanıcı adı değil)
        hak_var = icerik.deneme < MAKS_DENEME                         # bozuk dosyaya sonsuz para harcanmasın
        is_gerek = olustu or (hak_var and icerik.durum == "hata") or (
            hak_var and icerik.durum == "hazir" and bool(icerik.kart_hatasi) and icerik.isci_basladi is None)
        if is_gerek and icerik.durum == "hata":
            icerik.durum, icerik.hata_mesaji = "isleniyor", ""        # okuma yeniden; kart denemesinde durum 'hazir' kalır
        icerik.save()
        if onceki is not None:
            onceki.silindi, onceki.ad = None, (ad or "belge")[:200]   # silinmişse geri gelir
            onceki.save(update_fields=["silindi", "ad", "guncelleme"])
            yukleme = onceki
        else:
            yukleme = BelgeYukleme.objects.create(kullanici=kullanici, icerik=icerik, ad=(ad or "belge")[:200])
        if is_gerek:
            import isler                                              # iş kuyruğu
            kullanici_id = str(kullanici.pk)                          # maliyet işi tetikleyen hesaba
            transaction.on_commit(lambda: isler.belge_isi.defer(icerik_id=str(icerik.id), kullanici_id=kullanici_id))
    return yukleme, onceki is None


def _odeyen(icerik, kullanici_id):
    """Maliyetin yazılacağı hesap: işi tetikleyen (hâlâ varsa), yoksa içeriği ilk yükleyen, o da yoksa None."""
    from django.contrib.auth import get_user_model
    if kullanici_id:
        u = get_user_model().objects.filter(pk=kullanici_id).first()
        if u is not None:
            return u
    y = BelgeYukleme.tum.filter(icerik=icerik).order_by("olusturma").select_related("kullanici").first()
    return y.kullanici if y else None


def _al(icerik_id):
    """İçeriği işlemek için atomik olarak alır: okuma bekleyen ('isleniyor') ya da kartı yeniden denenecek ('hazir' +
    kart_hatasi) ve şu an başka işçide OLMAYAN içerik. Alınamazsa None (aynı iş ikinci kez gelirse çift ödeme olmaz)."""
    simdi = timezone.now()
    alindi = BelgeIcerik.objects.filter(
        Q(durum="isleniyor") | Q(durum="hazir") & ~Q(kart_hatasi=""), id=icerik_id, isci_basladi__isnull=True,
    ).update(isci_basladi=simdi, deneme=F("deneme") + 1, guncelleme=simdi)
    return BelgeIcerik.objects.filter(id=icerik_id).first() if alindi else None


def _bitir(icerik, **alanlar):
    """İşçi kilidini bırakarak sonucu yazar."""
    alanlar.update(isci_basladi=None, guncelleme=timezone.now())
    BelgeIcerik.objects.filter(id=icerik.id).update(**alanlar)


def belge_isle(icerik_id, kullanici_id=None):
    """İşçi: dosyayı okur, büyükse parçaları ve vektörleri yazar, kartı çıkarır. Kartı çıkmış içeriğe dokunmaz."""
    icerik = _al(icerik_id)
    if icerik is None:
        return
    odeyen_id = kullanici_id
    try:
        if icerik.durum == "hazir":                                   # okuma tamam: sadece kart yeniden
            belge = rag.belge_yukle(icerik.kayit)
            belge["kart"] = None
        else:
            belge = _oku(icerik)
            if belge is None:
                _bitir(icerik, durum="hata", hata_mesaji=TARALI)
                return
            if len(belge["metin"]) > MAKS_METIN:                      # aşırı uzun metin: işçiyi ve DB'yi yormasın
                _bitir(icerik, durum="hata", hata_mesaji=COK_UZUN)
                return
            belge = derin_temizle(belge)                              # PostgreSQL NUL kabul etmez
            if not belge["tam"]:                                      # büyük belge: vektörler
                metinler = rag.parca_metinleri(belge)
                with kullanim.sayac() as c:
                    vektorler = kullanim.embedding_al(metinler, "belge_vektor")
                if c:
                    servis.yaz(c, _odeyen(icerik, odeyen_id), "embedding", icerik=icerik)   # para harcandı: hemen yaz
                BelgeParca.objects.filter(icerik=icerik).delete()
                BelgeParca.objects.bulk_create([BelgeParca(icerik=icerik, sira=i, metin=m, embedding=v)
                                                for i, (m, v) in enumerate(zip(metinler, vektorler))])
        cagrilar = []
        try:
            with kullanim.sayac() as cagrilar:
                kart_hatasi = ajan.kart_hazirla(belge)
        finally:
            if cagrilar:
                servis.yaz(cagrilar, _odeyen(icerik, odeyen_id), "kart", icerik=icerik)
        _bitir(icerik, kayit=derin_temizle(rag.belge_kaydi(belge)), tam=belge["tam"], durum="hazir",
               kart_hatasi=(kart_hatasi or "")[:300], hata_mesaji="")
    except Exception as e:
        log.exception("belge işlenemedi (%s)", icerik_id)
        import paket                                                  # paket hatası kullanıcıya sade mesajla gider
        if icerik.durum == "hazir":                                   # kart denemesi patladı: belge kullanılabilir kalsın
            _bitir(icerik)
        else:
            mesaj = str(e)[:300] if isinstance(e, paket.PaketHatasi) else OKUNAMADI   # ör. "151 sayfa", "şifreli"
            _bitir(icerik, durum="hata", hata_mesaji=mesaj)


def _oku(icerik):
    """Dosyayı geçici klasöre yazıp çekirdekle okur (vektörsüz; vektörleri bu modül yazar)."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=icerik.uzanti) as f:
        with icerik.dosya.open("rb") as kaynak:
            f.write(kaynak.read())
    try:
        return rag.belge_hazirla(f.name, NOTR_AD, vektor=False)
    finally:
        os.remove(f.name)                                             # geçici dosyayı her durumda sil
