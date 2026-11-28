"""Hangi OpenAI modellerine erişimimiz var? Her modele çok kısa bir istek atar, sonucu ya da hata mesajını yazar.
Kullanım: python model_kontrol.py"""
from dotenv import load_dotenv                                      # .env'deki API anahtarını okumak için
from openai import OpenAI                                           # OpenAI istemcisi

load_dotenv()
client = OpenAI()
MODELLER = ["gpt-5.4-nano", "gpt-6-luna", "gpt-5.6-luna", "gpt-6.1-terra", "gpt-5.4-mini"]   # denenecek modeller

for model in MODELLER:
    try:
        yanit = client.responses.create(model=model, input="Sadece 'tamam' yaz.", max_output_tokens=200)
        print(f"[ OK ] {model}: {yanit.output_text.strip()[:40]!r}")   # erişim var
    except Exception as hata:                                       # 403, 404 vb.: mesajın kendisi sebebi söyler
        print(f"[HATA] {model}: {type(hata).__name__}: {str(hata)[:200]}")