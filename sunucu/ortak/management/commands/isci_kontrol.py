"""İşçi açılmadan önce: kullanılan her modelin fiyatı tanımlı mı? Değilse çık (maliyet 'bilinmiyor' kalmasın)."""
import os                                                             # model adları .env'den
import sys                                                            # çıkış kodu

from django.core.management.base import BaseCommand

from tuketim import servis


class Command(BaseCommand):
    help = "Canlıda kullanılan modellerin fiyatı tanımlı değilse hata verir."

    def handle(self, *args, **kwargs):
        modeller = [os.getenv("MODEL"), os.getenv("SARTNAME_MODEL"), os.getenv("EMBED_MODEL")]
        eksik = servis.eksik_fiyatlar(modeller)
        if eksik:
            self.stderr.write(f"Fiyatı tanımlı olmayan model(ler): {', '.join(eksik)}. Yönetim panelinden ekleyin.")
            sys.exit(1)
        self.stdout.write("Model fiyatları tamam.")
