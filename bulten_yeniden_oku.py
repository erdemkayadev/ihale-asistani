"""Okuyucu düzeltmesinden sonra etkilenen bülten dosyalarını bulur ve yeniden yazar (2026-12-04, 13(b)/1 düzeltmesi).

Kullanım (proje klasöründen, .venv Python'u ile):
  python bulten_yeniden_oku.py tara tarama.jsonl [isci]   # bütün PDF'ler yeni okuyucuyla; YAZMA YOK (saatler sürebilir)
  python bulten_yeniden_oku.py plan tarama.jsonl plan.json   # veritabanıyla karşılaştır: rapor + yeniden yazılacaklar
  python bulten_yeniden_oku.py uygula plan.json --onay        # plandaki dosyaları yeniden yaz (önce pg_dump yedeği!)

Karşılaştırma birimi (tablo, bülten tarihi, tür): ilan bülteni -> ilanlar, sonuç bülteni -> sonuclar; her grubu tek
dosya doldurur. Grubun ilan_turu dağılımı ya da islenen_dosyalar kaydı (kayit, sonuc) yeni okumayla farklıysa dosya
plana girer. Kontrolü geçmeyen (tekrar, bilinmeyen bölüm, ad/içerik uyumsuz, okunamayan) dosya plana GİRMEZ, raporlanır.
"""
import collections                                                  # dağılım sayımı için
import json                                                         # tarama / plan dosyaları
import sys                                                          # komut satırı
from multiprocessing import Pool                                    # tarama paralel (PDF okuma yavaş)
from pathlib import Path                                            # PDF listesi

import bulten                                                       # yeni okuyucu
import veri                                                         # veritabanı

KLASOR = Path("belgeler/bulten")                                    # bülten PDF'leri


def _tara_bir(yol):
    """Tek PDF: yeni okuyucu sonucu (yazma yok)."""
    try:
        bilgi, kayitlar = bulten.bulteni_oku(yol)
        return {"dosya": yol.name, "tarih": bilgi["bulten_tarihi"], "tur": bilgi["tur"], "sonuc": bilgi["sonuc"],
                "n": len(kayitlar), "dagilim": dict(collections.Counter(k["ilan_turu"] for k in kayitlar)),
                "sorun": bulten.dosya_kontrol(yol.name, bilgi) + bulten.kontrol_et(kayitlar)}
    except Exception as hata:                                       # okunamayan PDF: raporlanır
        return {"dosya": yol.name, "hata": repr(hata)}


def tara(cikti, isci=4):
    """Bütün PDF'leri tarar, her dosya bir JSON satırı."""
    pdfler = sorted(KLASOR.glob("*.pdf"))
    with Pool(isci) as havuz, open(cikti, "w", encoding="utf-8") as f:
        for i, s in enumerate(havuz.imap_unordered(_tara_bir, pdfler, chunksize=4), 1):
            f.write(json.dumps(s, ensure_ascii=False) + "\n")
            if i % 200 == 0:
                print(f"{i}/{len(pdfler)}", flush=True)


def _db_gruplari():
    """Veritabanı: (tablo, tarih, tür) -> {ilan_turu: sayı}."""
    gruplar = collections.defaultdict(dict)
    for tablo in ("ilanlar", "sonuclar"):
        for tarih, tur, ilan_turu, n in veri.sorgu(f"SELECT bulten_tarihi, tur, ilan_turu, COUNT(*) FROM {tablo} "
                                                    "GROUP BY 1, 2, 3 /* sira: kume */"):
            gruplar[(tablo, tarih, tur)][ilan_turu] = n
    return gruplar


def _sonuc_turu_mu(ilan_turu):
    """Sonuç bölümü mü? (eski kesik münferit adında "SONUÇ" kelimesi yok ama sonuç türüdür)"""
    return "SONUÇ" in ilan_turu or ilan_turu == "ÇERÇEVE ANLAŞMA İHALESİ MÜNFERİT SÖZLEŞME"


