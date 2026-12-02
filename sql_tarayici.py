"""Statik SQL tarayıcısı (sinsi fark avcısı K1). Projedeki SQL metinlerini bulur, SQLite ile PostgreSQL'de sessizce
farklı sonuç verebilecek kalıpları işaretler. Model çağrısı yok, kod çalıştırılmaz (sadece okunur).
Kullanım: python sql_tarayici.py            -> ihlalleri yazar
          python sql_tarayici.py --taban-yaz -> bugünkü ihlalleri testler/sql_ihlal_taban.json'a yazar
Kurallar spec 2026-12-02-bulten-postgresql-design.md §5.3 ve §5.8 K1'de. Yeni bulunan her sinsi fark buraya kural olur."""
import ast                                                            # Python kodunu çalıştırmadan çözümlemek için
import itertools                                                      # olası SQL yorumlarının çarpımı
import json                                                           # taban dosyası
import re                                                             # SQL kalıpları
import sys                                                            # komut satırı
from dataclasses import dataclass                                     # ihlal kaydı
from pathlib import Path                                              # dosya yolları

KUME = "/* sira: kume */"                                             # sonucu küme/sözlük olarak kullanılan sorgu işareti
TEKIL = "/* sira: tekil */"                                           # ORDER BY'ın son öğesi tekil anahtar (GROUP BY anahtarı)
BILINMEYEN = "{…}"                                                    # çözülemeyen f-string parçası
PK_SUTUNLARI = {"bulten_tarihi", "tur", "ilan_turu", "sira"}         # ilanlar/sonuclar birincil anahtarı
NULL_OLAMAZ = {"bulten_tarihi", "tur", "ilan_turu", "sira", "ikn", "dosya"}   # birincil anahtar / NOT NULL sütunlar
ONDALIK = re.compile(r"\b(SUM|AVG)\s*\(\s*[^)]*\b(yaklasik_maliyet|sozlesme_bedeli|kisim_yaklasik)\b", re.I)   # REAL sütun toplamı
SQLITE_FONK = re.compile(r"\b(tr_kucuk|arama_metni|ifnull|group_concat|julianday|strftime)\s*\(", re.I)
SQL_IZI = re.compile(r"\b(LIKE|SELECT|IS NULL|IS NOT NULL|COUNT\(|CASE WHEN)\b|\bIN \(", re.I)   # metin SQL parçası mı
TOPLAMA = re.compile(r"^\s*(COUNT|MAX|MIN|SUM|AVG)\s*\(", re.I)       # tek satır dönen toplama ifadesi
EN_COK_YORUM = 50                                                     # bir SQL için en çok kaç olası yorum denenir
SQL_CUMLESI = re.compile(r"\s*(SELECT\b.*\bFROM\b|INSERT\s+INTO\b|UPDATE\s+\w+\s+SET\b|DELETE\s+FROM\b)", re.I | re.S)
SORGU_ADLARI = {"sorgu", "sozluk_sorgu", "execute", "executemany"}    # SQL alan çağrılar


@dataclass
class Ihlal:
    dosya: str                                                        # dosya yolu
    satir: int                                                        # satır numarası
    kural: str                                                        # kural adı
    sql: str                                                          # ihlalin görüldüğü SQL (çözülmüş hâli)


def anahtar(i):
    """Taban karşılaştırması için satır numarasından bağımsız anahtar: [dosya adı, kural, SQL'in başı]."""
    return [Path(i.dosya).name, i.kural, " ".join(i.sql.split())[:80]]


# ---------- SQL metnini koddan çıkarma ----------
def _sabitler(agaclar):
    """Modül düzeyi metin sabitleri ve metin değerli sözlükler: {"AD": [değer, ...], "modul.AD": [...]}."""
    tablo = {}
    for modul, agac in agaclar.items():
        for dugum in agac.body:
            if not (isinstance(dugum, ast.Assign) and len(dugum.targets) == 1 and isinstance(dugum.targets[0], ast.Name)):
                continue
            ad, deger = dugum.targets[0].id, dugum.value
            degerler = None
            if isinstance(deger, ast.Constant) and isinstance(deger.value, str):
                degerler = [deger.value]
            elif isinstance(deger, (ast.JoinedStr, ast.BinOp)):
                degerler = _yorumlar(deger, tablo)                    # f-string sabit (önceki sabitlerle çözülür)
            elif isinstance(deger, ast.Dict) and all(
                    isinstance(v, (ast.JoinedStr, ast.BinOp)) or (isinstance(v, ast.Constant) and isinstance(v.value, str))
                    for v in deger.values):
                degerler = [y for v in deger.values for y in _yorumlar(v, tablo)]   # SIRALAMA gibi: her değer ayrı yorum
            if degerler:
                tablo[ad] = tablo[f"{modul}.{ad}"] = degerler
    return tablo


