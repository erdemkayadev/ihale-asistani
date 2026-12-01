from django.apps import AppConfig                                     # uygulama tanımı


class BelgelerConfig(AppConfig):
    name = "belgeler"                                                 # şartnameler: ortak içerik + hesap yüklemeleri
    verbose_name = "Şartnameler"
