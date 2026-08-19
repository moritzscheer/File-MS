import json
from typing import Iterator, Any

import streamlit as st
from streamlit.delta_generator import DeltaGenerator

from api import (
    get_documents,
    _hydrate_source_documents,
    _hydrate_image_documents,
    stream_chat_response,
)
from components.document_viewer import render_document_viewer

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
FILE_FILTER_QUERY_KEY = "chat_file_filter_query"
VISIBLE_FILE_FILTER_LIMIT = 8


def _init_chat_state():
    st.session_state.setdefault("chat_history", [])
    st.session_state.setdefault("chat_initialized", True)
    st.session_state.setdefault("selected_file_ids", [])
    st.session_state.setdefault("current_message", None)


def _clear_chat():
    st.session_state.chat_history = []
    st.session_state.chat_initialized = True
    st.session_state.selected_file_ids = []
    st.session_state.pop("chat_selected_document", None)
    st.session_state.pop(FILE_FILTER_QUERY_KEY, None)


def _file_filter_label(doc: dict) -> str:
    title = doc.get("title") or doc.get("filename") or "Unbenannt"
    doc_type = str(doc.get("type") or "Datei").upper()
    date = doc.get("date") or "-"
    return f"{title} ({doc_type}) · {date}"


def _file_filter_options(files: list[dict]) -> list[tuple[str, str]]:
    options = []
    seen_ids = set()

    for index, doc in enumerate(files):
        doc_id = str(
            doc.get("id")
            or f"{doc.get('title') or doc.get('filename') or 'datei'}_{index}"
        )
        if doc_id in seen_ids:
            continue

        seen_ids.add(doc_id)
        options.append((doc_id, _file_filter_label(doc)))

    return options


def _toggle_file_selection(doc_id: str):
    selected = list(st.session_state.get("selected_file_ids", []))

    if doc_id in selected:
        selected.remove(doc_id)
    else:
        selected.append(doc_id)

    st.session_state.selected_file_ids = selected


def _clear_file_selection():
    st.session_state.selected_file_ids = []


def _render_file_filter_button(doc_id: str, label: str, key: str):
    selected = doc_id in st.session_state.selected_file_ids
    prefix = "✓ " if selected else ""
    st.button(
        f"{prefix}{label}",
        key=key,
        on_click=_toggle_file_selection,
        args=(doc_id,),
        use_container_width=True,
    )


def _render_file_filter(files: list[dict]):
    options = _file_filter_options(files)
    valid_ids = {doc_id for doc_id, _ in options}
    st.session_state.selected_file_ids = [
        doc_id
        for doc_id in st.session_state.selected_file_ids
        if doc_id in valid_ids
    ]

    selected_count = len(st.session_state.selected_file_ids)
    label = (
        f"Dateien filtern ({selected_count})"
        if selected_count
        else "Dateien filtern (optional)"
    )

    with st.popover(label, use_container_width=True):
        query = st.text_input(
            "Datei suchen",
            key=FILE_FILTER_QUERY_KEY,
            placeholder="Dateiname oder Typ suchen...",
        )
        normalized_query = query.strip().lower()

        if normalized_query:
            filtered_options = [
                option
                for option in options
                if normalized_query in option[1].lower()
            ]
        else:
            filtered_options = options

        filtered_options = sorted(
            filtered_options,
            key=lambda option: (
                option[0] not in st.session_state.selected_file_ids,
                option[1].lower(),
            ),
        )

        if not options:
            st.caption("Keine Dateien verfügbar.")
            return

        if not filtered_options:
            st.caption("Keine passenden Dateien gefunden.")
            return

        visible_options = filtered_options[:VISIBLE_FILE_FILTER_LIMIT]
        hidden_options = filtered_options[VISIBLE_FILE_FILTER_LIMIT:]

        for index, (doc_id, option_label) in enumerate(visible_options):
            _render_file_filter_button(
                doc_id,
                option_label,
                f"chat_file_filter_{index}_{doc_id}",
            )

        if hidden_options:
            with st.expander(
                    f"Weitere Dateien anzeigen ({len(hidden_options)})",
                    expanded=False,
            ):
                for index, (doc_id, option_label) in enumerate(hidden_options):
                    _render_file_filter_button(
                        doc_id,
                        option_label,
                        f"chat_file_filter_more_{index}_{doc_id}",
                    )

        if st.session_state.selected_file_ids:
            st.divider()
            st.button(
                "Auswahl löschen",
                on_click=_clear_file_selection,
                use_container_width=True,
            )


def _api_history():
    return [
        {"role": msg["role"], "content": msg["content"]}
        for msg in st.session_state.chat_history
        if msg.get("role") in ["user", "assistant"]
    ]


