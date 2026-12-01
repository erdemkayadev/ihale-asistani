# İhale Asistanı API imajı. Çalışma klasörü PROJE KÖKÜ (çekirdek ihaleler.db ve .env'i kökte arar).
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONIOENCODING=utf-8 \
    DJANGO_SETTINGS_MODULE=ayarlar.uretim
WORKDIR /uygulama

COPY requirements.txt ./gereksinim/cekirdek.txt
COPY sunucu/requirements.txt ./gereksinim/sunucu.txt
RUN pip install --no-cache-dir -r gereksinim/cekirdek.txt -r gereksinim/sunucu.txt

COPY . .
ARG CEKIRDEK_SURUM=bilinmiyor
ENV CEKIRDEK_SURUM=${CEKIRDEK_SURUM}
RUN useradd --create-home uygulama && mkdir -p /veri/medya && chown -R uygulama /veri
USER uygulama
EXPOSE 8000
CMD ["gunicorn", "--chdir", "sunucu", "ayarlar.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--timeout", "60"]