def plan(tarama, plan_yolu):
    """Taramayı veritabanıyla karşılaştırır; rapor basar, yeniden yazılacak dosyaları plan_yolu'na yazar."""
    satirlar = [json.loads(s) for s in open(tarama, encoding="utf-8")]
    for s in satirlar:                                              # ad/içerik kontrolü burada da (eski tarama dosyası için)
        if "hata" not in s:
            s["sorun"] = sorted(set(s["sorun"]) | set(bulten.dosya_kontrol(s["dosya"], s)))
    hatali = [s for s in satirlar if "hata" in s or s["sorun"]]
    db = _db_gruplari()
    isaret = {d: (k, s) for d, k, s in veri.sorgu("SELECT dosya, kayit, sonuc FROM islenen_dosyalar /* sira: kume */")}
    yeni, dosya_grubu = {}, {}
    for s in satirlar:
        if "hata" in s:
            continue
        g = ("sonuclar" if s["sonuc"] else "ilanlar", s["tarih"], s["tur"])
        if g in dosya_grubu:                                        # iki dosya aynı grubu dolduramaz
            hatali.append({**s, "sorun": [f"aynı grup {dosya_grubu[g]} ile"]})
        dosya_grubu[g] = s["dosya"]
        yeni[g] = s
    hatali_ad = {s["dosya"] for s in hatali}
    yazilacak, eski_tur, yeni_tur = [], collections.Counter(), collections.Counter()
    for g in sorted(set(db) | set(yeni)):
        s = yeni.get(g)
        if s is None:                                               # veritabanında var, dosyası yok (ya da okunamadı)
            print(f"DOSYASIZ GRUP {g}: {db[g]}")
            continue
        if s["dosya"] not in isaret:                                # hiç işlenmemiş dosya (ör. 2022 deneme): bu araç
            print(f"İŞLENMEMİŞ, atlandı: {s['dosya']}")             # sadece YENİDEN okur, yeni dosya eklemez
            continue
        farkli = (db.get(g, {}) != s["dagilim"] or isaret.get(s["dosya"]) != (s["n"], int(s["sonuc"])))
        dogru = sum(n for t, n in db.get(g, {}).items() if _sonuc_turu_mu(t) == (g[0] == "sonuclar"))   # yanlış tabloya
        eski_n = max(dogru, isaret[s["dosya"]][0])                  # yazılmış (başka dosyanın) satırları sayılmaz
        if farkli and s["n"] < eski_n and s["dosya"] not in hatali_ad:   # düzeltme kayıt GETİRMELİ, götürmemeli
            print(f"  KONTROL: {s['dosya']} AZALDI: eski {eski_n}, yeni {s['n']} (plana alınmadı)")
            hatali.append({**s, "sorun": ["kayıt azaldı"]})
            hatali_ad.add(s["dosya"])
        if farkli and s["dosya"] not in hatali_ad:
            yazilacak.append(s["dosya"])
            eski_tur.update(db.get(g, {}))
            yeni_tur.update(s["dagilim"])
    for g, dagilim in sorted(db.items()):                           # yeniden yazılmayan grupta ilan/sonuç türü karışık mı?
        if yeni.get(g, {}).get("dosya") in yazilacak:
            continue
        yanlis = [t for t in dagilim if _sonuc_turu_mu(t) != (g[0] == "sonuclar")]
        if yanlis:                                                  # yanlış tabloya yazılmış ve temizlenmeyecek satırlar
            print(f"KONTROL: {g} yanlış tabloda kalacak türler: {yanlis}")
    print(f"Taranan {len(satirlar)}, kontrolden geçmeyen {len(hatali)}, yeniden yazılacak {len(yazilacak)} dosya.")
    for s in hatali:
        print("  KONTROL:", s["dosya"], s.get("hata") or s["sorun"])
    print("ilan_turu farkı (yazılacak dosyalarda, eski -> yeni):")
    for t in sorted(set(eski_tur) | set(yeni_tur)):
        if eski_tur[t] != yeni_tur[t]:
            print(f"  {eski_tur[t]:>7} -> {yeni_tur[t]:>7}  {t}")
    print(f"  toplam {sum(eski_tur.values())} -> {sum(yeni_tur.values())}")
    json.dump({"dosyalar": yazilacak}, open(plan_yolu, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def uygula(plan_yolu):
    """Plandaki her dosyayı yeni okuyucuyla okur, kontrol eder, TEK işlemde yeniden yazar (veri.dosyayi_yeniden_yaz)."""
    dosyalar = json.load(open(plan_yolu, encoding="utf-8"))["dosyalar"]
    toplam = collections.Counter()
    for i, ad in enumerate(dosyalar, 1):
        try:
            bilgi, kayitlar = bulten.bulteni_oku(KLASOR / ad)
        except Exception as hata:                                   # okunamayan dosya: atla, ötekilere devam
            print(f"[{i}/{len(dosyalar)}] {ad}: ATLANDI (okunamadı: {hata!r})")
            toplam["atlanan"] += 1
            continue
        sorunlar = bulten.dosya_kontrol(ad, bilgi) + bulten.kontrol_et(kayitlar)
        if sorunlar:                                                # tarama sonrası değişmiş olabilir: yazma
            print(f"[{i}/{len(dosyalar)}] {ad}: ATLANDI {sorunlar}")
            toplam["atlanan"] += 1
            continue
        sonuc = veri.dosyayi_yeniden_yaz(ad, "sonuclar" if bilgi["sonuc"] else "ilanlar", kayitlar, bilgi)
        toplam["silinen"] += sonuc["silinen"]
        toplam["yazilan"] += sonuc["yazilan"]
        print(f"[{i}/{len(dosyalar)}] {ad}: silinen {sonuc['silinen']}, yazılan {sonuc['yazilan']}", flush=True)
    print(dict(toplam))


if __name__ == "__main__":
    komut = sys.argv[1] if len(sys.argv) > 1 else ""
    if komut == "tara":
        tara(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 4)
    elif komut == "plan":
        plan(sys.argv[2], sys.argv[3])
    elif komut == "uygula" and "--onay" in sys.argv:
        uygula(sys.argv[2])
    else:
        print(__doc__)
