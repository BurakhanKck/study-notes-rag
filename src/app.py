from pathlib import Path

import streamlit as st

from indexer import build_index, delete_source, list_courses, list_sources
from rag import ask, course_overview

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
SUGGESTIONS = [
    ("Bu dersi kısaca özetle", ":material/summarize:"),
    ("Sınavda çıkabilecek 5 soru hazırla", ":material/quiz:"),
    ("En önemli kavramı bir örnekle açıkla", ":material/lightbulb:"),
]
LIST_HEIGHT = 150  # yaklaşık 3 satır (px)
LEVELS = {"Üstünkörü": 2, "Basit": 3, "Orta": 5, "Gelişmiş": 7, "Akademiksel": 10}

st.set_page_config(page_title="NoteAI · Ders Notu Asistanı", page_icon="📚", layout="wide")

# Görsel ayarlar. Renkler .streamlit/config.toml'da, burada sadece ince dokunuşlar var.
st.markdown(
    """
    <style>
    .block-container {padding-top: 3.6rem; padding-bottom: 1rem; max-width: 1200px;}
    header[data-testid="stHeader"] {background: transparent;}
    /* kenar çubuğu başlıkları: küçük, büyük harf, soluk */
    .side-label {font-size: .72rem; font-weight: 600; letter-spacing: .08em;
        color: #7C86A8; text-transform: uppercase; margin: .8rem 0 .3rem;}
    .brand {display:flex; align-items:center; gap:.6rem; margin-bottom:.4rem;}
    .brand-logo {width:36px; height:36px; border-radius:10px; display:grid; place-items:center;
        background: linear-gradient(135deg,#6D6AF8,#A855F7); font-size:1.1rem;}
    .brand b {font-size:1.05rem;} .brand small {display:block; color:#7C86A8; font-size:.72rem;}
    .crumb {color:#7C86A8; font-size:.85rem;} .crumb b {color:#E4E8F3; font-weight:500;}
    .panel-title {font-weight:600; font-size:1rem;}
    .pill {background: rgba(34,197,94,.12); color:#4ADE80; border:1px solid rgba(34,197,94,.35);
        border-radius:999px; padding:.15rem .6rem; font-size:.75rem; white-space:nowrap;}
    [data-testid="stChatMessage"] {background:#182036; border:1px solid #263052;
        border-radius: .9rem; padding:.8rem 1rem;}
    [data-testid="stFileUploaderDropzone"] {border:1.5px dashed #34406A; background:#141C33;}
    /* kenar çubuğundaki + ve ⋮ butonlarında küçük oku gizle */
    [data-testid="stSidebar"] [data-testid="stPopoverButton"] div[aria-hidden="true"] {display:none;}
    /* açılan menüler içerik kadar küçük olsun */
    [data-testid="stPopoverBody"] {min-width:0 !important; width:auto !important;
        padding:.3rem .4rem !important; border-radius:.6rem !important;}
    [data-testid="stPopoverBody"]:has([data-testid="stTextInput"]) {min-width:240px !important; padding:.8rem !important;}
    /* ders listesi butonları sola yaslı */
    [data-testid="stSidebar"] .stButton button {justify-content:flex-start; padding-left:.8rem;}
    [data-testid="stSidebar"] .stButton button > div {justify-content:flex-start; width:100%;}
    </style>
    """,
    unsafe_allow_html=True,
)


def short(name: str, limit: int = 22) -> str:
    """Uzun dosya adlarını kısaltır: 'COM2067_Chapter3….pptx'"""
    return name if len(name) <= limit else name[: limit - 6] + "…" + name[-5:]


def label(text: str) -> None:
    st.markdown(f'<div class="side-label">{text}</div>', unsafe_allow_html=True)


