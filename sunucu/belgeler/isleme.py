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
from django.utils import timezone                                     # zaman

import ajan                                                           # ihale kartı
import kullanim                                                       # sayaç + embedding
import rag                                                            # belge okuma

from tuketim import servis                                            # kullanım kaydı, kota

from .models import BelgeIcerik, BelgeParca, BelgeYukleme

log = logging.getLogger(__name__)
MAKS_BAYT = 10 * 1024 * 1024                                          # 10 MB (app.py ile aynı)
MAKS_SAYFA = 150                                                      # PDF sayfa sınırı (app.py ile aynı)
MAKS_ACIK_DOCX = 100 * 1024 * 1024                                    # docx açılınca en çok 100 MB (zip bombası)
NOTR_AD = "belge"                                                     # ortak içerikte dosya adı tutulmaz
TARALI = "Belgede okunabilir metin bulunamadı. Taranmış (resim) PDF olabilir."
OKUNAMADI = "Belge okunamadı. Lütfen tekrar yükleyin."


class DosyaGecersiz(Exception):
    """Kullanıcıya gösterilecek sade mesajla."""


def dosya_dogrula(bayt, ad):
    """Uzantı, içerik imzası, boyut, sayfa. Döner: (uzantı, sayfa ya da None)."""
    uzanti = os.path.splitext(ad or "")[1].lower()
    if uzanti not in (".pdf", ".docx"):
        raise DosyaGecersiz("Sadece PDF ya da Word (.docx) yüklenebilir.")
    if len(bayt) > MAKS_BAYT:
        raise DosyaGecersiz("Dosya 10 MB'tan büyük.")
    if uzanti == ".pdf":
        if not bayt.startswith(b"%PDF"):
            raise DosyaGecersiz("Dosya geçerli bir PDF değil.")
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
        if sayfa > MAKS_SAYFA:
            raise DosyaGecersiz(f"Belge {sayfa} sayfa; en fazla {MAKS_SAYFA} sayfa yüklenebilir.")
        return uzanti, sayfa
    if not bayt.startswith(b"PK\x03\x04"):                             # docx bir zip dosyasıdır
        raise DosyaGecersiz("Dosya geçerli bir Word (.docx) belgesi değil.")
    try:
        with zipfile.ZipFile(io.BytesIO(bayt)) as z:
            if sum(i.file_size for i in z.infolist()) > MAKS_ACIK_DOCX:   # açılınca devleşen dosya
                raise DosyaGecersiz("Word belgesi çok büyük.")
            if "word/document.xml" not in z.namelist():
                raise DosyaGecersiz("Dosya geçerli bir Word (.docx) belgesi değil.")
    except zipfile.BadZipFile:
        raise DosyaGecersiz("Word belgesi okunamadı.")
    return uzanti, None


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
        is_gerek = olustu or icerik.durum == "hata" or (icerik.durum == "hazir" and bool(icerik.kart_hatasi))   # kart yeniden
        if is_gerek:
            icerik.durum, icerik.hata_mesaji = "isleniyor", ""
        icerik.save()
        if onceki is not None:
            onceki.silindi, onceki.ad = None, (ad or "belge")[:200]   # silinmişse geri gelir
            onceki.save(update_fields=["silindi", "ad", "guncelleme"])
            yukleme = onceki
        else:
            yukleme = BelgeYukleme.objects.create(kullanici=kullanici, icerik=icerik, ad=(ad or "belge")[:200])
        if is_gerek:
            import isler                                              # iş kuyruğu
            transaction.on_commit(lambda: isler.belge_isi.defer(icerik_id=str(icerik.id)))
    return yukleme, onceki is None


def _ilk_yukleyen(icerik):
    """Maliyetin yazılacağı hesap: içeriği ilk yükleyen."""
    y = BelgeYukleme.tum.filter(icerik=icerik).order_by("olusturma").select_related("kullanici").first()
    return y.kullanici if y else None


def belge_isle(icerik_id):
    """İşçi: dosyayı okur, büyükse parçaları ve vektörleri yazar, kartı çıkarır. Bitmiş içeriğe dokunmaz (idempotent)."""
    with transaction.atomic():
        icerik = BelgeIcerik.objects.select_for_update().filter(id=icerik_id).first()
        if icerik is None or icerik.durum != "isleniyor":
            return
    kullanici = _ilk_yukleyen(icerik)
    cagrilar = []
    try:
        if icerik.kayit and icerik.kayit.get("bolumler"):             # okuma daha önce yapıldı: sadece kart eksik
            belge = rag.belge_yukle(icerik.kayit)
        else:
            belge = _oku(icerik)
            if belge is None:
                icerik.durum, icerik.hata_mesaji = "hata", TARALI
                icerik.save(update_fields=["durum", "hata_mesaji", "guncelleme"])
                return
            if not belge["tam"]:                                      # büyük belge: vektörler
                metinler = rag.parca_metinleri(belge)
                with kullanim.sayac() as c:
                    vektorler = kullanim.embedding_al(metinler, "belge_vektor")
                if c:
                    servis.yaz(c, kullanici, "embedding", icerik=icerik)   # vektör maliyeti ilk yükleyene
                BelgeParca.objects.filter(icerik=icerik).delete()
                BelgeParca.objects.bulk_create([BelgeParca(icerik=icerik, sira=i, metin=m, embedding=v)
                                                for i, (m, v) in enumerate(zip(metinler, vektorler))])
        if not belge.get("kart"):                                     # kart yoksa (ya da önceki denemede çıkmadıysa)
            with kullanim.sayac() as cagrilar:
                kart_hatasi = ajan.kart_hazirla(belge)
            icerik.kart_hatasi = (kart_hatasi or "")[:300]
        icerik.kayit = rag.belge_kaydi(belge)
        icerik.tam = belge["tam"]
        icerik.durum = "hazir"
        icerik.save()
    except Exception:
        log.exception("belge işlenemedi (%s)", icerik_id)
        icerik.durum, icerik.hata_mesaji = "hata", OKUNAMADI
        icerik.save(update_fields=["durum", "hata_mesaji", "guncelleme"])
    if cagrilar:
        servis.yaz(cagrilar, kullanici, "kart", icerik=icerik)


def _oku(icerik):
    """Dosyayı geçici klasöre yazıp çekirdekle okur (vektörsüz; vektörleri bu modül yazar)."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=icerik.uzanti) as f:
        with icerik.dosya.open("rb") as kaynak:
            f.write(kaynak.read())
    try:
        return rag.belge_hazirla(f.name, NOTR_AD, vektor=False)
    finally:
        os.remove(f.name)                                             # geçici dosyayı her durumda sil
