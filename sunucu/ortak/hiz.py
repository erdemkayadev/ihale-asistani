"""Kullanıcı başına hız sınırları (soru ve şartname yükleme)."""
from ninja.throttling import UserRateThrottle                         # kullanıcı kimliğiyle sayar


class SoruSiniri(UserRateThrottle):
    scope = "soru"                                                    # soru ve firma seçimi ortak sayılır


class BelgeSiniri(UserRateThrottle):
    scope = "belge"


def soru_siniri():
    from django.conf import settings
    return [SoruSiniri(settings.HIZ_SORU)]


def belge_siniri():
    from django.conf import settings
    return [BelgeSiniri(settings.HIZ_BELGE)]