# ======================= KENAR ÇUBUĞU =======================
with st.sidebar:
    st.markdown(
        '<div class="brand"><div class="brand-logo">📚</div>'
        "<div><b>KANGAI</b><small>It'i IT'le öğrenirsin</small></div></div>",
        unsafe_allow_html=True,
    )
    if flash := st.session_state.pop("flash", None):
        st.toast(flash, icon="✅")

    # ---- Dersler: liste halinde, aktif olan vurgulu ----
    label("Lectures")
    with st.popover("New Lecture", icon=":material/add:", width="stretch"):
        new = st.text_input("Ders kodu", placeholder="örn. COM2067")
        if st.button("Ekle", type="primary", width="stretch") and new.strip():
            st.session_state.setdefault("extra", []).append(new.strip())
            st.session_state["course"] = new.strip()
            st.rerun()

    courses = sorted(set(list_courses()) | set(st.session_state.get("extra", [])))
    if courses and st.session_state.get("course") not in courses:
        st.session_state["course"] = courses[0]
    course = st.session_state.get("course")

    # 3'ten fazla ders varsa liste sabit yükseklikte kalır, gerisi kaydırılarak görülür
    with st.container(height=LIST_HEIGHT if len(courses) > 3 else "content", border=False):
        for c in courses:
            active = c == course
            if st.button(c, key=f"course-{c}", width="stretch",
                         icon=":material/radio_button_checked:" if active else ":material/circle:",
                         type="secondary" if active else "tertiary"):
                st.session_state["course"] = c
                st.rerun()

    if course:
        # ---- Yüklü notlar: her satırda ⋮ menüsü ----
        sources = list_sources(course)
        label(f"Yüklü notlar · {len(sources)}")
        if not sources:
            st.caption("Henüz dosya yok. Aşağıya sürükleyip bırak.")
        # 3'ten fazla kaynak varsa liste kaydırılabilir olur
        with st.container(height=LIST_HEIGHT if len(sources) > 3 else "content", border=False):
            for src in sources:
                icon = "📊" if src.lower().endswith(".pptx") else "📄"
                with st.container(horizontal=True, vertical_alignment="center", gap="small", wrap=False):
                    st.markdown(f"{icon} {short(src)}", width="stretch")
                    with st.popover("", icon=":material/more_vert:", type="tertiary"):
                        if st.button("Kaynağı sil", icon=":material/delete:", type="tertiary",
                                     key=f"del-{course}-{src}"):
                            delete_source(course, src)
                            (DATA_DIR / course / src).unlink(missing_ok=True)
                            st.session_state["flash"] = f"{short(src)} silindi"
                            st.rerun()

        # ---- Dosya yükleme: sürükle-bırak, çoklu ----
        label("Not ekle")
        files = st.file_uploader(
            "Dosya ekle", type=["pdf", "pptx"], accept_multiple_files=True,
            label_visibility="collapsed",
            key=f"up-{course}-{st.session_state.get('upload_round', 0)}",
        )
        if files:
            course_dir = DATA_DIR / course
            course_dir.mkdir(parents=True, exist_ok=True)
            bar = st.progress(0.0, text="İndeksleniyor…")
            for n, f in enumerate(files, start=1):
                path = course_dir / f.name
                path.write_bytes(f.getvalue())
                build_index(path, course)
                bar.progress(n / len(files), text=f"{n}/{len(files)} · {short(f.name)}")
            st.session_state["upload_round"] = st.session_state.get("upload_round", 0) + 1
            st.session_state["flash"] = f"{len(files)} dosya eklendi"
            st.rerun()

# ======================= ÜST ÇUBUK =======================
if not course:
    st.markdown("### 👋 KANGAI'ye hoş geldin!")
    st.caption("Başlamak için soldan **Yeni ders ekle**'ye tıkla.")
    st.stop()

st.session_state.setdefault("level", "Orta")
with st.container(horizontal=True, vertical_alignment="center"):
    st.markdown(f'<span class="crumb">Dersler &nbsp;›&nbsp; <b>{course}</b></span>',
                unsafe_allow_html=True, width="stretch")
    st.markdown('<span class="crumb">Düşünme düzeyi</span>', unsafe_allow_html=True)
    st.segmented_control("Düşünme düzeyi", options=list(LEVELS), key="level",
                         label_visibility="collapsed", required=True)
k = LEVELS[st.session_state.level]

# ======================= SOHBET PANELİ =======================
messages = st.session_state.setdefault("chats", {}).setdefault(course, [])

with st.container(border=True):
    with st.container(horizontal=True, vertical_alignment="center"):
        st.markdown('<span class="panel-title">🤖 Yapay Zeka Ders Asistanı</span>',
                    unsafe_allow_html=True, width="stretch")
        st.markdown(f'<span class="pill">● Aktif ders: {course}</span>', unsafe_allow_html=True)
        if st.button("", icon=":material/refresh:", type="tertiary", help="Sohbeti sıfırla"):
            st.session_state["chats"][course] = []
            st.rerun()

    chat = st.container(height=480, border=False)
    with chat:
        if not messages:
            st.caption("Ders Notlarınızı inceledim. İsteğiniz neyse Başşşımla Beraber yapmaya hazırım efendim!..")
        # Karşılama kartı: sohbetin en üstünde hep kalır
        sources = list_sources(course)
        if sources:
            # Karşılama kartı: dersin dosyalarını 3-4 cümlede tanıtır
            with st.chat_message("assistant", avatar="🤖"):
                with st.spinner("Notlar inceleniyor…"):
                    try:
                        overview = course_overview(course, sources)
                    except Exception:   # API hatası olursa uygulama çökmesin
                        overview = None
                st.caption(f"📚 {len(sources)} kaynak incelendi")
                if overview:
                    st.markdown(overview)
                else:
                    st.markdown("Ders özetini şu an çıkaramadım, ama sorularını cevaplayabilirim.")
                # Hazır soru önerileri: tıklayınca soru olarak gönderilir
                with st.container(horizontal=True, gap="small"):
                    for text, icon in SUGGESTIONS:
                        if st.button(text, icon=icon, key=f"sug-{text}"):
                            st.session_state["preset"] = text
                            st.rerun()
        for msg in messages:
            with st.chat_message(msg["role"], avatar="🧑‍🎓" if msg["role"] == "user" else "🤖"):
                st.markdown(msg["content"])

    question = st.chat_input("Ne öğrenmek istersiniz?..") or st.session_state.pop("preset", None)

if question:
    messages.append({"role": "user", "content": question})
    with chat:
        with st.chat_message("user", avatar="🧑‍🎓"):
            st.markdown(question)
        with st.chat_message("assistant", avatar="🤖"):
            with st.spinner("Notlar taranıyor…"):
                answer, chunks = ask(question, course=course, k=k)
            st.markdown(answer)
            with st.expander(f"Kaynaklar · {len(chunks)} parça", icon=":material/attach_file:"):
                for c in chunks:
                    st.markdown(f"**{c['source']}** · sayfa {c['page']} · skor {c['score']:.2f}")
                    st.caption(c["text"][:500])
    messages.append({"role": "assistant", "content": answer})
