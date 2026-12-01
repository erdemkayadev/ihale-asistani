"""Sohbet uçları. Her sorgu giriş yapan kullanıcıyla süzülür; başkasının kaydı 404."""
import uuid                                                           # kimlik doğrulama

from django.utils import timezone                                     # yumuşak silme zamanı
from ninja import Router, Schema, Status                              # yönlendirici, şema, durum kodu

from ortak.yetki import bulunamadi                                    # 404 hatası

from .models import Mesaj, Sohbet

yonlendirici = Router(tags=["sohbet"])
SAYFA = 20                                                            # sohbet listesi sayfa boyu
MESAJ_SAYFA = 50                                                      # mesaj listesi sayfa boyu


class SohbetCikti(Schema):
    id: uuid.UUID
    baslik: str
    olusturma: str
    guncelleme: str


class SohbetGirdi(Schema):
    baslik: str | None = None


class MesajCikti(Schema):
    id: uuid.UUID
    rol: str
    metin: str
    durum: str
    veri: dict
    hata_kodu: str
    olusturma: str


def sohbet_cikti(s):
    return {"id": s.id, "baslik": s.baslik, "olusturma": s.olusturma.isoformat(), "guncelleme": s.guncelleme.isoformat()}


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
    sayfa = max(sayfa, 1)
    sorgu = Sohbet.objects.filter(kullanici=request.auth).order_by("-guncelleme", "-olusturma")
    kayitlar = list(sorgu[(sayfa - 1) * SAYFA: sayfa * SAYFA + 1])    # bir fazlası: sonraki sayfa var mı
    return {"sohbetler": [sohbet_cikti(s) for s in kayitlar[:SAYFA]], "sonraki": len(kayitlar) > SAYFA}


@yonlendirici.post("/sohbetler", response={201: SohbetCikti})
def sohbet_olustur(request, girdi: SohbetGirdi = None):
    s = Sohbet.objects.create(kullanici=request.auth, baslik=((girdi and girdi.baslik) or "").strip()[:120])
    return Status(201, sohbet_cikti(s))


@yonlendirici.get("/sohbetler/{uuid:sohbet_id}", response=SohbetCikti)
def sohbet_getir(request, sohbet_id: uuid.UUID):
    return sohbet_cikti(sohbet_al(request, sohbet_id))


@yonlendirici.patch("/sohbetler/{uuid:sohbet_id}", response=SohbetCikti)
def sohbet_guncelle(request, sohbet_id: uuid.UUID, girdi: SohbetGirdi):
    s = sohbet_al(request, sohbet_id)
    if girdi.baslik is not None:
        s.baslik = girdi.baslik.strip()[:120]
        s.save(update_fields=["baslik", "guncelleme"])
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
        sorgu = sorgu.filter(olusturma__gt=onceki.olusturma)
    return {"mesajlar": [mesaj_cikti(m) for m in sorgu[:MESAJ_SAYFA]]}


@yonlendirici.get("/mesajlar/{uuid:mesaj_id}", response=MesajCikti)
def mesaj_getir(request, mesaj_id: uuid.UUID):
    m = Mesaj.objects.filter(id=mesaj_id, sohbet__kullanici=request.auth, sohbet__silindi__isnull=True).first()
    if m is None:
        raise bulunamadi()
    return mesaj_cikti(m)
