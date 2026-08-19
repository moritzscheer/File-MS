from pathlib import Path

import streamlit as st
from api import get_documents, get_stats, upload_document
from components.document_viewer import (
    render_document_card,
    render_document_viewer,
)
from common.base.types import SUPPORTED_FILE_EXTENSIONS

DOCUMENT_ICONS = {
    "PDF": "\U0001f4d5",
    "DOC": "\U0001f4d8",
    "DOCX": "\U0001f4d8",
    "PNG": "\U0001f5bc\ufe0f",
    "JPG": "\U0001f5bc\ufe0f",
    "JPEG": "\U0001f5bc\ufe0f",
    "BNP": "\U0001f5bc\ufe0f",
    "BMP": "\U0001f5bc\ufe0f",
    "TIF": "\U0001f5bc\ufe0f",
    "TIFF": "\U0001f5bc\ufe0f",
}


def _default_title(filename: str) -> str:
    return Path(filename).stem or filename


def _upload_title_key(index: int, file) -> str:
    size = getattr(file, "size", 0)
    return f"upload_title_{index}_{file.name}_{size}"


def _upload_tags_key(index: int, file) -> str:
    size = getattr(file, "size", 0)
    return f"upload_tags_{index}_{file.name}_{size}"


def _parse_tags(value: str) -> list[str]:
    return [tag.strip() for tag in value.split(",") if tag.strip()]


def _clear_upload_inputs():
    for key in list(st.session_state.keys()):
        if isinstance(key, str) and key.startswith(("upload_title_", "upload_tags_")):
            del st.session_state[key]

    st.session_state.upload_uploader_version = (
        st.session_state.get("upload_uploader_version", 0) + 1
    )


def render_dashboard():
    if st.session_state.pop("clear_upload_inputs", False):
        _clear_upload_inputs()

    if render_document_viewer("dashboard", full_page=True):
        return

    stats = get_stats()

    st.markdown(
        f"""
    <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:14px;">
        <div class="stat-card"><div class="stat-value">{stats['total']}</div><div class="stat-label">Dokumente</div></div>
        <div class="stat-card"><div class="stat-value">{stats['inbox']}</div><div class="stat-label">Nicht getaggt</div></div>
        <div class="stat-card"><div class="stat-value">{stats['tagged']}</div><div class="stat-label">Getaggt</div></div>
        <div class="stat-card"><div class="stat-value">{stats['size_mb']} MB</div><div class="stat-label">Speicher</div></div>
    </div>
    """,
        unsafe_allow_html=True,
    )

    st.markdown("### Hochladen")

    for message_type, message in st.session_state.pop("upload_messages", []):
        if message_type == "error":
            st.error(message)

    uploader_key = f"dashboard_file_uploader_{st.session_state.get('upload_uploader_version', 0)}"

    files = st.file_uploader(
        "Dateien hochladen",
        accept_multiple_files=True,
        label_visibility="collapsed",
        type=list(SUPPORTED_FILE_EXTENSIONS),
        key=uploader_key,
    )

    if files:
        file_inputs = []
        for index, file in enumerate(files):
            title_key = _upload_title_key(index, file)
            tags_key = _upload_tags_key(index, file)
            st.session_state.setdefault(title_key, _default_title(file.name))
            st.session_state.setdefault(tags_key, "")
            label = "Titel" if len(files) == 1 else f"Titel für {file.name}"
            tags_label = "Tags" if len(files) == 1 else f"Tags für {file.name}"
            title = st.text_input(label, key=title_key)
            tags = st.text_input(
                tags_label,
                key=tags_key,
                placeholder="Tags mit Komma trennen",
            )
            file_inputs.append((file, title, tags))

        if st.button("Hochladen"):
            error_messages = []
            all_successful = True

            for f, title, tags in file_inputs:
                success = upload_document(
                    f,
                    title=title,
                    tags=_parse_tags(tags),
                )
                if not success:
                    all_successful = False
                    error_messages.append(
                        ("error", f"{f.name} konnte nicht hochgeladen werden.")
                    )

            st.session_state.upload_messages = error_messages

            if all_successful:
                st.session_state.clear_upload_inputs = True
                st.rerun()
            else:
                for _, message in error_messages:
                    st.error(message)
    else:
        st.markdown(
            '<div class="upload-hint">Dateien hier ablegen</div>',
            unsafe_allow_html=True,
        )

    st.markdown("### Zuletzt hinzugefügt")

    docs = get_documents()[:4]
    cols = st.columns(4)

    for index, (col, doc) in enumerate(zip(cols, docs)):
        with col:
            doc_type = str(doc.get("type", "PDF")).upper()
            icon = DOCUMENT_ICONS.get(doc_type, "\U0001f4c4")
            render_document_card(doc, "dashboard", index, icon=icon, show_tag=True)
