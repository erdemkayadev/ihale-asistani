"""API kökü: /api/v1. Bütün uçlar varsayılan olarak giriş ister."""
from ninja import NinjaAPI                                            # API çatısı
from ninja.errors import AuthenticationError, Throttled, ValidationError   # 401, 429 ve 422 hataları

from ortak.yetki import ApiHatasi, hata, oturum                       # kimlik + hata biçimi

api = NinjaAPI(title="İhale Asistanı API", version="1", urls_namespace="api", auth=oturum)


@api.exception_handler(ApiHatasi)
def _api_hatasi(request, e):
    return hata(e.kod, e.mesaj, e.durum)                              # uçların fırlattığı hatalar


@api.exception_handler(AuthenticationError)
def _giris_gerekli(request, e):
    return hata("giris_gerekli", "Giriş yapmanız gerekiyor.", 401)    # token yok / geçersiz / doğrulanmamış


@api.exception_handler(Throttled)
def _cok_istek(request, e):
    return hata("cok_istek", "Çok sık istek gönderildi, biraz bekleyip tekrar deneyin.", 429)


@api.exception_handler(ValidationError)
def _gecersiz(request, e):
    return hata("gecersiz_istek", "İstek eksik ya da hatalı.", 422)   # şema dışı istek (ayrıntı loga değil kullanıcıya gerekmez)


from hesaplar.api import yonlendirici as hesap_yonlendirici           # noqa: E402  hesap uçları

api.add_router("/", hesap_yonlendirici)

from sohbet.api import yonlendirici as sohbet_yonlendirici          # noqa: E402  sohbet uçları

api.add_router("/", sohbet_yonlendirici)

from tuketim.api import yonlendirici as tuketim_yonlendirici        # noqa: E402  kullanım ucu

api.add_router("/", tuketim_yonlendirici)

from belgeler.api import yonlendirici as belge_yonlendirici         # noqa: E402  şartname uçları

api.add_router("/", belge_yonlendirici)
