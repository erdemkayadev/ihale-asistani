"""pgvector ile anlam araması: rag'daki Chroma arayüzünün (similarity_search) aynısı."""
from types import SimpleNamespace                                     # Chroma belge nesnesi gibi .metadata

from pgvector.django import CosineDistance                            # kosinüs uzaklığı

import kullanim                                                       # sorunun embedding'i (sayaçlı)

from .models import BelgeParca


class PgArama:
    """rag._baglam bunu belge["db"] olarak kullanır: similarity_search(soru, k) -> [.metadata["sira"]]."""

    def __init__(self, icerik_id):
        self.icerik_id = icerik_id                                    # hangi şartname

    def similarity_search(self, soru, k):
        vektor = kullanim.embedding_al([soru], "belge_soru_vektor")[0]   # soru başına bir embedding (sayılır)
        parcalar = (BelgeParca.objects.filter(icerik_id=self.icerik_id, embedding__isnull=False)
                    .order_by(CosineDistance("embedding", vektor)).values_list("sira", flat=True)[:k])
        return [SimpleNamespace(metadata={"sira": s}) for s in parcalar]
