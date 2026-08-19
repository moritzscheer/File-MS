import streamlit as st
from styles import load_css
from state import init_state
from components.document_viewer import render_document_viewer
from tabs.dashboard import render_dashboard
from tabs.chat import render_chat
from tabs.documents import render_documents
from tabs.statistics import render_statistics

MAIN_TABS = ["Übersicht", "Chat", "Dokumente", "Statistiken"]

st.set_page_config(
    page_title="DocHub",
    page_icon="📄",
    layout="wide",
)

load_css()
init_state()

if message := st.session_state.pop("document_action_message", None):
    st.markdown(
        """
        <style>
        div[data-testid="stToast"] {
            background: #fee2e2 !important;
            border-color: #ef4444 !important;
            color: #111827 !important;
        }

        div[data-testid="stToast"] * {
            color: #111827 !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
    st.toast(message, icon="🗑️")

if (
    render_document_viewer("dashboard", full_page=True)
    or render_document_viewer("documents", full_page=True)
    or render_document_viewer("chat", full_page=True)
):
    st.stop()

st.markdown(
    """
    <section class="app-hero">
        <div>
            <h1>📄 DocHub</h1>
            <p>KI-gestützte Ablage, Suche und Analyse für deine Dokumente.</p>
        </div>
    </section>
    """,
    unsafe_allow_html=True,
)

if st.session_state.get("main_tab") not in MAIN_TABS:
    st.session_state["main_tab"] = "Übersicht"

tab1, tab2, tab3, tab4 = st.tabs(
    MAIN_TABS,
    default=st.session_state["main_tab"],
    key="main_tab",
    on_change="rerun",
)

with tab1:
    render_dashboard()

with tab2:
    render_chat()

with tab3:
    render_documents()

with tab4:
    render_statistics()
