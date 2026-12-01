"""Çekirdek (ajan.py) ile API arasındaki köprü: işçide çalışır. Geçmişi DB'den kurar, cevabı ve kullanımı yazar."""
import logging                                                        # hata kaydı (soru metni yazılmaz)
import os                                                             # model adı, çekirdek sürümü
import subprocess                                                     # git kısa commit
import time                                                           # süre ölçümü ve önbellek
from functools import lru_cache                                       # süreç başına bir kez

from django.conf import settings                                      # GECMIS_MESAJ
from django.db import transaction                                     # satır kilidi

import ajan                                                           # çekirdek
import kullanim                                                       # model çağrısı sayacı
from tuketim import servis                                            # kullanım kaydı

from .models import Mesaj

log = logging.getLogger(__name__)
GENEL_HATA = "Şu an cevap üretilemiyor. Lütfen biraz sonra tekrar deneyin."   # app.py'deki mesajın aynısı


@lru_cache(maxsize=1)
def cekirdek_surumu():
    """Çekirdeğin sürümü: Docker'da CEKIRDEK_SURUM ortam değişkeni, yerelde git kısa commit."""
    if os.getenv("CEKIRDEK_SURUM"):
        return os.environ["CEKIRDEK_SURUM"]
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                              timeout=5).stdout.strip() or "bilinmiyor"
    except Exception:
        return "bilinmiyor"


_bulten = {"zaman": 0.0, "deger": None}                               # son bülten tarihi önbelleği


def son_bulten():
    """Veritabanındaki son bülten tarihi (10 dakikada bir okunur)."""
    if time.time() - _bulten["zaman"] > 600:
        import araclar                                                # bülten veritabanı
        _bulten["deger"] = araclar.kapsam().get("son_bulten")
        _bulten["zaman"] = time.time()
    return _bulten["deger"]


def gecmis(sohbet, haric):
    """Modele giden geçmiş: son GECMIS_MESAJ tamam mesaj (eskiden yeniye), cevaplarda tablo/seçenek notu ekli."""
    mesajlar = (sohbet.mesajlar.filter(durum="tamam").exclude(id__in=haric)
                .order_by("-olusturma")[:settings.GECMIS_MESAJ])
    return [{"role": m.rol, "content": m.metin + (m.veri.get("not", "") if m.rol == "assistant" else "")}
            for m in reversed(list(mesajlar))]


def _al(mesaj_id):
    """İşlenecek asistan mesajını kilitleyip 'isleniyor' yapar. Yoksa ya da bitmişse None (idempotent)."""
    with transaction.atomic():
        m = (Mesaj.objects.select_for_update(of=("self",)).select_related("sohbet__belge__icerik", "sohbet__kullanici")
             .filter(id=mesaj_id, rol="assistant").first())
        if m is None or m.durum not in ("bekliyor", "isleniyor"):
            return None                                               # hesap silinmiş ya da iş zaten bitmiş
        m.durum = "isleniyor"
        m.save(update_fields=["durum", "guncelleme"])
    return m


def _soru_mesaji(m):
    """Asistan mesajından hemen önceki kullanıcı mesajı."""
    return m.sohbet.mesajlar.filter(rol="user", olusturma__lte=m.olusturma).order_by("-olusturma").first()


def _isle(mesaj_id, cagir):
    """Ortak işleyiş: mesajı al, çekirdeği sayaçla çağır, sonucu ve kullanımı yaz."""
    m = _al(mesaj_id)
    if m is None:
        return
    baslangic = time.monotonic()
    kullanici = m.sohbet.kullanici
    try:
        with kullanim.sayac() as cagrilar:
            sonuc = cagir(m)
        sonuc["not"] = ajan.gecmis_notu(sonuc)                        # sonraki soruda modelin göreceği tablo özeti
        m.veri = sonuc
        m.metin = sonuc.get("cevap", "")
        m.iz = {"araclar": sonuc.get("araclar", []), "model": os.getenv("MODEL"), "cekirdek": cekirdek_surumu(),
                "son_bulten": son_bulten(), "belge_sha256": getattr(m, "iz_belge", None)}
        if sonuc.get("hata"):                                         # OpenAI hatası: sade mesaj + hak iadesi
            m.durum, m.hata_kodu, m.hak_iade = "hata", str(sonuc["hata"])[:40], True
        else:
            m.durum = "tamam"
    except Exception:                                                 # beklenmedik hata: kullanıcıya sade mesaj
        log.exception("soru işlenemedi (mesaj %s)", mesaj_id)       # ayrıntı loga (soru metni değil)
        cagrilar = locals().get("cagrilar", [])
        m.metin, m.durum, m.hata_kodu, m.hak_iade = GENEL_HATA, "hata", "ic_hata", True
    m.sure_ms = int((time.monotonic() - baslangic) * 1000)
    m.save()
    if cagrilar:
        servis.yaz(cagrilar, kullanici, "soru", mesaj=m)              # token ve maliyet


_belgeler = {}                                                        # süreç içi belge önbelleği: (içerik id, güncelleme) -> belge
BELGE_ONBELLEK = 8                                                    # en çok kaç şartname bellekte


def belge_onbellegi_temizle():
    _belgeler.clear()


def belge_getir(sohbet):
    """Sohbetin şartnamesi (çekirdeğin beklediği sözlük) ya da None. Ad = kullanıcının kendi dosya adı."""
    y = sohbet.belge
    if y is None or y.silindi is not None or y.icerik.durum != "hazir":
        return None
    ic = y.icerik
    anahtar = (ic.id, ic.guncelleme)                                  # içerik değişince (kart yenilendi) yeniden kur
    if anahtar not in _belgeler:
        import rag                                                    # çekirdek
        from belgeler.arama import PgArama
        if len(_belgeler) >= BELGE_ONBELLEK:
            _belgeler.pop(next(iter(_belgeler)))                      # en eskiyi at
        _belgeler[anahtar] = rag.belge_yukle(ic.kayit, None if ic.tam else PgArama(ic.id))
    belge = dict(_belgeler[anahtar])                                  # sığ kopya: ad hesaba göre
    belge["ad"] = y.ad
    return belge


def soru_isle(mesaj_id):
    """Kullanıcı sorusunu ajan.sor ile cevaplar (sohbete bağlı şartname varsa onunla)."""
    def cagir(m):
        soru = _soru_mesaji(m)
        belge = belge_getir(m.sohbet)
        if belge is not None:
            m.iz_belge = m.sohbet.belge.icerik.sha256                 # güven izine yazılacak
        return ajan.sor(soru.metin, gecmis(m.sohbet, haric=[m.id, soru.id]), belge)
    _isle(mesaj_id, cagir)


def secim_isle(mesaj_id, anahtar):
    """Firma adayı düğmesi: modelsiz profil."""
    _isle(mesaj_id, lambda m: ajan.firma_dogrudan(anahtar))
