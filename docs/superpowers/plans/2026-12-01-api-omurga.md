# API omurgası (Django) — Uygulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Web ve mobilin ortak arka ucu olacak Django API'sini (hesap, kayıtlı sohbet, ortak şartname önbelleği, iş kuyruğu, kota/kullanım, bildirim tabloları) çekirdeğin davranışını değiştirmeden kurmak.

**Architecture:** Çekirdek modüller (ajan.py, rag.py, mevzuat.py …) yerinde kalır; iki küçük çekirdek ekiyle (kullanım sayacı, belgenin saklanabilir hâli) API'ye bağlanır. `sunucu/` altındaki Django projesi çekirdeği import eder; model çağıran her iş Procrastinate işçisinde çalışır, web süreci model çağırmaz. Veri PostgreSQL `ihale_api` veritabanında; vektörler pgvector'de.

**Tech Stack:** Python 3.13, Django 5.2 LTS, django-ninja, django-allauth (headless), procrastinate[django], psycopg 3, pgvector, django-environ, argon2-cffi, pytest + pytest-django.

**Spec:** `docs/superpowers/specs/2026-12-01-api-omurga-design.md` (her görevde açık tut; bölüm numaraları ona göre).

## Global Constraints
- OpenAI'ye istek giden HİÇBİR test yok. `ajan.sor`, `ajan.kart_hazirla`, `ajan.firma_dogrudan`, `kullanim.embedding_al` testte sahtelenir. `mevzuat_testi.py`, `ui_testi.py`, `veri_testi.py`, `simulasyon.py` çalıştırılmaz.
- Kodda her satıra kısa Türkçe açıklama yorumu; tanımlayıcılar Türkçe (proje kuralı).
- Python: her zaman `.venv/Scripts/python.exe`; kabukta `export PYTHONIOENCODING=utf-8`. Yol boşluklu: tırnakla.
- Çekirdek davranışı değişmez: her görev sonunda `kural_testi_yerel.py`, `mevzuat_testi_yerel.py`, `firma_testi.py`, `toplu_kontrol.py` (son satırlar aynı) geçer. Streamlit (`app.py`) aynen çalışır.
- `.env`, `*.db`, `sunucu/medya/` commit edilmez; her commit öncesi `git status`.
- Django 5.2.x; UUID birincil anahtar; tüm zamanlar `Europe/Istanbul` (`TIME_ZONE`), `USE_TZ=True`.
- Hata yanıtı biçimi (kendi uç noktalarımız): `{"kod": "<kod>", "mesaj": "<sade Türkçe>"}`. Kodlar: `kota_doldu` (429), `mesaj_bekliyor` (409), `belge_hazir_degil` (409), `dosya_gecersiz` (422), `bulunamadi` (404).
- Sabitler (app.py ile aynı): soru en çok 500 karakter, `GECMIS_MESAJ = 6`, dosya en çok 10 MB, PDF en çok 150 sayfa. Varsayılan kota: 300 soru, 30 belge / takvim ayı (İstanbul). Silinenlerin kalıcı temizliği 30 gün.
- Başka hesabın kaydı her zaman 404 (varlık sızdırılmaz). `BelgeIcerik` için doğrudan uç nokta yok.
- Test veritabanı Docker `ihale-pg` (127.0.0.1:5433); `.env`'de `API_VERITABANI_URL` (ör. `postgres://…@127.0.0.1:5433/ihale_api`).

## Review Focus
1. Aynı hesap iki cihazdan aynı sohbete aynı anda yazar → biri 202, diğeri 409 `mesaj_bekliyor`; kota sınırında (299/300) iki eşzamanlı istek → tam biri geçer. (Görev 7)
2. İki hesap aynı dosyayı aynı anda yükler → tek `BelgeIcerik`, tek iş, iki `BelgeYukleme`; ikinci hesabın yanıtı birincininkiyle aynı alanlara sahip. (Görev 8)
3. İşçi iş ortasında ölür → mesaj "isleniyor"da kalmaz: 10 dakikadan eski "isleniyor" mesajlar temizlik işinde "hata" + hak iadesi. (Görev 10)
4. Belgesi "isleniyor"/"hata" olan sohbete soru → 409 `belge_hazir_degil`, hak düşmez. (Görev 9)
5. Boş/yalnız boşluk soru → 422; 500+ karakter → 500'e kesilir; iş çalışırken hesap silinirse iş sessizce biter (çökmez). (Görev 7)

---

### Görev 1: Kullanım sayacı (`kullanim.py`) ve çekirdek bağlantıları

**Files:**
- Create: `kullanim.py`, `testler/__init__.py`, `testler/test_kullanim.py`, `pytest.ini` (kök; `testpaths = testler`), `gelistirme_gereksinimleri.txt` (`pytest`)
- Modify: `ajan.py:577` ve `ajan.py:649` (her `responses.create` sonrası), `rag.py:516` (`_json_iste`), `mevzuat.py:83-85` (`_vektor`)

