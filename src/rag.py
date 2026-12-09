import json
import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai

from indexer import search, source_preview

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")   # .env'deki GEMINI_API_KEY'i okur

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
MODEL = "gemini-3.5-flash-lite"

PROMPT_TEMPLATE = """Sen bir ders asistanısın. Soruyu SADECE aşağıdaki ders notu parçalarını kullanarak cevapla.
Cevap parçalarda yoksa "Bu bilgi notlarda yok." de, kesinlikle uydurma.
Cevabı sorunun dilinde ver ve kullandığın bilgilerin sayfasını [Sayfa X] şeklinde belirt.
Cevabı Sorunun yazıldığı dilde ver. (soru ingilizceyse inglizce cevap ver, soru Türkçeyse türkçe cevap ver)
Cevabı önce kısa bir tanım halinde ve sonrasında maddeler halinde ver.

Ders notu parçaları:
{context}

Soru: {question}
"""


def build_context(chunks: list[dict]) -> str:
    return "\n\n".join(f"[{c['source']}, Sayfa {c['page']}]\n{c['text']}" for c in chunks)


def ask(question: str,course = "Genel", k: int = 1) -> tuple[str, list[dict]]:
    chunks = search(question, k=k,course=course)                    # R: ilgili parçaları bul
    prompt = PROMPT_TEMPLATE.format(                  # A: parçaları soruya ekle
        context=build_context(chunks), question=question
    )


    response = client.models.generate_content(        # G: cevabı üret
        model=MODEL, contents=prompt
    )
    return response.text, chunks


OVERVIEW_PROMPT = """Aşağıda bir dersin not dosyalarından kısa alıntılar var.
Öğrenciye hitaben 3-4 cümlelik, samimi bir Türkçe giriş yazısı yaz:
- Her dosyanın hangi konuyu anlattığını kısaca belirt (dosya adını kısaltarak an, örn. "Week 1").
- Sınav için en önemli 1-2 kavramı **kalın** yaz.
- Başlık ya da madde işareti kullanma, tek paragraf olsun. Uydurma, sadece alıntılara dayan.

{notes}
"""


def course_overview(course: str, sources: list[str]) -> str:
    """Dersin dosyalarını 3-4 cümlede tanıtır.
    Her açılışta API'yi yormamak için sonucu data/<ders>/_ozet.json'da saklar;
    dosya listesi değişince (yükleme/silme) özet yeniden üretilir."""
    cache = ROOT / "data" / course / "_ozet.json"
    if cache.exists():
        saved = json.loads(cache.read_text(encoding="utf-8"))
        if saved.get("sources") == sources:
            return saved["text"]

    parts = []
    for src in sources:
        preview = " ".join(source_preview(course, src))[:1200]  # dosya başına kısa alıntı
        parts.append(f"[{src}]\n{preview}")
    prompt = OVERVIEW_PROMPT.format(notes="\n\n".join(parts))
    text = client.models.generate_content(model=MODEL, contents=prompt).text

    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps({"sources": sources, "text": text}, ensure_ascii=False),
                     encoding="utf-8")
    return text


if __name__ == "__main__":
    while True:
        q = input("\nSoru (çıkmak için Enter): ").strip()
        if not q:
            break
        answer, chunks = ask(q)
        print("\n" + answer)
        print("\nKaynak sayfalar:", sorted({c["page"] for c in chunks}))