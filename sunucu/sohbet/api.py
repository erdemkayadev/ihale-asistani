"""Sohbet uçları. Her sorgu giriş yapan kullanıcıyla süzülür; başkasının kaydı 404."""
import uuid                                                           # kimlik doğrulama

from django.db.models import Q                                        # "sonra" süzgeci

from django.utils import timezone                                     # yumuşak silme zamanı
from ninja import Router, Schema, Status                              # yönlendirici, şema, durum kodu

from ortak.metin import temiz                                         # NUL / görünmez karakter temizliği
from ortak.yetki import bulunamadi                                    # 404 hatası

from .models import Mesaj, Sohbet

yonlendirici = Router(tags=["sohbet"])
SAYFA = 20                                                            # sohbet listesi sayfa boyu
MESAJ_SAYFA = 50                                                      # mesaj listesi sayfa boyu


class SohbetCikti(Schema):
    id: uuid.UUID
    baslik: str
    belge: str | None                                                 # bağlı şartname (BelgeYukleme id)
    olusturma: str
    guncelleme: str


class SohbetGirdi(Schema):
    baslik: str | None = None
    belge: uuid.UUID | None = None                                    # gönderilmezse değişmez; null gönderilirse kaldırılır


class MesajCikti(Schema):
    id: uuid.UUID
    rol: str
    metin: str
    durum: str
    veri: dict
    hata_kodu: str
    olusturma: str


def sohbet_cikti(s):
    return {"id": s.id, "baslik": s.baslik, "belge": str(s.belge_id) if s.belge_id else None, "olusturma": s.olusturma.isoformat(), "guncelleme": s.guncelleme.isoformat()}


def mesaj_cikti(m):
    """Mesajın kullanıcıya giden hâli (iz yok: sadece panel)."""
    return {"id": m.id, "rol": m.rol, "metin": m.metin, "durum": m.durum, "veri": m.veri, "hata_kodu": m.hata_kodu,
            "olusturma": m.olusturma.isoformat()}


def sohbet_al(request, sohbet_id, kilitle=False):
    """Kullanıcının silinmemiş sohbeti; değilse 404."""
    sorgu = Sohbet.objects.filter(id=sohbet_id, kullanici=request.auth)
    if kilitle:
        sorgu = sorgu.select_for_update()                             # aynı anda iki soru yazılmasın
    s = sorgu.first()
    if s is None:
        raise bulunamadi()
    return s


@yonlendirici.get("/sohbetler")
def sohbet_listesi(request, sayfa: int = 1):
    sayfa = min(max(sayfa, 1), 10_000)                                # dev sayı veritabanında taşmasın
    sorgu = Sohbet.objects.filter(kullanici=request.auth).order_by("-guncelleme", "-olusturma")
    kayitlar = list(sorgu[(sayfa - 1) * SAYFA: sayfa * SAYFA + 1])    # bir fazlası: sonraki sayfa var mı
    return {"sohbetler": [sohbet_cikti(s) for s in kayitlar[:SAYFA]], "sonraki": len(kayitlar) > SAYFA}


@yonlendirici.post("/sohbetler", response={201: SohbetCikti})
def sohbet_olustur(request, girdi: SohbetGirdi = None):
    s = Sohbet.objects.create(kullanici=request.auth, baslik=temiz(girdi and girdi.baslik)[:120])
    return Status(201, sohbet_cikti(s))


@yonlendirici.get("/sohbetler/{uuid:sohbet_id}", response=SohbetCikti)
def sohbet_getir(request, sohbet_id: uuid.UUID):
    return sohbet_cikti(sohbet_al(request, sohbet_id))


@yonlendirici.patch("/sohbetler/{uuid:sohbet_id}", response=SohbetCikti)
def sohbet_guncelle(request, sohbet_id: uuid.UUID, girdi: SohbetGirdi):
    s = sohbet_al(request, sohbet_id)
    if girdi.baslik is not None:
        s.baslik = temiz(girdi.baslik)[:120]
    if "belge" in girdi.model_fields_set:                             # belge alanı gönderildiyse (null = kaldır)
        s.belge = None
        if girdi.belge is not None:
            from belgeler.models import BelgeYukleme                  # sadece kendi, silinmemiş yüklemesi
            s.belge = BelgeYukleme.objects.filter(id=girdi.belge, kullanici=request.auth).first()
            if s.belge is None:
                raise bulunamadi()
    s.save(update_fields=["baslik", "belge", "guncelleme"])
    return sohbet_cikti(s)


@yonlendirici.delete("/sohbetler/{uuid:sohbet_id}", response={204: None})
def sohbet_sil(request, sohbet_id: uuid.UUID):
    s = sohbet_al(request, sohbet_id)
    s.silindi = timezone.now()                                        # yumuşak silme
    s.save(update_fields=["silindi", "guncelleme"])
    return Status(204, None)


