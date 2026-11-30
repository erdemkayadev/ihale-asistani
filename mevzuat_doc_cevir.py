"""İndirilen mevzuattaki eski Word (.doc) dosyalarını bilgisayardaki Word ile .docx'e çevirir, sonra metne çevirir.
Ücretsiz (model çağrısı yok). Güvenlik: Word görünmez açılır, MAKROLAR ZORLA KAPALI, dosya salt okunur açılır.
Kesilirse kaldığı yerden devam eder (.docx'i olanı atlar). Çıktı: acik/<id>/<ad>.docx ve metin/<id>__d<n>.txt.
Kullanım: python mevzuat_doc_cevir.py [--sinir 5]"""
import argparse                                                     # komut satırı seçenekleri
import json                                                         # katalog (belge başlığı, Resmî Gazete)
import time                                                         # süre
from pathlib import Path                                            # dosya yolları

import pythoncom                                                    # Word bağlantısı (COM)
import win32com.client                                              # Word otomasyonu

import mevzuat_indir as mi                                          # aynı klasörler ve metin çıkarıcı

WORD_DOCX = 16                                                      # Word "kaydetme biçimi": .docx
MAKRO_KAPALI = 3                                                    # msoAutomationSecurityForceDisable
YENIDEN_BASLAT = 150                                                # Word bu kadar dosyada bir kapatılıp açılır (bellek)


def word_ac():
    """Görünmez, uyarısız, makroları kapalı bir Word."""
    word = win32com.client.DispatchEx("Word.Application")          # ayrı bir Word süreci (açık belgelerine dokunmaz)
    word.Visible = False
    word.DisplayAlerts = 0                                          # soru penceresi çıkmasın (takılmasın)
    word.AutomationSecurity = MAKRO_KAPALI                          # indirilen dosyadaki makro çalışmasın
    return word


def cevir(word, doc_yolu):
    """.doc -> aynı klasörde .docx. Döner: .docx yolu."""
    hedef = doc_yolu.with_suffix(".docx")
    belge = word.Documents.Open(str(doc_yolu.resolve()), ConfirmConversions=False, ReadOnly=True,
                                AddToRecentFiles=False, Visible=False)
    try:
        belge.SaveAs2(str(hedef.resolve()), FileFormat=WORD_DOCX)
    finally:
        belge.Close(SaveChanges=False)
    return hedef


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sinir", type=int, help="deneme: sadece ilk N dosya")
    a = ap.parse_args()
    katalog = {b["id"]: b for b in json.loads((mi.CIKTI / "katalog.json").read_text(encoding="utf-8"))}
    doclar = sorted(mi.ACIK.glob("*/*.doc"))                       # acik/<id>/<ad>.doc
    if a.sinir:
        doclar = doclar[:a.sinir]
    mi.gunluk(f"DOC çevirme başladı: {len(doclar)} dosya.")
    pythoncom.CoInitialize()
    word, bas, sayim = word_ac(), time.time(), {"cevrildi": 0, "atlandi": 0, "hata": 0, "metin": 0}
    try:
        for i, doc in enumerate(doclar, 1):
            belge_id = doc.parent.name
            hedef = doc.with_suffix(".docx")
            if hedef.exists():                                      # önceki çalışmada çevrilmiş
                sayim["atlandi"] += 1
            else:
                try:
                    cevir(word, doc)
                    sayim["cevrildi"] += 1
                except Exception as hata:                           # bozuk / şifreli dosya: atla, rapora yaz
                    mi.gunluk(f"  çevrilemedi {belge_id}/{doc.name}: {str(hata)[:120]}")
                    sayim["hata"] += 1
                    try:                                            # Word takıldıysa yenisini aç
                        word.Quit()
                    except Exception:
                        pass
                    word = word_ac()
                    continue
            b = katalog.get(belge_id, {"id": belge_id, "baslik": "?", "ad": "?"})
            metin = mi._metin(hedef.read_bytes(), ".docx")
            ust = (f"BAŞLIK: {b.get('baslik')}\nKONU: {b.get('konu')}\nBELGE: {b.get('ad')}\nDOSYA: {doc.name}\n"
                   f"RG: {b.get('rg_tarih')} / {b.get('rg_sayi')}\nKAYNAK: {mi.KOK}/DokumanDownload.aspx?DokumanID={belge_id}"
                   f"\n{'=' * 60}\n")
            sira = sorted(p.name for p in doc.parent.glob("*.doc")).index(doc.name)   # aynı belgedeki kaçıncı .doc
            (mi.METIN / f"{belge_id}__d{sira}.txt").write_text(ust + metin, encoding="utf-8")
            sayim["metin"] += 1
            if i % YENIDEN_BASLAT == 0:                             # uzun çalışmada Word belleği şişmesin
                word.Quit()
                word = word_ac()
                mi.gunluk(f"{i}/{len(doclar)} dosya; {sayim}")
    finally:
        try:
            word.Quit()
        except Exception:
            pass
        pythoncom.CoUninitialize()
    mi.gunluk(f"DOC çevirme bitti ({(time.time() - bas) / 60:.1f} dk): {sayim}")


if __name__ == "__main__":
    main()
