import streamlit as st
from rag import ask

from pathlib import Path
from indexer import build_index

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

st.set_page_config(page_title="Ders Notu Asistanı", page_icon="📚")
st.title("📚 Ders Notu Asistanı")
st.caption("Ders notlarına soru sor, cevabı kaynak sayfalarıyla al.")

with st.sidebar:
    st.header("📄 Not ekle")
    uploaded = st.file_uploader("Ders notu PDF'i", type="pdf")
    if uploaded and st.button("Notlara ekle"):
        path = DATA_DIR / uploaded.name
        path.write_bytes(uploaded.getvalue())   # PDF'i data/ klasörüne kaydet
        with st.spinner("İndeksleniyor, biraz sürebilir..."):
            build_index(path)                   # oku, parçala, vektöre çevir, kaydet
        st.success(f"{uploaded.name} eklendi!")

# Streamlit her etkileşimde dosyayı baştan çalıştırır.
# Sohbet geçmişi kaybolmasın diye session_state'te saklıyoruz.
if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

question = st.chat_input("Sorunu yaz...")
if question:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        with st.spinner("Notlar taranıyor..."):
            answer, chunks = ask(question)
        st.markdown(answer)
        with st.expander("📎 Kaynak parçalar"):
            for c in chunks:
                st.markdown(f"**{c['source']}**, sayfa {c['page']}, skor {c['score']:.2f}")
                st.text(c["text"][:500])

    st.session_state.messages.append({"role": "assistant", "content": answer})