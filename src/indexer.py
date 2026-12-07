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
collection = client.get_or_create_collection("notes", metadata={"hnsw:space": "cosine"})

"""
Rag'ın hazırlık aşaması: oku,parçala,vektöre çevir,kaydet.
Her parçaya bir kimlik ve bir sayfa numarası ata.
"""
def build_index(pdf_path: Path) -> None:
    """PDF'i oku, sayfaları parçala, embedding'e çevir, Chroma'ya kaydet."""
    ids, texts, metas = [], [], []
    loader = load_pptx if pdf_path.suffix.lower() == ".pptx" else load_pdf
    for page in loader(str(pdf_path)):                 # 1) her sayfayı dolaş
        for i, chunk in enumerate(chunk_text(page["text"])):   # 2) sayfayı parçala
            ids.append(f"{pdf_path.stem}-p{page['page']}-c{i}")          # benzersiz kimlik: p12-c0
            texts.append(chunk)
            metas.append({"page": page["page"], "source": pdf_path.name})        # kaynak için sayfa no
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
def search(query: str, k: int = 5) -> list[dict]:
    """Soruya en yakın k parçayı {"text", "page", "score"} olarak döndür."""
    q_emb = model.encode([query]).tolist()               # soruyu da vektöre çevir
    res = collection.query(query_embeddings=q_emb, n_results=k)
    results = []
    for text, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
        results.append({"text": text, "page": meta["page"], "source": meta["source"], "score": 1 - dist})
    return results


if __name__ == "__main__":
    build_index(ROOT / "data" / "Tree2067.pdf")
    for r in search("Binary Search nedir"):
        print(f"Sayfa {r['page']} | skor {r['score']:.2f}\n{r['text'][:200]}\n---")