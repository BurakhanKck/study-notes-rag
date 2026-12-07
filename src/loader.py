from pypdf import PdfReader
from pathlib import Path
from pptx import Presentation

ROOT = Path(__file__).resolve().parent.parent   # loader.py -> src -> proje kökü
"""
Bu src dosyası : PDFi okuyo ve yapay zekanın anlayabileceği parçalara ayırıyor.
"""
def load_pdf(path: str) -> list[dict]:
    """PDF'i yüklüyoruz. Text'e çeviriyor"""
    reader = PdfReader(path)              # PDF dosyasını açar
    pages = []
    for i, page in enumerate(reader.pages, start=1):   # sayfa numaraları 1'den başlasın
        text = clean_text(page.extract_text()) or ""  # metin yoksa (ör. resimli sayfa) boş string
        pages.append({"page": i, "text": text})
    return pages

def load_pptx(path: str) -> list[dict]:
    """Pptx yüklüyoruz. Text kısmını anlayabilecek hale çeviriyoruz"""
    pages = []
    for no, slide in enumerate(Presentation(path).slides, start=1):
        parts = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                parts.append(shape.text_frame.text)
        if slide.has_notes_slide:   # konuşmacı notları da değerli bilgi
            parts.append(slide.notes_slide.notes_text_frame.text)
        text = clean_text("\n".join(parts))
        if text.strip():
            pages.append({"page": no, "text": text})
    return pages

def chunk_text(text: str, size: int = 500, overlap: int = 100) -> list[str]:
    """Metni örtüşmeli parçalara böler."""
    if overlap >= size:                   # düşünme sorusunun cevabı: aksi halde adım <= 0 olur
        raise ValueError("overlap, size'dan küçük olmalı")
    step = size - overlap                 # her parça bir öncekinden bu kadar ileride başlar
    chunks = []
    for start in range(0, len(text), step):
        chunk = text[start:start + size]
        if len(chunk.strip()) > 150:  # çok kısa (başlık gibi) parçaları atla
            chunks.append(chunk)
    return chunks

def clean_text(text: str | None) -> str:
    """PDF'ten gelen metni modelin işleyebileceği hale getirir."""
    if not text:
        return ""
    text = text.replace("\x00", "")
    return text.encode("utf-8", errors="ignore").decode("utf-8")

if __name__ == "__main__":
    pages = load_pdf(str(ROOT / "data" / "Tree2067.pdf"))   # kendi PDF dosyanın adını yaz
    print(f"Toplam sayfa: {len(pages)}")
    first_chunks = chunk_text(pages[0]["text"])
    print(f"İlk sayfadaki parça sayısı: {len(first_chunks)}")
    print("İlk parça:\n", first_chunks[0] if first_chunks else "(boş)")