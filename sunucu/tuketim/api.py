"""Kullanım ucu: bu ay kaç soru / belge kullanıldı (maliyet kullanıcıya gösterilmez)."""
from datetime import datetime                                         # ?ay=YYYY-MM

from django.utils import timezone                                     # şimdi
from ninja import Router

from ortak.yetki import ApiHatasi                                     # hatalı ay

from . import servis

yonlendirici = Router(tags=["kullanım"])


@yonlendirici.get("/kullanim")
def kullanim_ozeti(request, ay: str | None = None):
    zaman = timezone.now()
    if ay:
        try:
            zaman = datetime.strptime(ay, "%Y-%m").replace(day=15, tzinfo=servis.IST)   # ayın ortası
            if not 2000 <= zaman.year <= 2100:
                raise ValueError("yıl aralık dışında")
        except ValueError:
            raise ApiHatasi("gecersiz_istek", "Ay YYYY-AA biçiminde olmalı.", 422)
    soru, belge, _ = servis.sinirlar(request.auth)
    return {"soru_kullanilan": servis.soru_kullanilan(request.auth, zaman), "soru_sinir": soru,
            "belge_kullanilan": servis.belge_kullanilan(request.auth, zaman), "belge_sinir": belge}
