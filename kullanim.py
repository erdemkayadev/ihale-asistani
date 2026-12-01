"""Model çağrısı sayacı: `with sayac() as c:` bloğundaki her OpenAI çağrısının token sayısını toplar.
Blok dışında (Streamlit, testler) hiçbir şey yapmaz. API işçisi bunu kullanıp maliyeti veritabanına yazar."""
import contextvars                                                    # her iş parçacığı / istek kendi sayacını görsün
import os                                                             # embedding modelini .env'den almak için
from contextlib import contextmanager                                 # with bloğu için
from dataclasses import dataclass                                     # kayıt satırı

GRUP = 100                                                            # embedding isteğinde en çok kaç metin birlikte gider

_listeler = contextvars.ContextVar("kullanim_listeleri", default=())  # açık blokların listeleri (dıştan içe)


@dataclass
class Cagri:
    """Tek model çağrısının kaydı. Token bilinmiyorsa None (uydurma yok)."""
    ad: str                                                           # çağrının adı (ajan, kart, mevzuat_vektor...)
    model: str                                                        # model adı
    girdi_token: int | None                                           # toplam girdi tokenı
    onbellek_token: int | None                                        # girdinin önbellekten okunan kısmı
    cikti_token: int | None                                           # çıktı tokenı (embedding'de yok)


@contextmanager
def sayac():
    """Blok boyunca yapılan çağrıları listede toplar. İç içe bloklarda dış blok da iç çağrıları görür."""
    liste = []                                                        # bu bloğun kayıtları
    belirtec = _listeler.set(_listeler.get() + (liste,))              # açık bloklara ekle
    try:
        yield liste
    finally:
        _listeler.reset(belirtec)                                     # blok kapanınca listeden çıkar


def kaydet(ad, model, usage):
    """Bir çağrının usage bilgisini açık bloklara yazar. Responses (input/output) ve Embeddings (prompt) biçimini okur."""
    listeler = _listeler.get()
    if not listeler:                                                  # açık sayaç yok: sessiz
        return
    girdi = onbellek = cikti = None                                   # bilinmiyorsa boş
    if usage is not None:
        if getattr(usage, "input_tokens", None) is not None:          # Responses API
            girdi = usage.input_tokens
            cikti = getattr(usage, "output_tokens", None)
            detay = getattr(usage, "input_tokens_details", None)
            onbellek = getattr(detay, "cached_tokens", None) if detay is not None else None
        else:                                                         # Embeddings API
            girdi = getattr(usage, "prompt_tokens", None)
    kayit = Cagri(ad, model, girdi, onbellek, cikti)
    for liste in listeler:                                            # dış ve iç bloklar hepsi görsün
        liste.append(kayit)


_istemci_nesnesi = None                                               # OpenAI istemcisi (bir kez kurulur)


def _istemci():
    """OpenAI istemcisi (geç yüklenir; testte sahtesiyle değiştirilir)."""
    global _istemci_nesnesi
    if _istemci_nesnesi is None:
        import openai                                                 # sadece embedding gerekince yükle
        _istemci_nesnesi = openai.OpenAI()
    return _istemci_nesnesi


def embedding_al(metinler, ad="embedding"):
    """Metinlerin embedding vektörleri; GRUP'luk isteklerle, her istek sayaca yazılır."""
    model = os.getenv("EMBED_MODEL")                                  # .env'deki embedding modeli
    vektorler = []
    for i in range(0, len(metinler), GRUP):                           # 100'erli gruplar
        yanit = _istemci().embeddings.create(model=model, input=metinler[i:i + GRUP])
        kaydet(ad, model, getattr(yanit, "usage", None))              # token sayısı
        vektorler += [d.embedding for d in yanit.data]                # sırayla ekle
    return vektorler
