"""Hesap uçları: /ben (görüntüle, güncelle, sil). Kayıt/giriş/şifre uçları allauth'ta (/_allauth/app/v1/...)."""
from ninja import Router, Schema, Status                              # yönlendirici, şema, durum kodu

from ortak.metin import temiz                                         # NUL / görünmez karakter temizliği

yonlendirici = Router(tags=["hesap"])


class BenCikti(Schema):
    id: str                                                           # UUID
    email: str
    ad: str
    firma_adi: str


class BenGirdi(Schema):
    ad: str | None = None                                             # sadece verilen alan değişir
    firma_adi: str | None = None


def _cikti(u):
    return {"id": str(u.id), "email": u.email, "ad": u.ad, "firma_adi": u.firma_adi}


@yonlendirici.get("/ben", response=BenCikti)
def ben(request):
    return _cikti(request.auth)                                       # giriş yapan kullanıcı


@yonlendirici.patch("/ben", response=BenCikti)
def ben_guncelle(request, girdi: BenGirdi):
    u = request.auth
    for alan, deger in girdi.dict(exclude_none=True).items():         # e-posta bu şemada yok: değişmez
        setattr(u, alan, temiz(deger)[:u._meta.get_field(alan).max_length])   # alanın kendi uzunluğuyla kes
    u.save(update_fields=["ad", "firma_adi", "guncelleme"])
    return _cikti(u)


@yonlendirici.delete("/ben", response={204: None})
def ben_sil(request):
    """KVKK: hesap ve hesaba ait her şey silinir (bağlı tablolar on_delete ile)."""
    request.auth.delete()
    return Status(204, None)