**Interfaces:**
- Produces:
  - `@dataclass Cagri: ad: str; model: str; girdi_token: int | None; onbellek_token: int | None; cikti_token: int | None`
  - `kullanim.sayac() -> ContextManager[list[Cagri]]` (contextvars; iç içe çağrıda iç blok kendi listesini alır, dış listeye de eklenir)
  - `kullanim.kaydet(ad: str, model: str, usage) -> None` — `usage` Responses (`input_tokens`, `output_tokens`, `input_tokens_details.cached_tokens`) ya da Embeddings (`prompt_tokens`) biçiminde; `None` usage → token alanları `None`. Blok dışında hiçbir şey yapmaz.
  - `kullanim.embedding_al(metinler: list[str], ad: str = "embedding") -> list[list[float]]` — `openai.OpenAI().embeddings.create(model=os.getenv("EMBED_MODEL"), input=metinler)`, 100'lük gruplar, her grup `kaydet` edilir.

- [ ] **Adım 1: Başarısız testleri yaz** (`testler/test_kullanim.py`)
```python
def test_blok_disinda_sessiz():
    kullanim.kaydet("x", "m", SimpleNamespace(input_tokens=5, output_tokens=2, input_tokens_details=None))  # hata yok
def test_responses_usage():
    with kullanim.sayac() as c:
        kullanim.kaydet("kart", "gpt-6.1-terra", SimpleNamespace(input_tokens=1000, output_tokens=50,
                        input_tokens_details=SimpleNamespace(cached_tokens=800)))
    assert c == [Cagri("kart", "gpt-6.1-terra", 1000, 800, 50)]
def test_embedding_usage():
    with kullanim.sayac() as c:
        kullanim.kaydet("embedding", "text-embedding-3-small", SimpleNamespace(prompt_tokens=42))
    assert c[0].girdi_token == 42 and c[0].cikti_token is None
def test_ic_ice():   # iç bloktaki çağrı dış listede de görünür
def test_rag_json_iste_sayilir(monkeypatch):   # rag.client.responses.create sahte -> output_text='{}', usage dolu
    with kullanim.sayac() as c: rag._json_iste("t", "g", {}, "deneme")
    assert len(c) == 1 and c[0].ad == "deneme"
def test_mevzuat_vektor_sayilir(monkeypatch):  # mevzuat._openai sahte; c[0].ad == "mevzuat_vektor"
def test_ajan_sor_sayilir(monkeypatch):        # ajan.client.responses.create sahte, araç çağrısız düz cevap; len(c) >= 1
def test_embedding_al_gruplar(monkeypatch):    # 250 metin -> 3 istek, 3 Cagri, 250 vektör
```
- [ ] **Adım 2:** `.venv/Scripts/python.exe -m pip install pytest` ; `.venv/Scripts/python.exe -m pytest testler/test_kullanim.py -q` → FAIL (modül yok).
- [ ] **Adım 3:** `kullanim.py`'yi yaz; dört çağrı yerine `kullanim.kaydet(...)` ekle (ajan: ad `"ajan"`, rag: `ad` parametresi, mevzuat: `"mevzuat_vektor"`). GELISTIRICI=1 çıktısı aynen kalır.
- [ ] **Adım 4:** testler PASS; ardından çekirdek gerileme: `kural_testi_yerel.py`, `mevzuat_testi_yerel.py`, `firma_testi.py` geçer.
- [ ] **Adım 5:** Commit: `git add kullanim.py testler pytest.ini gelistirme_gereksinimleri.txt ajan.py rag.py mevzuat.py && git commit -m "Çekirdek: kullanım sayacı (kullanim.py)"`

### Görev 2: Belgenin saklanabilir hâli (`rag.py`)

**Files:**
- Modify: `rag.py` (`belge_hazirla`, yeni fonksiyonlar)
- Test: `testler/test_belge_kaydi.py`

**Interfaces:**
- Produces:
  - `rag.belge_hazirla(yol, ad="belge", vektor=True)` — `vektor=False` iken Chroma kurulmaz (`db=None`), başka her şey aynı. Streamlit varsayılanla (True) aynı davranır.
  - `rag.parca_metinleri(belge) -> list[str]` — `[b["metin"][:6000] for b in belge["bolumler"]]` (Chroma ile pgvector aynı metni kullanır; `belge_hazirla` da bunu kullanır).
  - `rag.belge_kaydi(belge) -> dict` — JSON'a dökülebilir; anahtarlar: `ad, metin, duz, bolumler (kokler'siz), tam, kart, istenen`.
  - `rag.belge_yukle(kayit: dict, vektor_arama=None) -> dict` — `kokler` yeniden hesaplanır, `db = vektor_arama`. `vektor_arama` protokolü: `.similarity_search(soru: str, k: int) -> list[obj]`, `obj.metadata["sira"]: int`.

- [ ] **Adım 1: Başarısız test yaz** — `belgeler/sartnameler/s01_*` … `s10_*` her biri için (`vektor=False`):
```python
kayit = rag.belge_kaydi(b); json.dumps(kayit)            # hata yok
b2 = rag.belge_yukle(json.loads(json.dumps(kayit)), vektor_arama=SahteArama([0, 2]))
assert [x["etiket"] for x in b2["bolumler"]] == [x["etiket"] for x in b["bolumler"]]
assert b2["istenen"] == b["istenen"]
assert rag.is_deneyim_durumu(b2) == rag.is_deneyim_durumu(b)
for soru in ("iş deneyim belgesi", "geçici teminat", "teklif geçerlilik süresi"):
    assert rag._anahtar_kelimeyle_bul(b2, soru, 6) == rag._anahtar_kelimeyle_bul(b, soru, 6)