def _yorumlar(dugum, sabitler):
    """Bir ifadenin olası metin değerleri (f-string, + birleştirme, sabit adı). Çözülemeyen parça BILINMEYEN olur."""
    if isinstance(dugum, ast.Constant) and isinstance(dugum.value, str):
        return [dugum.value]
    if isinstance(dugum, ast.JoinedStr):
        parcalar = [_yorumlar(v.value if isinstance(v, ast.FormattedValue) else v, sabitler) for v in dugum.values]
        return ["".join(p) for p in itertools.islice(itertools.product(*parcalar), EN_COK_YORUM)]
    if isinstance(dugum, ast.BinOp) and isinstance(dugum.op, ast.Add):
        return ["".join(p) for p in itertools.islice(
            itertools.product(_yorumlar(dugum.left, sabitler), _yorumlar(dugum.right, sabitler)), EN_COK_YORUM)]
    if isinstance(dugum, ast.IfExp):                                 # "x if k else y": iki dal da olası
        return (_yorumlar(dugum.body, sabitler) + _yorumlar(dugum.orelse, sabitler))[:EN_COK_YORUM]
    if isinstance(dugum, ast.Name) and dugum.id in sabitler:
        return sabitler[dugum.id]
    if isinstance(dugum, ast.Attribute) and isinstance(dugum.value, ast.Name):
        ad = f"{dugum.value.id}.{dugum.attr}"
        if ad in sabitler:
            return sabitler[ad]
    if isinstance(dugum, ast.Subscript) and isinstance(dugum.value, ast.Name) and dugum.value.id in sabitler:
        return sabitler[dugum.value.id]                               # SIRALAMA[x]: bütün değerler
    return [BILINMEYEN]


