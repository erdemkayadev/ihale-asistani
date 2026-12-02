"""Çekirdek (ajan.py) ile API arasındaki köprü: işçide çalışır. Geçmişi DB'den kurar, cevabı ve kullanımı yazar."""
import logging                                                        # hata kaydı (soru metni yazılmaz)
import os                                                             # model adı, çekirdek sürümü
import subprocess                                                     # git kısa commit
import time                                                           # süre ölçümü ve önbellek
from functools import lru_cache                                       # süreç başına bir kez

from django.conf import settings                                      # GECMIS_MESAJ
from django.utils import timezone                                     # güncelleme zamanı

from ortak.metin import derin_temizle                                 # NUL temizliği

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
    """Veritabanındaki son bülten tarihi (10 dakikada bir okunur). Okunamazsa (kesinti) None, 60 sn sonra yeniden
    denenir: kesinti boyunca her mesaj bağlantı beklemesine takılmasın."""
    if time.time() - _bulten["zaman"] > 600:
        import araclar                                                # bülten veritabanı
        try:
            _bulten["deger"] = araclar.kapsam().get("son_bulten")
            _bulten["zaman"] = time.time()
        except Exception:
            log.warning("son bülten tarihi okunamadı (bülten veritabanı kesintisi?)", exc_info=True)
            _bulten["deger"], _bulten["zaman"] = None, time.time() - 600 + 60   # 60 sn sonra yeniden dene
    return _bulten["deger"]


_son_bulten_gercek = son_bulten                                       # testler (son_bulten testte sabitlenir)


def _guvenli(fonk):
    """Güven izi alanı: hesaplanamazsa (bülten veritabanı kesintisi) None + log; cevabı ASLA hataya çevirmez."""
    try:
        return fonk()
    except Exception:
        log.warning("güven izi alanı hesaplanamadı: %s", getattr(fonk, "__name__", fonk), exc_info=True)
        return None


def gecmis(sohbet, haric):
    """Modele giden geçmiş: son GECMIS_MESAJ bitmiş mesaj (eskiden yeniye). app.py gibi hata cevapları da girer;
    cevaplarda tablo/seçenek notu ekli."""
    mesajlar = (sohbet.mesajlar.filter(durum__in=("tamam", "hata")).exclude(id__in=haric)
                .order_by("-olusturma", "-id")[:settings.GECMIS_MESAJ])
    return [{"role": m.rol, "content": m.metin + ((m.veri or {}).get("not", "") if m.rol == "assistant" else "")}
            for m in reversed(list(mesajlar))]


def _al(mesaj_id):
    """İşi SADECE 'bekliyor' durumundaki mesaj için alır (atomik). Aynı iş ikinci kez gelirse, mesaj işleniyorsa,
    bitmişse ya da silinmişse None (çift model çağrısı ve çift ödeme olmaz)."""
    alindi = Mesaj.objects.filter(id=mesaj_id, rol="assistant", durum="bekliyor").update(durum="isleniyor")
    if not alindi:
        return None
    return Mesaj.objects.select_related("sohbet__belge__icerik", "sohbet__kullanici").filter(id=mesaj_id).first()


def _soru_mesaji(m):
    """Asistan mesajından hemen önceki kullanıcı mesajı."""
    return m.sohbet.mesajlar.filter(rol="user", olusturma__lte=m.olusturma).order_by("-olusturma").first()


def _hala_var(model, pk):
    """Kayıt silinmediyse kendisi, silindiyse None (iş sürerken hesap/mesaj silinebilir)."""
    return model.objects.filter(pk=pk).first() if pk else None


def _isle(mesaj_id, cagir):
    """Ortak işleyiş: mesajı al, çekirdeği sayaçla çağır, sonucu SADECE mesaj hâlâ 'isleniyor' ise yaz
    (zaman aşımı temizliği 'hata + iade' yaptıysa geç gelen sonuç onu bozmaz), kullanımı her durumda yaz."""
    m = _al(mesaj_id)
    if m is None:
        return
    baslangic = time.monotonic()
    kullanici_id = m.sohbet.kullanici_id
    cagrilar = []
    alanlar = {}
    try:
        with kullanim.sayac() as cagrilar:
            sonuc = cagir(m)
        sonuc["not"] = ajan.gecmis_notu(sonuc)                        # sonraki soruda modelin göreceği tablo özeti
        sonuc = derin_temizle(sonuc)                                  # PostgreSQL NUL kabul etmez
        alanlar = {"veri": sonuc, "metin": sonuc.get("cevap", ""),
                   "iz": {"araclar": sonuc.get("araclar", []), "model": os.getenv("MODEL"), "cekirdek": cekirdek_surumu(),
                          "son_bulten": _guvenli(son_bulten), "belge_sha256": getattr(m, "iz_belge", None)}}
        if sonuc.get("hata"):                                         # OpenAI hatası: sade mesaj + hak iadesi
            alanlar.update(durum="hata", hata_kodu=str(sonuc["hata"])[:40], hak_iade=True)
        else:
            alanlar["durum"] = "tamam"
    except Exception:                                                 # beklenmedik hata: kullanıcıya sade mesaj
        log.exception("soru işlenemedi (mesaj %s)", mesaj_id)       # ayrıntı loga (soru metni değil)
        alanlar = {"metin": GENEL_HATA, "durum": "hata", "hata_kodu": "ic_hata", "hak_iade": True}
    alanlar.update(sure_ms=int((time.monotonic() - baslangic) * 1000), guncelleme=timezone.now())
    yazildi = Mesaj.objects.filter(id=m.id, durum="isleniyor").update(**alanlar)   # koşullu yazım
    if cagrilar:                                                      # para harcandıysa kayda geçsin
        from django.contrib.auth import get_user_model
        servis.yaz(cagrilar, _hala_var(get_user_model(), kullanici_id), "soru",
                   mesaj=_hala_var(Mesaj, m.id) if yazildi else None)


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
