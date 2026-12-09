from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

from loader import load_pdf,load_pptx,chunk_text

ROOT = Path(__file__).resolve().parent.parent
"""
indexer.py src dosyası Anlama ve Aramayı Sağlar(Metni 384 sayıya çeviren Yapay Zeka).
"""

# Model ve veritabanı bir kere yüklenir, tüm fonksiyonlar bunları kullanır
model = SentenceTransformer("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
client = chromadb.PersistentClient(path=str(ROOT / "chroma_db"))

import hashlib

def get_collection(course: str):
    """Her ders için ayrı bir koleksiyon. Chroma isimlerde Türkçe karakter/boşluk
    kabul etmediği için ismi hash'liyor, asıl adı metadata'da saklıyoruz."""
    name = "c-" + hashlib.md5(course.encode()).hexdigest()[:12]
    return client.get_or_create_collection(
        name, metadata={"hnsw:space": "cosine", "course": course}
    )

def list_courses() -> list[str]:
    return sorted(c.metadata["course"] for c in client.list_collections()
                  if c.metadata and "course" in c.metadata)

"""
Rag'ın hazırlık aşaması: oku,parçala,vektöre çevir,kaydet.
Her parçaya bir kimlik ve bir sayfa numarası ata.
"""
def build_index(pdf_path: Path,course: str) -> None:
    """PDF'i oku, sayfaları parçala, embedding'e çevir, Chroma'ya kaydet."""
    ids, texts, metas = [], [], []
    collection = get_collection(course)
    loader = load_pptx if pdf_path.suffix.lower() == ".pptx" else load_pdf
    for page in loader(str(pdf_path)):                 # 1) her sayfayı dolaş
        for i, chunk in enumerate(chunk_text(page["text"])):   # 2) sayfayı parçala
            ids.append(f"{pdf_path.stem}-p{page['page']}-c{i}")          # benzersiz kimlik: p12-c0
            texts.append(chunk)
            metas.append({"page": page["page"], "source": pdf_path.name})        # kaynak için sayfa no

    if not texts:
        print("Bu dosyadan metin çıkarılamadı (taranmış PDF olabilir).")
        return
    print("Parça sayısı:", len(texts))
    print("Tipler:", {type(t).__name__ for t in texts})
    embeddings = model.encode(texts).tolist()            # 3) hepsini vektöre çevir
    collection.upsert(ids=ids, documents=texts,          # 4) kaydet
                      embeddings=embeddings, metadatas=metas)
    print(f"{len(texts)} parça kaydedildi.")


"""
Search fonksiyonu soruyu da vektöre çeviriyor ve 
veritabanında ona en yakın olan k parçayı buluyor
score = 1 - distance
sonuç 1'e ne kadar yakınsa sonuç o kadar doğrudur. 
"""
def search(query: str,course:str, k: int = 5) -> list[dict]:
    """Soruya en yakın k parçayı {"text", "page", "score"} olarak döndür."""
    q_emb = model.encode([query]).tolist()               # soruyu da vektöre çevir
    collection = get_collection(course)
    res = collection.query(query_embeddings=q_emb, n_results=k)
    results = []
    for text, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
        results.append({"text": text, "page": meta["page"], "source": meta["source"], "score": 1 - dist})
    return results

def list_sources(course: str) -> list[str]:
    """Bu derse eklenmiş dosyaların adlarını döndürür."""
    metas = get_collection(course).get(include=["metadatas"])["metadatas"]
    return sorted({m["source"] for m in metas})


def delete_source(course: str, source: str) -> None:
    """Bir dosyanın tüm parçalarını o dersin koleksiyonundan siler."""
    get_collection(course).delete(where={"source": source})


def source_preview(course: str, source: str, n: int = 4) -> list[str]:
    """Bir dosyanın ilk n parçasını döndürür (dersin özetini çıkarmak için)."""
    res = get_collection(course).get(where={"source": source}, limit=n, include=["documents"])
    return res["documents"]


if __name__ == "__main__":
    build_index(ROOT / "data" / "Tree2067.pdf")
    for r in search("Binary Search nedir"):
        print(f"Sayfa {r['page']} | skor {r['score']:.2f}\n{r['text'][:200]}\n---")