def _docstring_dugumleri(agac):
    """Docstring sabitleri (SQL sayılmaz)."""
    sonuc = set()
    for d in ast.walk(agac):
        if isinstance(d, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and d.body:
            ilk = d.body[0]
            if isinstance(ilk, ast.Expr) and isinstance(ilk.value, ast.Constant) and isinstance(ilk.value.value, str):
                sonuc.add(id(ilk.value))
    return sonuc


# ---------- kurallar ----------
def _yorumsuz(sql):
    """/* ... */ açıklamalarını siler."""
    return re.sub(r"/\*.*?\*/", " ", sql, flags=re.S)


def _kapanis(metin, ac):
    """metin[ac] == '(' ise eşleşen ')' konumu (yoksa -1)."""
    derinlik = 0
    for i in range(ac, len(metin)):
        if metin[i] == "(":
            derinlik += 1
        elif metin[i] == ")":
            derinlik -= 1
            if derinlik == 0:
                return i
    return -1


def _ust_duzey_bol(metin):
    """Parantez dışındaki virgüllerden böler."""
    parcalar, derinlik, bas = [], 0, 0
    for i, h in enumerate(metin):
        derinlik += (h == "(") - (h == ")")
        if h == "," and derinlik == 0:
            parcalar.append(metin[bas:i])
            bas = i + 1
    parcalar.append(metin[bas:])
    return [p.strip() for p in parcalar if p.strip()]


def _siralama_ogeleri(sql):
    """Son ORDER BY'ın öğeleri (LIMIT/OFFSET öncesi). ORDER BY yoksa None."""
    konumlar = [m.end() for m in re.finditer(r"\bORDER\s+BY\b", sql, re.I)]
    if not konumlar:
        return None
    kuyruk = re.split(r"\b(LIMIT|OFFSET)\b|\)\s*$", sql[konumlar[-1]:], flags=re.I)[0]
    return _ust_duzey_bol(kuyruk)


def _oge_tabani(oge):
    """'x DESC NULLS LAST' -> 'x'."""
    return re.sub(r"\s+(ASC|DESC)\b|\s+NULLS\s+(FIRST|LAST)\b|\s+COLLATE\s+\S+", "", oge, flags=re.I).strip()


def _tek_satir(sql):
    """GROUP BY yok ve SELECT listesinin hepsi toplama ifadesi -> tek satır döner."""
    if re.search(r"\bGROUP\s+BY\b", sql, re.I):
        return False
    m = re.match(r"\s*SELECT\s+(DISTINCT\s+)?(.*?)\bFROM\b", sql, re.I | re.S)
    if not m:
        return False
    return all(TOPLAMA.match(oge) for oge in _ust_duzey_bol(m.group(2)))


def _ifade_kurallari(sql):
    """Bir SQL cümlesi için ihlal eden kural adları (küme)."""
    kurallar = set()
    kume = KUME in sql
    temiz = _yorumsuz(sql)
    if re.match(r"\s*SELECT\b", temiz, re.I):
        ogeler = _siralama_ogeleri(temiz)
        if ogeler is None and not kume and not _tek_satir(temiz):
            kurallar.add("siralama_yok")
        if ogeler is not None:
            tabanlar = {_oge_tabani(o).split(".")[-1].lower() for o in ogeler}
            tam_anahtar = PK_SUTUNLARI <= tabanlar or "dosya" in tabanlar          # birincil anahtarın TAMAMI sırada
            if not kume and TEKIL not in sql and (_oge_tabani(ogeler[-1]).split(".")[-1].lower() not in ("sira", "dosya")
                                                  or not tam_anahtar):
                kurallar.add("pk_esitlik_yok")
            for oge in ogeler:
                if re.search(r"\bNULLS\s+(FIRST|LAST)\b", oge, re.I):
                    continue
                taban = _oge_tabani(oge)
                if re.match(r"COUNT\s*\(", taban, re.I):                 # sayım asla NULL değil
                    continue
                if taban.split(".")[-1].lower() not in NULL_OLAMAZ:
                    kurallar.add("nulls_yok")
    kurallar |= _parca_kurallari(temiz, tam=True)
    return kurallar


def _parca_kurallari(sql, tam):
    """SQL parçasında da geçerli kurallar. tam=False: sadece fonksiyon ve toplama kuralları (LIKE kalıbı parametredir)."""
    kurallar = set()
    if SQLITE_FONK.search(sql):
        kurallar.add("sqlite_fonk")
    if ONDALIK.search(sql):                                           # SQLite telafili, PostgreSQL düz toplar: son basamak farkı
        kurallar.add("real_toplam")
    for m in re.finditer(r"\bSUM\s*\(", sql, re.I):
        son = _kapanis(sql, m.end() - 1)
        ic = sql[m.end():son] if son > 0 else ""
        if not re.match(r"\s*CASE\b", ic, re.I) and re.search(r"\bIS\s+(NOT\s+)?NULL\b|[=<>]", ic, re.I):
            kurallar.add("bool_toplam")
    if not tam:
        return kurallar
    if "%" in sql or re.search(r"'[^']*\?[^']*'", sql):
        kurallar.add("yuzde_soru")
    for m in re.finditer(r"\bLIKE\s*'([^']*)'", sql, re.I):
        if any(h.isupper() for h in m.group(1)):
            kurallar.add("like_buyuk")
    for m in re.finditer(r"(?<![/*])/(?![*/])\s*(\w+)?", sql):
        payda = (m.group(1) or "")
        if payda.upper() == "NULLIF" or (payda and re.search(rf"\b{re.escape(payda)}\s*>\s*0\b", sql)):
            continue
        kurallar.add("bolme")
    for m in re.finditer(r"\bFROM\s*\(\s*SELECT\b", sql, re.I):
        ac = sql.index("(", m.start())
        son = _kapanis(sql, ac)
        sonrasi = sql[son + 1:].lstrip() if son > 0 else ""
        if not sonrasi or sonrasi.startswith(")") or re.match(r"(WHERE|GROUP|ORDER|LIMIT|JOIN|UNION|ON)\b", sonrasi, re.I):
            kurallar.add("takma_adsiz_alt_sorgu")
    return kurallar


# ---------- tarama ----------
def tara(yollar):
    """Verilen .py dosyalarını tarar. Döner: [Ihlal] (dosya, satır, kural sırasıyla)."""
    agaclar, kaynaklar = {}, {}
    veri_yolu = Path(__file__).resolve().parent / "veri.py"           # veri.PK gibi sabitler için
    for yol in list(yollar) + ([str(veri_yolu)] if veri_yolu.exists() else []):
        p = Path(yol)
        if p.stem not in agaclar:
            agaclar[p.stem] = ast.parse(p.read_text(encoding="utf-8"))
            kaynaklar[p.stem] = str(p)
    sabitler = _sabitler(agaclar)
    ihlaller = set()
    for yol in yollar:
        modul = Path(yol).stem
        agac = agaclar[modul]
        yerel = {**sabitler, **{k.split(".", 1)[1]: v for k, v in sabitler.items() if k.startswith(modul + ".")}}
        cagri_dugumleri, docstringler = set(), _docstring_dugumleri(agac)
        fonksiyonu = {}                                               # çağrı düğümü -> içinde bulunduğu fonksiyon
        for f in ast.walk(agac):
            if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for alt in ast.walk(f):
                    fonksiyonu[id(alt)] = f                           # iç içe fonksiyonda en içteki kazanır (sonra yazılır)
        for d in ast.walk(agac):                                      # 1) SQL alan çağrılar: tam kurallar
            if not isinstance(d, ast.Call):
                continue
            sql_anahtar = [k.value for k in d.keywords if k.arg == "sql"]   # sorgu(sql="...") biçimi
            if not d.args and not sql_anahtar:
                continue
            if not d.args:
                d = ast.Call(func=d.func, args=sql_anahtar, keywords=[], lineno=d.lineno, col_offset=d.col_offset)
            ad = d.func.attr if isinstance(d.func, ast.Attribute) else getattr(d.func, "id", None)
            if ad not in SORGU_ADLARI:                                # sarmalayıcı: 1. ya da 2. argüman SQL ise o da taranır
                sqlli = [a for a in d.args[:2] if any(SQL_CUMLESI.match(y) for y in _yorumlar(a, yerel) if y != BILINMEYEN)]
                if not sqlli:
                    continue
                d = ast.Call(func=d.func, args=sqlli, keywords=[], lineno=d.lineno, col_offset=d.col_offset)
            for alt in ast.walk(d.args[0]):
                cagri_dugumleri.add(id(alt))
            kapsam = dict(yerel)
            if isinstance(d.args[0], ast.Name) and id(d) in fonksiyonu:   # SQL yerel değişkende: atamalarını çöz
                degerler = []
                for atama in ast.walk(fonksiyonu[id(d)]):
                    if (isinstance(atama, ast.Assign) and len(atama.targets) == 1
                            and isinstance(atama.targets[0], ast.Name) and atama.targets[0].id == d.args[0].id):
                        degerler += _yorumlar(atama.value, yerel)
                        for alt in ast.walk(atama.value):
                            cagri_dugumleri.add(id(alt))              # parça olarak ikinci kez taranmasın
                if degerler:
                    kapsam[d.args[0].id] = degerler[:EN_COK_YORUM]
            for sql in _yorumlar(d.args[0], kapsam):
                for kural in _ifade_kurallari(sql):
                    ihlaller.add(Ihlal(yol, d.lineno, kural, sql))
        if modul == "veri":                                           # soyutlama katmanı: SQLite fonksiyon adlarını taşır
            continue
        for d in ast.walk(agac):                                      # 2) SQL parçası sabitleri: fonksiyon kuralları
            if id(d) in cagri_dugumleri or id(d) in docstringler:
                continue
            if isinstance(d, ast.Constant) and isinstance(d.value, str) and SQL_IZI.search(d.value):
                for kural in _parca_kurallari(d.value, tam=False):
                    ihlaller.add(Ihlal(yol, d.lineno, kural, d.value))
    tekil = {}                                                        # aynı satır + kural: tek kayıt (ilk yorum)
    for i in sorted(ihlaller, key=lambda i: (i.dosya, i.satir, i.kural, i.sql)):
        tekil.setdefault((i.dosya, i.satir, i.kural), i)
    return list(tekil.values())


KAPSAM_DISI = {
    "sql_tarayici.py",                                                # tarayıcının kendisi
    "bulten_tasi.py",                                                 # taşıma aracı: sürücülerle doğrudan, sıra anahtarı değişkenden;
}                                                                     # doğruluğu hücre hücre testlerle kanıtlı (test_bulten_tasi.py)
VERI_KULLANIR = re.compile(r"^\s*(import veri\b|from veri import)", re.M)   # bülten veri katmanını kullanan dosya


def proje_dosyalari(kok):
    """Taranan dosyalar: proje kökünde bülten veri katmanını (veri.py) kullanan .py'ler + veri.py. Mevzuat dosyaları
    zaten PostgreSQL'de (psycopg, %s) — bu taşımanın konusu değil. sunucu/ Django ORM kullanır, taranmaz."""
    secilen = []
    for p in sorted(Path(kok).glob("*.py")):
        if p.name in KAPSAM_DISI:
            continue
        if p.name == "veri.py" or VERI_KULLANIR.search(p.read_text(encoding="utf-8")):
            secilen.append(str(p))
    return secilen


Ihlal.__hash__ = lambda self: hash((self.dosya, self.satir, self.kural, self.sql))   # kümede tekrar olmasın


if __name__ == "__main__":
    kok = Path(__file__).resolve().parent
    bulunan = tara(proje_dosyalari(kok))
    if "--taban-yaz" in sys.argv:
        yol = kok / "testler" / "sql_ihlal_taban.json"
        yol.write_text(json.dumps([anahtar(i) for i in bulunan], ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"taban yazıldı: {len(bulunan)} ihlal -> {yol}")
    for i in bulunan:
        print(f"{Path(i.dosya).name}:{i.satir}  {i.kural:22}  {' '.join(i.sql.split())[:110]}")
    print(f"toplam {len(bulunan)} ihlal")
