"""Üretim hazırlığı: güvenlik kontrolü (check --deploy), hız sınırı, loglarda soru metni yok, istek kimliği."""
import logging
import os
import subprocess
import sys

import pytest
from procrastinate.contrib.django import app as kuyruk
from procrastinate.testing import InMemoryConnector

from testler.yardimci import api, kayit_ol

pytestmark = pytest.mark.django_db
SUNUCU = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_check_deploy_temiz():
    ortam = {**os.environ, "DJANGO_SETTINGS_MODULE": "ayarlar.uretim", "PYTHONIOENCODING": "utf-8",
             "DJANGO_SECRET_KEY": "u" * 30 + "R4nd0m-Uz4n-G1zl1-An4htar-%$#@!" + "x" * 20,
             "DJANGO_ALLOWED_HOSTS": "api.ornek.com", "CORS_IZINLI": "https://ornek.com"}
    r = subprocess.run([sys.executable, os.path.join(SUNUCU, "manage.py"), "check", "--deploy", "--fail-level", "WARNING"],
                       capture_output=True, text=True, env=ortam, encoding="utf-8")
    assert r.returncode == 0, r.stdout + r.stderr


def test_hiz_siniri_429(client, monkeypatch):
    import ajan
    monkeypatch.setattr(ajan, "sor", lambda *x, **k: {"cevap": "x", "araclar": [], "tablolar": {}, "kaynaklar": []})
    token = kayit_ol(client, "a@x.com")
    with kuyruk.replace_connector(InMemoryConnector()):
        durumlar = []
        for _ in range(11):                                           # her istek yeni sohbette (409 olmasın)
            sid = api(client, "post", "/sohbetler", token).json()["id"]
            durumlar.append(api(client, "post", f"/sohbetler/{sid}/mesajlar", token, metin="soru").status_code)
    assert durumlar[:10] == [202] * 10 and durumlar[10] == 429
    r = api(client, "post", f"/sohbetler/{sid}/mesajlar", token, metin="soru")
    assert r.json()["kod"] == "cok_istek"


def test_log_soru_metni_icermez(client, caplog):
    token = kayit_ol(client, "a@x.com")
    sid = api(client, "post", "/sohbetler", token).json()["id"]
    with caplog.at_level(logging.DEBUG), kuyruk.replace_connector(InMemoryConnector()):
        api(client, "post", f"/sohbetler/{sid}/mesajlar", token, metin="GİZLİSORU123 ihalesi")
    tum = "\n".join(r.getMessage() for r in caplog.records)
    assert "GİZLİSORU123" not in tum and token not in tum
    assert any("POST" in r.getMessage() and "/mesajlar" in r.getMessage() for r in caplog.records)   # istek logu var


def test_istek_kimligi_basligi(client):
    r = client.get("/api/v1/ben")
    assert len(r.headers["X-Istek-Kimligi"]) == 32


def test_log_satiri_bir_kez_basilir():
    """Kendi kaydedicilerimiz hem kendi hem kök çıktıya yazarsa her satır iki kez görünür."""
    for ad in ("istek", "sohbet", "belgeler"):
        kaydedici = logging.getLogger(ad)
        assert not (kaydedici.handlers and kaydedici.propagate), ad
