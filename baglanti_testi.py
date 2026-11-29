"""EKAP bağlantısı testi (ücretsiz, model çağırmaz): tablolarda İKN'den doğru EKAP adresi üretiliyor mu?
Çalıştır: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe baglanti_testi.py"""
import re                                                                   # gösterim düzenli ifadesini denemek için
import ajan                                                                 # test edilen fonksiyonlar

K = "https://ekapv2.kik.gov.tr/ekap/search/"                                # Erdem'in tarayıcıda doğruladığı adres kökü

assert ajan.ekap_baglantisi("2026/2205185") == K + "2026_2205185#2026/2205185"            # normal İKN
assert ajan.ekap_baglantisi("2026/1581446-4") == K + "2026_1581446#2026/1581446-4"        # ekli İKN: ek bağlantıdan atılır
assert ajan.ekap_baglantisi(" 2024/1855503 ") == K + "2024_1855503#2024/1855503"          # boşluklar kırpılır
assert ajan.ekap_baglantisi("-") is None                                    # tablo_yap boşu "-" yapar: bağlantı yok
assert ajan.ekap_baglantisi("") is None                                     # boş metin: bağlantı yok
assert ajan.ekap_baglantisi(None) is None                                   # değer yok: bağlantı yok

satir = [{"İKN": "2026/1581446-4", "Konu": "yemek"}]                        # sonuç listesi satırı örneği
assert ajan.ekap_satirlari(satir) == [{"İKN": K + "2026_1581446#2026/1581446-4", "Konu": "yemek"}]
assert satir[0]["İKN"] == "2026/1581446-4"                                  # asıl liste değişmemeli (yeni sözlük dönmeli)
firma = [{"Örnek İKN": "2024/1, 2024/2"}]                                   # firma tablosu: "İKN" sütunu yok
assert ajan.ekap_satirlari(firma) == firma                                  # aynen döner

goster = re.search(ajan.EKAP_GOSTER, K + "2026_1581446#2026/1581446-4")     # hücrede görünecek yazı
assert goster.group(1) == "2026/1581446-4"                                  # ekli İKN aynen görünür

print("baglanti_testi: hepsi geçti")
