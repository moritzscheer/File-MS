import base64
import re
from html import escape

import streamlit as st
import streamlit.components.v1 as components

from api import delete_document, download_document, update_document_metadata


IMAGE_TYPES = {"PNG", "JPG", "JPEG", "BNP", "TIF", "TIFF"}
IMAGE_MIME_TYPES = {
    "PNG": "image/png",
    "JPG": "image/jpeg",
    "JPEG": "image/jpeg",
    "BNP": "image/bmp",
    "BMP": "image/bmp",
    "TIF": "image/tiff",
    "TIFF": "image/tiff",
}
DOCUMENT_METADATA_TYPES = {"PDF": "pdf", "DOC": "docx", "DOCX": "docx"}
IMAGE_METADATA_TYPES = {"PNG", "JPG", "JPEG", "BNP", "BMP", "TIF", "TIFF"}
CARD_ICONS = {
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
SCOPE_TABS = {
    "dashboard": "Übersicht",
    "chat": "Chat",
    "documents": "Dokumente",
}
CARD_TITLE_LIMIT = 24
CARD_META_LIMIT = 24
CARD_TITLE_PREFIX_PATTERN = re.compile(
    r"^\s*(zusammenfassung|summary)\s*[-:_–—]?\s*",
    re.IGNORECASE,
)


def _selected_key(scope: str) -> str:
    return f"{scope}_selected_document"


def _clear_selection(scope: str):
    st.session_state.pop(_selected_key(scope), None)


def _clear_other_selections(scope: str):
    current_key = _selected_key(scope)
    for key in (
        "dashboard_selected_document",
        "documents_selected_document",
        "chat_selected_document",
    ):
        if key != current_key:
            st.session_state.pop(key, None)


def _empty_to_none(value: str):
    value = value.strip()
    return value or None


def _split_tags(value: str):
    return [tag.strip() for tag in value.split(",") if tag.strip()]


def _format_file_size(value) -> str:
    try:
        size = int(value)
    except (TypeError, ValueError):
        return "-"

    units = ["B", "KB", "MB", "GB"]
    amount = float(size)
    for unit in units:
        if amount < 1024 or unit == units[-1]:
            if unit == "B":
                return f"{int(amount)} {unit}"
            return f"{amount:.1f} {unit}"
        amount /= 1024

    return f"{size} B"


def _metadata_type(doc: dict, content_type: str) -> str | None:
    doc_type = str(doc.get("type") or "").upper()

    if doc_type in DOCUMENT_METADATA_TYPES:
        return DOCUMENT_METADATA_TYPES[doc_type]
    if doc_type in IMAGE_METADATA_TYPES or content_type.startswith("image/"):
        return "image"
    if content_type == "application/pdf":
        return "pdf"
    if content_type.endswith(
        "vnd.openxmlformats-officedocument.wordprocessingml.document"
    ):
        return "docx"

    return None


def _metadata_value(doc: dict, key: str, default: str = "") -> str:
    metadata = doc.get("metadata") or {}
    value = metadata.get(key) if isinstance(metadata, dict) else None
    return str(value) if value is not None else default


def _tag_value(doc: dict) -> str:
    metadata = doc.get("metadata") or {}
    tags = metadata.get("tags") if isinstance(metadata, dict) else None

    if isinstance(tags, list):
        return ", ".join(str(tag) for tag in tags)

    visible_tag = str(doc.get("tag") or "").strip()
    if not visible_tag or visible_tag.lower() in {"inbox", "nicht getaggt"}:
        return ""

    return visible_tag


def _display_tag(value) -> str:
    tag = str(value or "").strip()
    if not tag or tag.lower() == "inbox":
        return "Nicht getaggt"
    return tag


def _shorten_card_text(value, limit: int) -> tuple[str, bool]:
    text = str(value or "").strip()
    if len(text) <= limit:
        return text, False

    return f"{text[: max(limit - 3, 1)].rstrip()}...", True


def _card_title(title, filename) -> str:
    text = str(title or filename or "Unbenannt").strip()
    cleaned = CARD_TITLE_PREFIX_PATTERN.sub("", text).strip()
    if cleaned:
        return cleaned

    filename_text = str(filename or "").replace("\\", "/").rsplit("/", 1)[-1]
    filename_stem = filename_text.rsplit(".", 1)[0].strip()
    cleaned_stem = CARD_TITLE_PREFIX_PATTERN.sub("", filename_stem).strip()
    return cleaned_stem or text or "Unbenannt"


def _render_preview(
    content: bytes,
    content_type: str,
    download_name: str,
    doc_type: str,
    full_page: bool,
):
    viewer_height = 860 if full_page else 740
    frame_height = "calc(100vh - 180px)" if full_page else "720px"

    if doc_type == "PDF" or content_type == "application/pdf":
        encoded = base64.b64encode(content).decode("ascii")
        components.html(
            f"""
            <iframe
                src="data:application/pdf;base64,{encoded}"
                style="width:100%;height:{frame_height};border:1px solid #d7dfec;border-radius:8px;"
            ></iframe>
            """,
            height=viewer_height,
        )
    elif doc_type in IMAGE_TYPES or content_type.startswith("image/"):
        if full_page:
            image_mime = (
                content_type
                if content_type.startswith("image/")
                else IMAGE_MIME_TYPES.get(doc_type, "image/png")
            )
            encoded = base64.b64encode(content).decode("ascii")
            components.html(
                f"""
                <div style="height:{frame_height};display:flex;align-items:center;justify-content:center;
                            background:#f6f8fc;border:1px solid #d7dfec;border-radius:8px;">
                    <img
                        src="data:{image_mime};base64,{encoded}"
                        alt="{escape(download_name)}"
                        style="max-width:100%;max-height:100%;object-fit:contain;"
                    />
                </div>
                """,
                height=viewer_height,
            )
        else:
            st.image(content, caption=download_name, use_container_width=True)
    elif content_type.startswith("text/"):
        st.text_area(
            "Inhalt",
            value=content.decode("utf-8", errors="replace"),
            height=760 if full_page else 320,
            disabled=True,
            label_visibility="collapsed",
        )
    else:
        st.info("Für diesen Dateityp ist keine direkte Vorschau verfügbar.")


def _render_metadata_panel(
    scope: str,
    doc: dict,
    content: bytes,
    content_type: str,
    download_name: str,
    filename: str,
    doc_type: str,
):
    doc_id = str(doc.get("id") or "")
    metadata_type = _metadata_type(doc, content_type)
    message_key = f"{scope}_metadata_message"

    st.markdown("### Metadaten")
    if message := st.session_state.pop(message_key, None):
        st.toast(message, icon="✅")

    st.download_button(
        "Herunterladen",
        data=content,
        file_name=download_name,
        mime=content_type,
        key=f"{scope}_download_{doc_id or filename}",
        use_container_width=True,
    )

    with st.form(
        f"{scope}_metadata_form_{doc_id or filename}",
        enter_to_submit=False,
    ):
        title = st.text_input(
            "Titel",
            value=str(doc.get("title") or filename),
        )
        tags = st.text_input(
            "Tags",
            value=_tag_value(doc),
            placeholder="z. B. Projekt, Rechnung",
        )

        extra_fields = {}
        if metadata_type in {"pdf", "docx"}:
            extra_fields["description"] = st.text_area(
                "Beschreibung",
                value=_metadata_value(doc, "description"),
                height=90,
            )
            extra_fields["author"] = st.text_input(
                "Autor",
                value=_metadata_value(doc, "author"),
            )
        elif metadata_type == "image":
            extra_fields["author"] = st.text_input(
                "Autor",
                value=_metadata_value(doc, "author") or _metadata_value(doc, "creator"),
            )

        submitted = st.form_submit_button("Speichern", use_container_width=True)

    if submitted:
        if not metadata_type:
            st.error("Metadaten können für diesen Dateityp nicht gespeichert werden.")
        else:
            metadata = {
                "metadata_type": metadata_type,
                "title": _empty_to_none(title),
                "tags": _split_tags(tags),
            }
            metadata.update(
                {key: _empty_to_none(value) for key, value in extra_fields.items()}
            )

            updated_doc = update_document_metadata(doc_id, metadata)
            if updated_doc:
                st.session_state[_selected_key(scope)] = {**doc, **updated_doc}
                st.session_state[message_key] = "Metadaten wurden gespeichert."
                st.rerun()
            else:
                st.error("Metadaten konnten nicht gespeichert werden.")

    st.divider()
    st.markdown('<span class="delete-zone-marker"></span>', unsafe_allow_html=True)
    with st.expander("Dokument löschen"):
        st.warning("Das Dokument wird dauerhaft gelöscht.")
        confirmed = st.checkbox(
            "Ich möchte dieses Dokument endgültig löschen.",
            key=f"{scope}_delete_confirm_{doc_id or filename}",
        )

        if st.button(
            "Endgültig löschen",
            key=f"{scope}_delete_{doc_id or filename}",
            disabled=not confirmed,
            use_container_width=True,
        ):
            if delete_document(doc_id):
                _clear_selection(scope)
                st.session_state["main_tab"] = SCOPE_TABS.get(scope, "Übersicht")
                st.session_state["document_action_message"] = (
                    "Dokument wurde erfolgreich gelöscht."
                )
                st.rerun()
            else:
                st.error("Das Dokument konnte nicht gelöscht werden.")


def _render_document_details(doc: dict, doc_type: str, content_type: str):
    details = [
        ("Dateityp", doc_type or content_type or "Datei"),
        ("Größe", _format_file_size(doc.get("file_size"))),
        ("Hochgeladen", str(doc.get("date") or "-")),
    ]
    rows = "".join(
        f"""
        <div style="display:flex;justify-content:space-between;gap:12px;margin:8px 0;">
            <span style="color:#172033;">{escape(label)}</span>
            <span style="color:#172033;text-align:right;overflow-wrap:anywhere;">{escape(value)}</span>
        </div>
        """
        for label, value in details
    )

    st.markdown(
        f"""
        <div style="margin-top:18px;color:#172033;background:#ffffff;border:1px solid #d7dfec;border-radius:8px;padding:14px;">
            <div style="font-weight:600;margin-bottom:10px;color:#172033;">Dateiinformationen</div>
            {rows}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_document_card(
    doc: dict,
    scope: str,
    key_suffix: str | int,
    icon: str = "\U0001f4c4",
    show_tag: bool = True,
):
    doc_id = str(doc.get("id") or "")
    raw_title = doc.get("title") or doc.get("filename") or "Unbenannt"
    title = _card_title(raw_title, doc.get("filename"))
    doc_type = doc.get("type") or "Datei"
    date = doc.get("date") or "-"
    tag = _display_tag(doc.get("tag"))
    visible_title, _ = _shorten_card_text(title, CARD_TITLE_LIMIT)
    visible_tag, _ = _shorten_card_text(tag, CARD_META_LIMIT)
    type_label = str(doc_type or "Datei").upper()
    card_icon = CARD_ICONS.get(type_label, icon or "\U0001f4c4")
    label_parts = [str(card_icon), str(type_label), str(visible_title)]
    if show_tag:
        label_parts.append(f"Tags: {visible_tag}")
        label_parts.append(str(date))
    else:
        label_parts.append(str(date))

    help_lines = [str(title), f"{type_label} · {date}"]
    if show_tag:
        help_lines.append(f"Tags: {tag}")

    st.markdown('<span class="document-card-marker"></span>', unsafe_allow_html=True)
    if st.button(
        "  \n".join(label_parts),
        key=f"{scope}_card_{key_suffix}_{doc_id or 'document'}",
        help="\n".join(help_lines),
        use_container_width=True,
    ):
        _clear_other_selections(scope)
        st.session_state[_selected_key(scope)] = doc
        st.rerun()


def render_document_viewer(scope: str, full_page: bool = False) -> bool:
    doc = st.session_state.get(_selected_key(scope))
    if not doc:
        return False

    title = doc.get("title") or doc.get("filename") or "Unbenannt"
    filename = doc.get("filename") or title
    doc_type = str(doc.get("type") or "").upper()
    downloaded = download_document(doc.get("id", ""), filename=filename)

    if full_page:
        back_col, _ = st.columns([1, 5])
        with back_col:
            if st.button("Zurück", key=f"{scope}_viewer_back"):
                _clear_selection(scope)
                st.session_state["main_tab"] = SCOPE_TABS.get(scope, "Übersicht")
                st.rerun()
    else:
        st.markdown("### Dokument")
        st.caption(f"{title} · {doc_type or 'Datei'} · {doc.get('date') or '-'}")

    if not downloaded:
        st.error("Dokument konnte nicht geladen werden.")
        return True

    content = downloaded["bytes"]
    content_type = downloaded["content_type"]
    download_name = downloaded["filename"]

    preview_col, metadata_col = st.columns([3, 1])
    with preview_col:
        _render_preview(content, content_type, download_name, doc_type, full_page)
    with metadata_col:
        _render_metadata_panel(
            scope,
            doc,
            content,
            content_type,
            download_name,
            filename,
            doc_type,
        )
        _render_document_details(doc, doc_type, content_type)

    return True