def _render_source_documents(sources: list[dict], message_index: int):
    if not sources:
        return

    st.caption("Gefundene Dokumente")
    for row_start in range(0, len(sources), 3):
        row_sources = sources[row_start: row_start + 3]
        cols = st.columns(len(row_sources))

        for index, (col, doc) in enumerate(zip(cols, row_sources), start=row_start):
            with col:
                doc_type = str(doc.get("type", "PDF")).upper()
                icon = DOCUMENT_ICONS.get(doc_type, "\U0001f4c4")
                title = doc.get("file_name") or doc.get("title") or "Unbenannt"
                date = doc.get("date") or "-"
                doc_id = doc.get("id") or f"{title}_{date}"

                st.markdown(
                    '<span class="chat-source-card-marker"></span>',
                    unsafe_allow_html=True,
                )
                if st.button(
                        f"{icon} {title}\n{date}",
                        key=f"chat_source_{message_index}_{index}_{doc_id}",
                        help=f"{doc_type} öffnen",
                        use_container_width=True,
                ):
                    st.session_state.pop("dashboard_selected_document", None)
                    st.session_state.pop("documents_selected_document", None)
                    st.session_state["chat_selected_document"] = doc
                    st.rerun()


def _append_user_message(message: str):
    st.session_state.chat_history.append({"role": "user", "content": message})


def _append_assistant_message(message: str, sources: list[dict], images: list[str] = []):
    st.session_state.chat_history.append(
        {
            "role": "assistant",
            "content": message,
            "sources": sources,
            "images": images,
        }
    )


def _wait_until_stream_message(stream: Iterator[Any]):
    buffer = ""

    while not buffer.strip():
        chunk = next(stream, None)
        if chunk is None:
            raise ValueError(
                "Wir konnten leider ihr Anfrage nicht bearbeiten. Bitte Wiederhole deine Frage."
            )
        buffer += str(chunk)

    return buffer


def _read_stream(stream: Iterator[Any], message: str):
    message_box = st.empty()

    while "\f" not in message:  # Add and render text until the divider \f is detected.
        chunk = next(stream, None)
        if chunk is None:
            raise ValueError(
                "Wir konnten leider ihr Anfrage nicht bearbeiten. Bitte Wiederhole deine Frage."
            )
        message += str(chunk)
        display_message = message.split("\f")[0]
        message_box.markdown(display_message)

    message, sources = message.split("\f", 1)

    while "\f" not in sources:  # Add text until the end token \f is detected.
        chunk = next(stream, None)
        if chunk is None:
            raise ValueError(
                "Wir konnten leider ihr Anfrage nicht bearbeiten. Bitte Wiederhole deine Frage."
            )
        sources += str(chunk)

    metadata_str = sources.split("\f", 1)[0]

    try:
        metadata = json.loads(metadata_str)
        sources = metadata.get("sources", [])
        images = metadata.get("images", [])
    except:
        sources, images = [], []

    return message, sources, images


def _submit_chat_message(chat_box: DeltaGenerator):
    message = st.session_state.current_message
    st.session_state.current_message = None

    if not isinstance(message, str):
        st.rerun()

    try:
        stream = stream_chat_response(
            message,
            _api_history()[:-1],
            file_ids=st.session_state.selected_file_ids,
        )

        with chat_box, st.chat_message("assistant"):
            with st.spinner("Antwort wird erstellt ..."):
                answer = _wait_until_stream_message(stream)

            answer, sources, images = _read_stream(stream, answer)

        sources = _hydrate_source_documents(sources)
        _hydrate_image_documents(images)

        _append_assistant_message(answer, sources, images)
    except Exception as e:
        _append_assistant_message(f"⚠️ Entschuldigung, ich konnte den Chat-Server aktuell nicht erreichen.", [])

    st.rerun()


def render_chat():
    _init_chat_state()

    if render_document_viewer("chat", full_page=True):
        return

    chat_box = st.container(height=500, border=True)

    with chat_box:
        # Render all saved Messages
        for index, msg in enumerate(st.session_state.chat_history):
            role = "user" if msg.get("role") == "user" else "assistant"

            with st.chat_message(role):
                st.markdown(msg.get("content", ""))
                if role == "assistant":
                    _render_source_documents(msg.get("sources") or [], index)

    col_filter, col_input, col_clear = st.columns(
        [0.75, 2.8, 0.75], vertical_alignment="bottom"
    )

    with col_filter:
        _render_file_filter(get_documents())

    with col_input:
        prompt = st.chat_input("Nachricht eingeben...")
        if prompt:
            _append_user_message(prompt.strip())
            st.session_state.current_message = prompt
            st.rerun()

    with col_clear:
        st.markdown(
            '<span class="chat-clear-button-marker"></span>',
            unsafe_allow_html=True,
        )
        st.button(
            "Chat leeren",
            key="chat_clear_button",
            on_click=_clear_chat,
            use_container_width=True,
        )

    if st.session_state.selected_file_ids:
        st.info(
            f"Suche eingeschränkt auf {len(st.session_state.selected_file_ids)} Datei(en)"
        )
    elif not st.session_state.chat_history:
        st.caption(
            "Stelle eine Frage oder wähle Dateien aus, um die Suche einzugrenzen."
        )

    if st.session_state.current_message:
        _submit_chat_message(chat_box)