```
  Büyük belge (`tam=False`) yoksa testte `rag.TAM_SINIR`'ı monkeypatch ile 10_000'e düşürüp `_baglam` çıktısının `SahteArama` ile her iki belgede aynı olduğunu da doğrula. Ayrıca: `belge_hazirla(vektor=False)` OpenAI'ye istek atmaz (`rag._embedding` patlayan sahteyle değiştirilir).
- [ ] **Adım 2:** `.venv/Scripts/python.exe -m pytest testler/test_belge_kaydi.py -q` → FAIL.
- [ ] **Adım 3:** Fonksiyonları yaz.
- [ ] **Adım 4:** PASS + `toplu_kontrol.py | grep "İş deneyim belgesi:"` çıktısı değişmedi (CLAUDE.md'deki beklenen listeyle aynı).
- [ ] **Adım 5:** Commit: `Çekirdek: belge kaydı/yükleme (API için saklanabilir belge)`

### Görev 3: Django iskeleti ve özel kullanıcı modeli

**Files:**
- Create: `sunucu/manage.py` (başta `os.chdir(PROJE_KOKU)` + `sys.path.insert(0, PROJE_KOKU)`), `sunucu/ayarlar/{__init__,taban,gelistirme,uretim,test}.py`, `sunucu/ayarlar/urls.py`, `sunucu/ayarlar/wsgi.py`, `sunucu/hesaplar/{models,admin,apps}.py`, `sunucu/requirements.txt` (sabit sürümler), `sunucu/pytest.ini` (`DJANGO_SETTINGS_MODULE = ayarlar.test`), `sunucu/testler/test_kullanici.py`, `sunucu/ortak/models.py` (`TabanModel`: `id` UUID, `olusturma`, `guncelleme`)
- Modify: `.gitignore` (`sunucu/medya/`, `sunucu/statik/`)

**Interfaces:**
- Produces: `hesaplar.Kullanici(AbstractBaseUser, PermissionsMixin)`: `email` (benzersiz, kaydederken küçük harf), `ad`, `firma_adi` (boş olabilir), `is_active`, `is_staff`, `date_joined`; `USERNAME_FIELD="email"`; `AUTH_USER_MODEL="hesaplar.Kullanici"`. `ortak.TabanModel` (abstract). Ayarlar `.env`'den: `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `API_VERITABANI_URL`. `PASSWORD_HASHERS` ilk sırada Argon2.

- [ ] **Adım 1:** `sunucu/requirements.txt` yaz ve kur: `.venv/Scripts/python.exe -m pip install -r sunucu/requirements.txt`.
- [ ] **Adım 2: Başarısız testler:** `test_email_kucuk_harf` (`"Ali@X.com"` → `"ali@x.com"`), `test_email_benzersiz` (büyük/küçük farklı ikinci kayıt `IntegrityError`), `test_sifre_argon2` (`u.password.startswith("argon2")`), `test_superuser`.
- [ ] **Adım 3:** `cd sunucu && ../.venv/Scripts/python.exe -m pytest -q` → FAIL.
- [ ] **Adım 4:** Modeli, ayarları yaz; `makemigrations hesaplar` (İLK migration bu olmalı).
- [ ] **Adım 5:** PASS; `../.venv/Scripts/python.exe manage.py check` temiz.
- [ ] **Adım 6:** Commit: `API: Django iskeleti ve kullanıcı modeli`

### Görev 4: Kimlik (allauth headless) + `/api/v1/ben`

**Files:**
- Create: `sunucu/api.py` (Ninja `NinjaAPI(urls_namespace="api", version="1")`, ortak hata işleyici), `sunucu/ortak/yetki.py`, `sunucu/hesaplar/api.py`, `sunucu/testler/test_kimlik.py`
- Modify: `sunucu/ayarlar/taban.py`, `sunucu/ayarlar/urls.py` (`/api/v1/` → ninja, `/_allauth/` → `allauth.headless.urls`)

