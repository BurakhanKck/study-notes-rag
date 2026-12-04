from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

from loader import load_pdf, chunk_text

ROOT = Path(__file__).resolve().parent.parent

# Model ve veritabanı bir kere yüklenir, tüm fonksiyonlar bunları kullanır
model = SentenceTransformer("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
client = chromadb.PersistentClient(path=str(ROOT / "chroma_db"))
collection = client.get_or_create_collection("notes", metadata={"hnsw:space": "cosine"})


def build_index(pdf_path: Path) -> None:
    """PDF'i oku, sayfaları parçala, embedding'e çevir, Chroma'ya kaydet."""
    ids, texts, metas = [], [], []
    for page in load_pdf(str(pdf_path)):                 # 1) her sayfayı dolaş
        for i, chunk in enumerate(chunk_text(page["text"])):   # 2) sayfayı parçala
            ids.append(f"p{page['page']}-c{i}")          # benzersiz kimlik: p12-c0
            texts.append(chunk)
            metas.append({"page": page["page"]})         # kaynak için sayfa no
    print("Parça sayısı:", len(texts))
    print("Tipler:", {type(t).__name__ for t in texts})
    embeddings = model.encode(texts).tolist()            # 3) hepsini vektöre çevir
    collection.upsert(ids=ids, documents=texts,          # 4) kaydet
                      embeddings=embeddings, metadatas=metas)
    print(f"{len(texts)} parça kaydedildi.")


def search(query: str, k: int = 5) -> list[dict]:
    """Soruya en yakın k parçayı {"text", "page", "score"} olarak döndür."""
    q_emb = model.encode([query]).tolist()               # soruyu da vektöre çevir
    res = collection.query(query_embeddings=q_emb, n_results=k)
    results = []
    for text, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
        results.append({"text": text, "page": meta["page"], "score": 1 - dist})
    return results


if __name__ == "__main__":
    build_index(ROOT / "data" / "Relation.pdf")
    for r in search("What does 'reflexive' mean in Relations? ?"):
        print(f"Sayfa {r['page']} | skor {r['score']:.2f}\n{r['text'][:200]}\n---")