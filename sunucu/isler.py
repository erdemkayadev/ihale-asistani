"""İş kuyruğu görevleri (procrastinate). İnce sarmalayıcı: asıl iş sohbet/kopru.py'de (testte doğrudan çağrılır)."""
from procrastinate.contrib.django import app                          # Django'ya bağlı kuyruk uygulaması


@app.task(queue="soru", name="soru_isi")
def soru_isi(mesaj_id: str):
    """Kullanıcı sorusunu cevaplar (model çağrısı burada, web sürecinde değil)."""
    from sohbet import kopru
    kopru.soru_isle(mesaj_id)


@app.task(queue="soru", name="secim_isi")
def secim_isi(mesaj_id: str, anahtar: str):
    """Firma adayı düğmesi: profil modelsiz hazırlanır."""
    from sohbet import kopru
    kopru.secim_isle(mesaj_id, anahtar)