**Interfaces:**
- Produces:
  - `ortak.yetki.oturum` — Ninja auth nesnesi; `X-Session-Token` başlığını allauth headless oturum tokenıyla doğrular (`allauth.headless.contrib.ninja.security.x_session_token_auth` varsa onu kullan; yoksa aynı işi yapan `APIKeyHeader` alt sınıfı). Uç noktalarda `request.auth` = `Kullanici`.
  - `ortak.yetki.hata(kod: str, mesaj: str, durum: int) -> HttpResponse` (Global Constraints biçimi).
  - `GET /api/v1/ben` → `{id, email, ad, firma_adi}`; `PATCH /api/v1/ben` {ad?, firma_adi?}; `DELETE /api/v1/ben` → 204 (kullanıcıyı siler; sonraki görevler `on_delete` ile kendi verilerini bağlar; Kullanim satırlarında `SET_NULL`).
- allauth ayarları: `HEADLESS_ONLY=True`, `HEADLESS_CLIENTS=("app",)`, `ACCOUNT_LOGIN_METHODS={"email"}`, `ACCOUNT_SIGNUP_FIELDS=["email*","password1*"]`, `ACCOUNT_EMAIL_VERIFICATION="mandatory"`, `ACCOUNT_EMAIL_VERIFICATION_BY_CODE_ENABLED=True`, `ACCOUNT_PASSWORD_RESET_BY_CODE_ENABLED=True`, `ACCOUNT_UNIQUE_EMAIL=True`, `ACCOUNT_USER_MODEL_USERNAME_FIELD=None`, `ACCOUNT_RATE_LIMITS` varsayılanı açık. E-posta: geliştirme/test konsol/locmem, üretim SMTP (`.env`).

