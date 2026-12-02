"""Fark avı sınıflandırıcısı: farkın hangi bilinen sinsi kurala benzediği doğru söylenmeli."""
import fark_avi


def test_tarih_farki_kayan_nokta_degil():
    a, b = '{"son": "2026-11-27", "x": 1.5}', '{"son": "2099-01-01", "x": 1.5}'
    assert fark_avi.sinifla(a, b) != "kayan nokta (toplama sırası)"


def test_kayan_nokta():
    assert fark_avi.sinifla('{"t": 0.30000000000000004}', '{"t": 0.3}') == "kayan nokta (toplama sırası)"


def test_siralama():
    assert fark_avi.sinifla('{"l": [1, 2]}', '{"l": [2, 1]}') == "sıralama (eşitlik / NULL sırası)"


def test_hata():
    assert fark_avi.sinifla('{"__hata__": "x"}', '{"a": 1}').startswith("bir kaynakta hata")
