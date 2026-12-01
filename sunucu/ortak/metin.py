"""Girdi ve kayıt temizliği: PostgreSQL NUL (\x00) kabul etmez; görünmez karakterler boş soruyu dolu gösterir."""
import re                                                             # karakter süzgeci

GORUNMEZ = re.compile("[\x00\u200b\u200c\u200d\u2060\ufeff]")         # NUL + sıfır genişlikli karakterler


def temiz(metin):
    """NUL ve görünmez karakterleri atar, baş/son boşluğu kırpar (\u00a0 da boşluk sayılır)."""
    return GORUNMEZ.sub("", metin or "").strip()


def derin_temizle(deger):
    """JSON'a yazılacak her metinden NUL karakterini atar (sözlük, liste, anahtar dahil)."""
    if isinstance(deger, str):
        return deger.replace("\x00", "")
    if isinstance(deger, dict):
        return {derin_temizle(k): derin_temizle(v) for k, v in deger.items()}
    if isinstance(deger, (list, tuple)):
        return [derin_temizle(x) for x in deger]
    return deger
