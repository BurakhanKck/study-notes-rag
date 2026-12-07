import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai

from indexer import search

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
    return "\n\n".join(f"[Sayfa {c['page']}]\n{c['text']}" for c in chunks)


def ask(question: str, k: int = 1) -> tuple[str, list[dict]]:
    chunks = search(question, k=k)                    # R: ilgili parçaları bul
    prompt = PROMPT_TEMPLATE.format(                  # A: parçaları soruya ekle
        context=build_context(chunks), question=question
    )


    response = client.models.generate_content(        # G: cevabı üret
        model=MODEL, contents=prompt
    )
    return response.text, chunks


if __name__ == "__main__":
    while True:
        q = input("\nSoru (çıkmak için Enter): ").strip()
        if not q:
            break
        answer, chunks = ask(q)
        print("\n" + answer)
        print("\nKaynak sayfalar:", sorted({c["page"] for c in chunks}))