@yonlendirici.get("/sohbetler/{uuid:sohbet_id}/mesajlar")
def mesaj_listesi(request, sohbet_id: uuid.UUID, sonra: uuid.UUID | None = None):
    s = sohbet_al(request, sohbet_id)
    sorgu = s.mesajlar.order_by("olusturma", "id")
    if sonra is not None:                                             # bu mesajdan sonrakiler
        onceki = s.mesajlar.filter(id=sonra).first()
        if onceki is None:
            raise bulunamadi()
        sorgu = sorgu.filter(Q(olusturma__gt=onceki.olusturma) | Q(olusturma=onceki.olusturma, id__gt=onceki.id))   # aynı an da
    return {"mesajlar": [mesaj_cikti(m) for m in sorgu[:MESAJ_SAYFA]]}


@yonlendirici.get("/mesajlar/{uuid:mesaj_id}", response=MesajCikti)
def mesaj_getir(request, mesaj_id: uuid.UUID):
    m = Mesaj.objects.filter(id=mesaj_id, sohbet__kullanici=request.auth, sohbet__silindi__isnull=True).first()
    if m is None:
        raise bulunamadi()
    return mesaj_cikti(m)


# ---------- soru gönderme (iş kuyruğuna) ----------
from django.conf import settings                                      # noqa: E402  soru uzunluğu
from django.contrib.auth import get_user_model                        # noqa: E402  kullanıcı satır kilidi
from django.db import transaction                                     # noqa: E402  tek işlem
from datetime import timedelta                                        # noqa: E402  sıra düzeltmesi

from ortak.hiz import soru_siniri                                     # noqa: E402  hız sınırı
from ortak.yetki import ApiHatasi                                     # noqa: E402
from tuketim import servis                                            # noqa: E402  kota


class SoruGirdi(Schema):
    metin: str


class SecimGirdi(Schema):
    anahtar: str                                                      # firma anahtarı (aday düğmesinden)
    ad: str                                                           # görünen ad


def _mesaj_baslat(request, sohbet_id, metin):
    """Kota + sıra kontrolü, kullanıcı ve boş asistan mesajını yazar. Döner: (sohbet, kullanıcı mesajı, asistan mesajı)."""
    metin = temiz(metin)
    if not metin:
        raise ApiHatasi("gecersiz_istek", "Soru boş olamaz.", 422)
    get_user_model().objects.select_for_update().get(pk=request.auth.pk)   # aynı hesabın eşzamanlı istekleri sıraya girer
    s = sohbet_al(request, sohbet_id, kilitle=True)
    if not servis.soru_hakki_var_mi(request.auth, timezone.now()):
        raise ApiHatasi("kota_doldu", "Bu ayki soru hakkınız doldu.", 429)
    if s.mesajlar.filter(rol="assistant", durum__in=("bekliyor", "isleniyor")).exists():
        raise ApiHatasi("mesaj_bekliyor", "Önceki sorunun cevabı hazırlanıyor, lütfen bekleyin.", 409)
    if s.belge_id and s.belge.silindi is None and s.belge.icerik.durum != "hazir":
        raise ApiHatasi("belge_hazir_degil", "Şartname henüz hazır değil ya da okunamadı.", 409)
    metin = metin[:settings.SORU_UZUNLUGU]                            # çok uzun soruyu kes
    soru = Mesaj.objects.create(sohbet=s, rol="user", metin=metin)
    cevap = Mesaj.objects.create(sohbet=s, rol="assistant", durum="bekliyor")
    if cevap.olusturma <= soru.olusturma:                             # aynı mikro saniye: cevap sırada sorudan sonra gelsin
        cevap.olusturma = soru.olusturma + timedelta(microseconds=1)
        Mesaj.objects.filter(id=cevap.id).update(olusturma=cevap.olusturma)
    if not s.baslik:
        s.baslik = metin[:60]                                         # ilk sorudan başlık
    s.save(update_fields=["baslik", "guncelleme"])                    # sohbet listede üste çıksın
    return s, soru, cevap


@yonlendirici.post("/sohbetler/{uuid:sohbet_id}/mesajlar", response={202: dict}, throttle=soru_siniri())
def soru_gonder(request, sohbet_id: uuid.UUID, girdi: SoruGirdi):
    import isler                                                      # iş kuyruğu görevleri
    with transaction.atomic():
        _, soru, cevap = _mesaj_baslat(request, sohbet_id, girdi.metin)
        transaction.on_commit(lambda: isler.soru_isi.defer(mesaj_id=str(cevap.id)))   # commit'ten SONRA kuyruğa
    return Status(202, {"kullanici_mesaji": mesaj_cikti(soru), "asistan_mesaji": mesaj_cikti(cevap)})


@yonlendirici.post("/sohbetler/{uuid:sohbet_id}/secim", response={202: dict}, throttle=soru_siniri())
def firma_secimi(request, sohbet_id: uuid.UUID, girdi: SecimGirdi):
    import isler
    with transaction.atomic():
        ad, anahtar = temiz(girdi.ad)[:200], temiz(girdi.anahtar)[:300]
        if not ad or not anahtar:
            raise ApiHatasi("gecersiz_istek", "Firma seçimi eksik.", 422)
        _, soru, cevap = _mesaj_baslat(request, sohbet_id, f"{ad} profili")
        transaction.on_commit(lambda: isler.secim_isi.defer(mesaj_id=str(cevap.id), anahtar=anahtar))
    return Status(202, {"kullanici_mesaji": mesaj_cikti(soru), "asistan_mesaji": mesaj_cikti(cevap)})