- [ ] **Adım 1: Başarısız testler** (`django.test.Client`, allauth app uçları `/_allauth/app/v1/...`):
  `test_kayit_kod_dogrulama_giris` (kayıt → `mail.outbox`'tan 6 haneli kod → doğrula → giriş → yanıttan `session_token` → `GET /api/v1/ben` 200, email doğru); `test_tokensiz_401`; `test_dogrulanmamis_giris_engellenir`; `test_sifre_sifirlama_kodla` (kod → yeni şifreyle giriş olur, eskiyle olmaz; eski token geçersiz); `test_cikis_tokeni_gecersiz_kilar`; `test_ben_patch`; `test_ben_delete_204_ve_tekrar_giris_yok`.
- [ ] **Adım 2:** FAIL. **Adım 3:** Uygula. **Adım 4:** PASS + `manage.py check`.
- [ ] **Adım 5:** Commit: `API: allauth headless kimlik (kodla doğrulama/sıfırlama) ve /ben`

### Görev 5: Kullanım ve kota modelleri

**Files:**
- Create: `sunucu/kullanim/{models,servis,admin,apps}.py`, `sunucu/testler/test_kullanim_servis.py`

**Interfaces:**
- Consumes: `kullanim.Cagri` (Görev 1).
- Produces (models, spec §5.3): `ModelFiyati(model, giris_usd_1m, cikis_usd_1m, onbellek_okuma_usd_1m|None, gecerli_bas)`, `Kullanim(kullanici|None SET_NULL, mesaj|None SET_NULL, icerik|None SET_NULL, is_ ∈ {soru,kart,embedding,diger}, ad, model, girdi_token|None, onbellek_token|None, cikti_token|None, maliyet_usd Decimal(12,6)|None, zaman)`, `Kota(kullanici OneToOne CASCADE, aylik_soru, aylik_belge, aylik_maliyet_usd|None)`. (`mesaj`/`icerik` FK'leri Görev 6/8 eklenince migration ile bağlanır; bu görevde alan yok, o görevler ekler.)
  - `servis.maliyet(cagri: Cagri, zaman) -> Decimal | None` — o tarihte geçerli fiyat; token `None` ya da fiyat yoksa `None`. Önbellekli: `(girdi−onbellek)×giris + onbellek×onbellek_fiyati + cikti×cikis` / 1e6; `onbellek_okuma_usd_1m` boşsa önbellekli token giriş fiyatıyla.
  - `servis.yaz(cagrilar: list[Cagri], kullanici, is_: str, mesaj=None, icerik=None) -> None`
  - `servis.eksik_fiyatlar(modeller: list[str]) -> list[str]`
  - `servis.sinirlar(kullanici) -> tuple[int, int, Decimal | None]` (Kota yoksa ayar `VARSAYILAN_KOTA = (300, 30, None)`)
  - `servis.ay_araligi(zaman) -> tuple[datetime, datetime]` (İstanbul takvim ayı)
- [ ] **Adım 1: Başarısız testler:** `test_maliyet_onbellekli` (1000 girdi/800 önbellek/50 çıktı, fiyat 1/5/0.05 → `0.000490`), `test_maliyet_fiyatsiz_none`, `test_maliyet_token_yok_none`, `test_eski_fiyat_tarihe_gore`, `test_varsayilan_kota`, `test_ay_araligi_istanbul` (31 Aralık 23:30 İstanbul → Aralık), `test_eksik_fiyatlar`.
- [ ] **Adım 2-4:** FAIL → uygula → PASS. **Adım 5:** Commit: `API: kullanım/kota modelleri ve maliyet hesabı`

### Görev 6: Sohbet ve mesaj modelleri + sohbet uçları

**Files:**
- Create: `sunucu/sohbet/{models,api,admin,apps}.py`, `sunucu/testler/test_sohbet.py`
- Modify: `sunucu/kullanim/models.py` (`Kullanim.mesaj` FK)

**Interfaces:**
- Produces: `Sohbet(kullanici CASCADE, baslik, belge→BelgeYukleme|None [Görev 8 ekler], silindi: datetime|None)`, `Mesaj(sohbet CASCADE, rol ∈ {user, assistant}, metin, durum ∈ {bekliyor, isleniyor, tamam, hata}, veri JSON={}, iz JSON={}, hata_kodu, sure_ms|None, hak_iade: bool=False)`. Varsayılan yönetici `silindi=None` olanları döndürür.
  - `GET /api/v1/sohbetler?sayfa=` (yeni önce, sayfa 20), `POST /api/v1/sohbetler` {baslik?}, `GET/PATCH/DELETE /api/v1/sohbetler/{id}` (DELETE = yumuşak silme), `GET /api/v1/sohbetler/{id}/mesajlar?sonra=<mesaj_id>` (eskiden yeniye, 50), `GET /api/v1/mesajlar/{id}`.
  - Mesaj yanıt şeması: `{id, rol, metin, durum, veri, hata_kodu, olusturma}` (`iz` yanıtta YOK; sadece panel).
- [ ] **Adım 1: Başarısız testler:** CRUD akışı; `test_baska_hesap_404` — B kullanıcısı A'nın sohbeti için GET/PATCH/DELETE/mesajlar ve A'nın mesajı için `GET /mesajlar/{id}` → hepsi 404 (tek tek); `test_silinen_listede_yok`; `test_hesap_silinince_sohbetler_gider`; `test_iz_yanitta_yok`.
- [ ] **Adım 2-4.** **Adım 5:** Commit: `API: sohbet ve mesaj`

### Görev 7: İş kuyruğu + soru akışı + kota

**Files:**
- Create: `sunucu/isler.py`, `sunucu/sohbet/kopru.py`, `sunucu/testler/test_soru_akisi.py`
- Modify: `sunucu/sohbet/api.py`, `sunucu/ayarlar/taban.py` (procrastinate uygulaması, kuyruklar `soru`, `belge`, `zamanli`)

**Interfaces:**
- Consumes: `kullanim.sayac` (G1), `servis.yaz/sinirlar/ay_araligi` (G5), `Mesaj/Sohbet` (G6).
- Produces:
  - `kopru.gecmis(sohbet, haric_mesaj) -> list[dict]` — son 6 TAMAM mesaj, `{"role": rol, "content": metin + veri.get("not","")}` (app.py:206 ile aynı).
  - `kopru.soru_isle(mesaj_id: UUID) -> None` — asistan mesajını işler: kayıt yoksa ya da durumu `tamam/hata` ise çıkar (idempotent, hesap silinmişse sessiz); `isleniyor` yap; `with kullanim.sayac() as c: sonuc = ajan.sor(soru, gecmis, belge)` (belge: G9'a kadar `None`); `sonuc["not"] = ajan.gecmis_notu(sonuc)`; `veri=sonuc`, `iz = {"araclar", "model": os.getenv("MODEL"), "cekirdek": git kısa commit (süreç başında bir kez), "son_bulten": araclar.kapsam()["son_bulten"], "belge_sha256"}`; `servis.yaz(c, kullanici, "soru", mesaj)`; `durum="tamam"`. `sonuc` içinde `hata` varsa `durum="hata"`, `hata_kodu`, `hak_iade=True`.
  - `kopru.secim_isle(mesaj_id, anahtar)` — aynısı, `ajan.firma_dogrudan(anahtar)` ile.
  - Procrastinate görevleri: `soru_isi(mesaj_id)` (kuyruk `soru`, `retry=2` yalnız bağlantı hatası türlerinde), `secim_isi(mesaj_id, anahtar)`.
  - `POST /api/v1/sohbetler/{id}/mesajlar` {metin} → 202 `{kullanici_mesaji, asistan_mesaji}`; `POST /api/v1/sohbetler/{id}/secim` {anahtar, ad} → 202 (kullanıcı mesajı metni `"{ad} profili"`, app.py:197 gibi); `GET /api/v1/kullanim?ay=YYYY-MM` → `{soru_kullanilan, soru_sinir, belge_kullanilan, belge_sinir}`.
  - Soru sayımı: ay içindeki `rol=user` mesajlar, eşi `hak_iade=True` olanlar hariç. Maliyet sınırı (`aylik_maliyet_usd`
    doluysa): ay içindeki `Kullanim.maliyet_usd` toplamı (None = 0) sınıra ulaştıysa 429 `kota_doldu` (test:
    `test_maliyet_siniri_429`).
  - POST sırası (tek transaction): `Kullanici` satırını `select_for_update` → boş metin 422 → kota 429 `kota_doldu` → sohbette bekliyor/isleniyor asistan mesajı varsa 409 `mesaj_bekliyor` → metni `[:500]` kes → iki mesajı yaz → `transaction.on_commit(lambda: soru_isi.defer(...))`. İlk mesajda sohbet başlığı boşsa ilk 60 karakter.
- [ ] **Adım 1: Başarısız testler** (`ajan.sor`, `ajan.firma_dogrudan` sahte; procrastinate test bağlantısı `InMemoryConnector`, işler testte elle çalıştırılır):
  `test_soru_202_sonra_tamam` (veri = sahte sonuç + `not`); `test_gecmis_app_ile_ayni` (8 tamam mesajdan son 6, not ekli); `test_kota_doldu_429_is_yok`; `test_hata_hak_iade` (sahte `sor` `{"cevap": "...", "hata": "kota"}` döner → 300 hak yine 300); `test_bekleyen_mesaj_409`; `test_esz_kota_siniri` (299 kullanılmış, iki iş parçacığından eşzamanlı POST → tam biri 202; `TransactionTestCase`); `test_bos_soru_422`, `test_500_karakter_kesilir`; `test_idempotent` (aynı iş iki kez → `ajan.sor` bir kez çağrılır); `test_hesap_silinince_is_sessiz`; `test_kullanim_yazilir` (sahte `sor` içinde `kullanim.kaydet` çağrısı → `Kullanim` satırı `is_="soru"`, mesaja bağlı); `test_secim_modelsiz`; `test_baska_hesap_sohbetine_post_404`.
- [ ] **Adım 2-4.** Ayrıca: `../.venv/Scripts/python.exe manage.py procrastinate schema --apply` geliştirme DB'sinde çalışır.
- [ ] **Adım 5:** Commit: `API: iş kuyruğu, soru akışı ve kota`

### Görev 8: Şartname yükleme + ortak içerik

**Files:**
- Create: `sunucu/belgeler/{models,api,admin,apps,isleme}.py`, `sunucu/testler/test_belgeler.py`
- Modify: `sunucu/kullanim/models.py` (`Kullanim.icerik` FK), `sunucu/isler.py` (`belge_isi`)

**Interfaces:**
- Consumes: `rag.belge_hazirla(vektor=False)`, `rag.belge_kaydi`, `rag.parca_metinleri` (G2), `kullanim.embedding_al` (G1), `servis.yaz` (G5).
- Produces:
  - Modeller (spec §5.3): `BelgeIcerik(sha256 unique, dosya FileField [MEDIA altında `icerik/<sha256><uzanti>`], boyut, sayfa|None, uzanti ∈ {.pdf,.docx}, durum ∈ {isleniyor, hazir, hata}, hata_mesaji, kayit JSON [= rag.belge_kaydi çıktısı], kart_hatasi, tam bool)`, `BelgeParca(icerik CASCADE, sira, metin, embedding VectorField(1536)|None)` (HNSW cosine indeks), `BelgeYukleme(kullanici CASCADE, icerik PROTECT, ad, silindi|None)` + `(kullanici, icerik)` benzersiz. Migration'da `VectorExtension()`.
  - `isleme.dosya_dogrula(icerik_bayt: bytes, ad: str) -> tuple[uzanti, sayfa|None]` — uzantı .pdf/.docx; imza `%PDF` ya da zip (`PK\x03\x04`); >10 MB, >150 sayfa, şifreli/bozuk PDF → `DosyaGecersiz(mesaj)`.
  - `isleme.yukle(kullanici, bayt, ad) -> tuple[BelgeYukleme, yeni_is: bool]` — sha256; `BelgeIcerik.objects.select_for_update().get_or_create(sha256=…)` tek transaction; yeni ya da `hata` durumundaysa `durum=isleniyor` + iş (on_commit); `BelgeYukleme` get_or_create (silinmişse `silindi=None`).
  - `isleme.belge_isle(icerik_id)` — idempotent; geçici dosyaya yazıp `rag.belge_hazirla(yol, ad, vektor=False)`; `None` → `hata` ("Belgede okunabilir metin yok (taranmış olabilir)."); `tam=False` ise `BelgeParca` + `embedding_al(parca_metinleri)`; `with sayac(): ajan.kart_hazirla(belge)` → `kart_hatasi`; `kayit = rag.belge_kaydi(belge)`; maliyet ilk yükleyene (`BelgeYukleme` en eski) `servis.yaz(..., "kart"/"embedding", icerik=…)`; `hazir`. Başarılı kart varsa ve `kart_hatasi` boşsa yeniden kart üretmez.
  - Belge kotası: ay içinde oluşturulan `BelgeYukleme` sayısı; aşılırsa 429 `kota_doldu`. Aynı hesabın aynı dosyası tekrar → kota düşmez, 200 + mevcut kayıt.
  - `POST /api/v1/belgeler` (multipart `dosya`) → 202 (yeni) / 200 (zaten var); `GET /api/v1/belgeler`, `GET/DELETE /api/v1/belgeler/{id}`. Yanıt şeması iki hesap için AYNI alanlar: `{id, ad, durum, hata_mesaji, kart, kart_hatasi, istenen, olusturma}` (sha256, ilk yükleyen, yükleme sayısı YOK).
- [ ] **Adım 1: Başarısız testler** (`rag.belge_hazirla` gerçek, örnek dosyalar `belgeler/sartnameler/`; `ajan.kart_hazirla` ve `kullanim.embedding_al` sahte ve çağrı sayan):
  `test_yukle_isle_hazir`; `test_iki_hesap_tek_isleme` (A ve B aynı dosya → kart sahtesi 1 kez çağrıldı, iki `BelgeYukleme`, B'nin yanıt anahtarları A'nınkiyle aynı, `Kullanim` sadece A'da); `test_esz_ayni_dosya_tek_is` (`TransactionTestCase`, iki iş parçacığı); `test_ayni_hesap_tekrar_kota_dusmez`; `test_belge_kotasi`; `test_imza_yanlis_422` (`.pdf` uzantılı düz metin); `test_10mb_ustu_422`; `test_tarali_pdf_hata` (`rag.belge_hazirla` → None sahte); `test_hata_sonrasi_yeniden_dener`; `test_kucuk_belgede_embedding_yok` (`tam=True` → `embedding_al` çağrılmadı); `test_buyuk_belgede_parcalar` (`rag.TAM_SINIR` düşürülür → parça sayısı = bölüm sayısı); `test_baska_hesabin_belgesi_404`.
- [ ] **Adım 2-4.** **Adım 5:** Commit: `API: şartname yükleme, ortak içerik önbelleği`

### Görev 9: Sohbete belge bağlama ve pgvector araması

**Files:**
- Create: `sunucu/belgeler/arama.py`, `sunucu/testler/test_belge_sohbet.py`
- Modify: `sunucu/sohbet/models.py` (`Sohbet.belge` FK → `BelgeYukleme` SET_NULL), `sunucu/sohbet/api.py` (PATCH `belge`), `sunucu/sohbet/kopru.py`

**Interfaces:**
- Consumes: `rag.belge_yukle` (G2), `BelgeIcerik/BelgeParca/BelgeYukleme` (G8).
- Produces:
  - `arama.PgArama(icerik_id)` — `similarity_search(soru, k)`: `kullanim.embedding_al([soru], "belge_soru_vektor")[0]` ile kosinüs en yakın k parça; dönen nesneler `SimpleNamespace(metadata={"sira": parca.sira})`.
  - `kopru.belge_getir(sohbet) -> dict | None` — süreç içi LRU (en çok 8 içerik, anahtar `icerik.id`): `rag.belge_yukle(icerik.kayit, PgArama(icerik.id) if not icerik.tam else None)`.
  - PATCH `belge` yalnız kullanıcının kendi `BelgeYukleme` kimliğini kabul eder (yoksa 404). POST mesaj: sohbetin belgesinin içeriği `hazir` değilse 409 `belge_hazir_degil` (hak düşmez).
- [ ] **Adım 1: Başarısız testler:** `test_baska_hesabin_belgesi_baglanamaz_404`; `test_hazir_olmayan_belge_409`; `test_sor_belgeyle_cagrilir` (sahte `ajan.sor` aldığı `belge["ad"]` ve `bolumler` sayısını kontrol eder); `test_pgarama_en_yakin` (3 parçaya elle vektör yaz, sahte `embedding_al` → beklenen sıra); `test_iz_belge_sha256`.
- [ ] **Adım 2-4.** **Adım 5:** Commit: `API: sohbet-belge bağlantısı ve pgvector araması`

### Görev 10: Bildirim modelleri, yönetim paneli, temizlik işleri

**Files:**
- Create: `sunucu/bildirim/{models,admin,apps}.py`, `sunucu/testler/test_temizlik.py`
- Modify: `sunucu/isler.py`, her uygulamanın `admin.py`

**Interfaces:**
- Produces: `Takip`, `Olay` (`anahtar` benzersiz), `Bildirim` (`(kullanici, olay, kanal)` benzersiz) — alanlar spec §5.3; hepsi kullanıcıya CASCADE (Olay hariç).
  - Periyodik işler (`zamanli` kuyruğu, procrastinate `periodic`): `takili_mesajlar` (her 5 dk: 10 dk'dan eski `isleniyor`/`bekliyor` asistan mesajı → `hata`, `hata_kodu="zaman_asimi"`, `hak_iade=True`, sade mesaj "Cevap üretilemedi, lütfen tekrar sorun."), `kalici_temizlik` (her gün 03:00: 30 günden eski `silindi` sohbet ve `BelgeYukleme` gerçekten silinir; hiç `BelgeYukleme`'si kalmamış ve 30 günü geçmiş `BelgeIcerik` dosyasıyla silinir).
  - Admin: Kullanici, Kota, ModelFiyati, Kullanim (liste + ay/kullanıcı süzgeci, toplam maliyet, `girdi_token` boş sayısı), Sohbet (meta; `Mesaj.metin` sadece `sohbet.metin_gor` izniyle), BelgeIcerik (durum), Takip, Olay.
  - İşçi açılış kontrolü: `servis.eksik_fiyatlar([MODEL, SARTNAME_MODEL, EMBED_MODEL])` boş değilse işçi hata yazıp çıkar (yönetim komutu `isci_kontrol`, compose'da işçiden önce çalışır).
- [ ] **Adım 1: Başarısız testler:** `test_takili_mesaj_hata_ve_iade`; `test_yeni_isleniyor_dokunulmaz`; `test_kalici_temizlik_30_gun`; `test_paylasilan_icerik_silinmez` (A sildi, B hâlâ kullanıyor); `test_olay_anahtar_benzersiz`; `test_bildirim_tekil`; `test_eksik_fiyat_isci_durur`; `test_admin_sayfalari_acilir` (superuser ile her admin listesi 200).
- [ ] **Adım 2-4.** **Adım 5:** Commit: `API: bildirim modelleri, yönetim paneli, temizlik işleri`

### Görev 11: Üretim ayarları, Docker, yedek

**Files:**
- Create: `docker/Dockerfile` (python:3.13-slim, WORKDIR = proje kökü kopyası), `docker/compose.yml` (`db` pgvector/pgvector:pg18 + birim, `web` gunicorn `ayarlar.wsgi`, `isci` `manage.py isci_kontrol && manage.py procrastinate worker`), `docker/yedek.sh` (`pg_dump -Fc` günlük, 14 gün sakla), `docker/README.md` (kurulum: .env alanları, `migrate`, `procrastinate schema --apply`, mevzuat tablolarının `pg_dump`/`pg_restore` ile taşınması, `ihaleler.db` salt okunur bağlama), `sunucu/testler/test_uretim.py`
- Modify: `sunucu/ayarlar/uretim.py` (HTTPS yönlendirme, HSTS, güvenli çerezler, `CORS_ALLOWED_ORIGINS` .env'den — `django-cors-headers`), `sunucu/ayarlar/taban.py` (loglama: istek kimliği + kullanıcı id; istek gövdesi loglanmaz), Ninja hız sınırı (soru POST ve belge POST: kullanıcı başına dakikada 10)
- Modify: `CLAUDE.md` (Dosyalar + Testler bölümüne API komutları; Durum)

- [ ] **Adım 1: Başarısız test:** `test_check_deploy_temiz` (`call_command("check", "--deploy", "--fail-level", "WARNING")` üretim ayarlarıyla, sahte gizli anahtar ortamıyla); `test_hiz_siniri_429`; `test_log_soru_metni_icermez` (caplog'da soru metni yok).
- [ ] **Adım 2-4.** Ayrıca yerelde: `docker compose -f docker/compose.yml build` başarılı.
- [ ] **Adım 5:** Commit: `API: üretim ayarları, Docker, yedek betiği`

### Görev 12: Bağımsız doğrulama (proje kuralı)

- [ ] **Adım 1:** Tüm testler: `.venv/Scripts/python.exe -m pytest testler -q`, `cd sunucu && ../.venv/Scripts/python.exe -m pytest -q`, `kural_testi_yerel.py`, `mevzuat_testi_yerel.py`, `firma_testi.py`, `toplu_kontrol.py`.
- [ ] **Adım 2:** İki arka plan alt ajanı (opus): (a) zorlayıcı test — hesap izolasyonu (her uç nokta, UUID tahmini), eşzamanlılık, bozuk/kötü niyetli dosya (zip bombası, şifreli PDF, sahte uzantı), kota sınırları ve ay dönümü, token iptali, büyük/Türkçe/boş girdiler; OpenAI'ye istek YASAK, sahteler zorunlu; (b) kod inceleme — `git diff ab43abb..HEAD`.
- [ ] **Adım 3:** Bulguları önce kendin doğrula, gerçek olanı önce başarısız teste dök, düzelt, tüm testleri ve ajan betiklerini yeniden koş.
- [ ] **Adım 4:** Erdem'e sor: gerçek modelle uçtan uca deneme (1 şartname yükleme + 2 soru, ~$0,05). Onay gelirse koş, `Kullanim` maliyetini simülasyon tahminleriyle karşılaştır.
- [ ] **Adım 5:** CLAUDE.md "Durum" güncelle; commit. Push öncesi CLAUDE.md kuralı (Terra şartname testi ~$0,3) Erdem'e sorulur.
