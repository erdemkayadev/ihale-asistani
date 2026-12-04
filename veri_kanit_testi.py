"""EMEKLİ (Erdem kararı, 2026-12-04): PostgreSQL donmuş SQLite arşiviyle karşılaştırılıyordu; bülten okuyucu düzeltmesiyle 351 dosya yeniden yazıldı, iki kaynak bilerek farklı. Dosya iz için duruyor.

Senaryolu kanıt testi (sinsi fark avcısı K3): bütün bülten araçları aynı girdilerle SQLite'ta ve PostgreSQL'de
(PostgreSQL İKİ KEZ: tekrar kararlılığı) çalışır; çıktılar karakteri karakterine karşılaştırılır. Model yok, $0.
Kullanım: python veri_kanit_testi.py [--hizli]   (rapor: veri_kanit_raporu.txt)
Hedef: 0 fark, 0 tekrar farkı. Tek fark varsa geçiş YOK (spec §5.5)."""
import json                                                           # çıktıların karşılaştırılabilir metni
import random                                                         # sabit tohumlu örnekleme
import re                                                             # kelime ayıklama
import sys                                                            # komut satırı
import time                                                           # süre ölçümü
from collections import Counter                                       # sık kelimeler
from dataclasses import dataclass, field                              # sonuç
from datetime import datetime as _dt                                  # sabit "şimdi"

import araclar                                                        # araçlar
import firma                                                          # firma profili / eşleştirme
import veri                                                           # kaynak seçimi

TOHUM = 20261202                                                      # aynı girdiler her koşuda
TURLER = [None, "Mal", "Hizmet", "Yapım", "Danışmanlık", "hizmet", "YAPIM"]
USULLER = [None, "açık", "pazarlık", "belli istekliler"]
KARAKTERSIZ = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
ARACLAR = ["sonuc_istatistigi", "sonuc_listesi", "firma_siralamasi", "acik_ihaleler"]
DONEMLER = [(None, None), ("2025-01-01", "2025-12-31"), ("2026-01-31", "2026-02-01"), ("2024-06-01", "2024-06-30"),
            ("2026-11-01", None), (None, "2024-12-31"), ("2023-01-01", "2023-12-31"), ("2026-12-01", "2026-01-01")]


class SabitZaman(_dt):
    """Açık ilanlarda 'şimdi' sabit: iki kaynak aynı anı görsün."""
    @classmethod
    def now(cls, tz=None):
        return _dt(2026, 11, 20, 12, 0)


@dataclass
class Sonuc:
    cagri: int = 0                                                    # toplam çağrı
    farklar: list = field(default_factory=list)                       # (ad, girdi, sqlite, pg) ilk 20
    fark_sayisi: int = 0
    pg_tekrar_farki: list = field(default_factory=list)               # PostgreSQL iki koşu farkı
    yavas: list = field(default_factory=list)                         # (ad, girdi, sqlite sn, pg sn)


def _onbellek_temizle():
    """Kaynak değişince süreç içi önbellekler (ad tablosu, tek il idareler) sıfırlanır; yoksa ikinci kaynak birincinin
    önbelleğini kullanır ve sahte 'aynı' sonucu verir."""
    firma.ad_tablosu.cache_clear()
    firma._tek_il_idareler.cache_clear()


