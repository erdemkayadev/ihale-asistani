"""İstek kaydı: her isteğe kimlik verir, yöntem/yol/durum/süre/kullanıcı kimliğini loglar. Gövde ve token LOGLANMAZ (KVKK)."""
import logging                                                        # kayıt
import time                                                           # süre
import uuid                                                           # istek kimliği

log = logging.getLogger("istek")


class IstekKaydi:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        kimlik = uuid.uuid4().hex                                     # 32 karakter
        request.istek_kimligi = kimlik
        bas = time.monotonic()
        yanit = self.get_response(request)
        kullanici = getattr(getattr(request, "user", None), "pk", None)   # sadece kimlik (e-posta değil)
        log.info("%s %s %s %dms kullanici=%s istek=%s", request.method, request.path, yanit.status_code,
                 (time.monotonic() - bas) * 1000, kullanici or "-", kimlik)
        yanit["X-Istek-Kimligi"] = kimlik                             # destek talebinde kullanıcı bunu söyler
        return yanit