def _girdiler(n_komb, n_firma):
    """Sabit tohumla girdi listesi: [(fonksiyon adı, kwargs)]. Veriden kelimeler SQLite'tan bir kez okunur."""
    r = random.Random(TOHUM)
    veri.kaynak_sec("sqlite")
    sayac = Counter(k for (konu,) in veri.sorgu("SELECT konu FROM sonuclar WHERE konu IS NOT NULL /* sira: kume */")
                    for k in (veri.arama_metni(konu) or "").split() if len(k) >= 3)
    konular = [k for k, _ in sayac.most_common(200)] + ["et", "su", "ya", "perde", "tül", "ilaç", "et ve süt"]
    konular += [k.translate(KARAKTERSIZ) for k in konular[:40]] + [k.upper() for k in konular[:20]] + ["", "x", "zzqq"]
    iller = sorted(araclar.ILLER) + ["izmir", "ISTANBUL", "Istanbul", "sivaz", "Yok İl", "ankara ", "GAZİANTEP"]
    idareler = ["belediye", "sağlık", "üniversite", "MİLLİ EĞİTİM", "karayolları", "il özel", "hastane"]
    cagrilar = []
    for i in range(n_komb):
        ad = ARACLAR[i % len(ARACLAR)]
        k = {"tur": r.choice(TURLER), "usul": r.choice(USULLER), "il": r.choice(iller + [None] * 20),
             "konu": r.choice(konular + [None] * 30)}
        if r.random() < 0.15:
            k["idare"] = r.choice(idareler)
        if r.random() < 0.1:
            k["haric"] = r.choice(konular[:50])
        if ad != "acik_ihaleler" and r.random() < 0.3:               # ihalesiz alımlar (2026-12-02)
            k["alim"] = r.choice(["hepsi", "ihale", "ihalesiz"])
        if ad != "acik_ihaleler" and r.random() < 0.3:
            k["baslangic"], k["bitis"] = r.choice(DONEMLER)
        if ad == "sonuc_listesi":
            k["sirala"] = r.choice(["yeni", "bedel", "yaklasik_maliyet"])
            if r.random() < 0.15:
                k["yuklenici"] = r.choice(["ltd", "anonim", "inşaat", "GIDA", "temizlik"])
        cagrilar.append((ad, {a: b for a, b in k.items() if b is not None}))
    tablo = firma.ad_tablosu()
    anahtarlar = sorted(tablo)
    en_cok = sorted(anahtarlar, key=lambda a: (-tablo[a]["ihale"], a))[:max(1, n_firma * 2 // 5)]
    rastgele = r.sample(anahtarlar, k=max(1, n_firma * 3 // 5))
    cagrilar += [("firma_profili", {"anahtar_": a}) for a in en_cok + rastgele]
    for a in r.sample(anahtarlar, k=max(1, n_firma // 5)):              # ipuçlu profil (firma adıyla, il/tür/konu ile)
        ilk = tablo[a]["kelimeler"][0]
        cagrilar.append(("firma_profili", {"firma": ilk, "il": tablo[a]["il"], "tur": tablo[a]["is_turu"],
                                           "konu": r.choice(konular[:30] + [None])}))
    for a in r.sample(anahtarlar, k=max(1, n_firma * 3 // 5)):          # eşleştirme yazımları
        kel = tablo[a]["kelimeler"]
        cagrilar.append(("eslestir", {"aranan": " ".join(kel[:r.randint(1, min(3, len(kel)))])}))
    cagrilar += [("kapsam", {}), ("ad_tablosu", {})]
    return cagrilar


def _cagir(ad, k):
    """Aracı çağırır; çıktıyı karşılaştırılabilir metne çevirir (hata da çıktıdır)."""
    try:
        if ad in ("firma_profili", "eslestir", "ad_tablosu"):
            sonuc = getattr(firma, ad)(**k)
        else:
            sonuc = getattr(araclar, ad)(**k)
    except Exception as e:                                            # iki kaynakta aynı hata da "aynı" sayılır
        sonuc = {"__hata__": f"{type(e).__name__}: {e}"}
    return json.dumps(sonuc, sort_keys=True, ensure_ascii=False, default=repr)


def _kos(kaynak, cagrilar):
    """Bir kaynakta bütün çağrılar. Döner: [(çıktı, süre)]."""
    veri.kaynak_sec(kaynak)
    _onbellek_temizle()
    araclar.datetime = SabitZaman
    sonuclar = []
    for ad, k in cagrilar:
        bas = time.perf_counter()
        sonuclar.append((_cagir(ad, k), time.perf_counter() - bas))
    return sonuclar


def kanit(n_komb=1600, n_firma=500):
    """Kanıt testi. Döner: Sonuc."""
    cagrilar = _girdiler(n_komb, n_firma)
    s = _kos("sqlite", cagrilar)
    p1 = _kos("postgres", cagrilar)
    p2 = _kos("postgres", cagrilar)
    veri.kaynak_sec("sqlite")
    _onbellek_temizle()
    sonuc = Sonuc(cagri=len(cagrilar))
    for (ad, k), (a, ta), (b, tb), (c, _) in zip(cagrilar, s, p1, p2):
        if a != b:
            sonuc.fark_sayisi += 1
            if len(sonuc.farklar) < 20:
                sonuc.farklar.append((ad, k, a, b))
        if b != c:
            sonuc.pg_tekrar_farki.append((ad, k))
        if ad != "ad_tablosu" and tb > 1 and tb > 2 * ta:
            sonuc.yavas.append((ad, k, round(ta, 3), round(tb, 3)))
    return sonuc


def _ilk_fark(a, b):
    """İki metnin ilk ayrıştığı yer (bağlamıyla)."""
    i = next((j for j, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    return f"...{a[max(0, i - 120):i + 200]}\n   pg: ...{b[max(0, i - 120):i + 200]}"


if __name__ == "__main__" and "--zorla" not in sys.argv:            # emekli: yanlışlıkla koşulmasın
    sys.exit("veri_kanit_testi EMEKLİ (2026-12-04). Yine de koşmak için: --zorla")
if __name__ == "__main__":
    hizli = "--hizli" in sys.argv
    sonuc = kanit(*((150, 30) if hizli else (1600, 500)))
    satirlar = [f"Kanıt testi: {sonuc.cagri} çağrı | fark {sonuc.fark_sayisi} | PostgreSQL tekrar farkı "
                f"{len(sonuc.pg_tekrar_farki)} | yavaş (pg > 1 sn ve > 2x sqlite) {len(sonuc.yavas)}"]
    for ad, k, a, b in sonuc.farklar:
        satirlar.append(f"\nFARK {ad} {k}\n   sqlite: {_ilk_fark(a, b)}")
    satirlar += [f"TEKRAR FARKI {ad} {k}" for ad, k in sonuc.pg_tekrar_farki[:20]]
    satirlar += [f"YAVAŞ {ad} {k}: sqlite {ta} sn, pg {tb} sn" for ad, k, ta, tb in sonuc.yavas[:30]]
    metin = "\n".join(satirlar)
    print(metin)
    open("veri_kanit_raporu.txt", "w", encoding="utf-8").write(metin + "\n")
    sys.exit(0 if not sonuc.fark_sayisi and not sonuc.pg_tekrar_farki else 1)
