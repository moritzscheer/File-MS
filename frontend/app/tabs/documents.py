import streamlit as st
from api import get_documents, search_documents
from components.document_viewer import (
    render_document_card,
    render_document_viewer,
)
from common.base.types import FILE_TYPE_FILTERS, is_supported_extension

ALL_FILE_TYPES = "Alle"
SELECTED_TAGS_KEY = "document_selected_tags"


def _document_filters(search_query: str, selected_type: str, tags_filter: str):
    return {
        "query": search_query.strip() or None,
        "file_type": (
            None
            if selected_type == ALL_FILE_TYPES
            else FILE_TYPE_FILTERS[selected_type]
        ),
        "tags": tags_filter.strip() or None,
    }


def _empty_document_filters():
    return _document_filters("", ALL_FILE_TYPES, "")


def _reset_document_filters():
    st.session_state.document_filter_version = (
        st.session_state.get("document_filter_version", 0) + 1
    )
    st.session_state.document_filters = _empty_document_filters()
    st.session_state[SELECTED_TAGS_KEY] = []


def _split_tags(value: str):
    return [tag.strip() for tag in str(value).split(",") if tag.strip()]


def _available_tags():
    tags = set()

    for doc in get_documents(per_page=100):
        for tag in _split_tags(doc.get("tag", "")):
            if tag.lower() not in {"inbox", "nicht getaggt"}:
                tags.add(tag)

    return sorted(tags, key=str.lower)


def _render_document_grid(docs: list[dict], icons: dict[str, str], key_prefix: str):
    for row_start in range(0, len(docs), 4):
        row_docs = docs[row_start : row_start + 4]
        cols = st.columns(4)

        for index, (col, doc) in enumerate(zip(cols, row_docs), start=row_start):
            with col:
                doc_type = str(doc.get("type", "PDF")).upper()
                icon = icons.get(doc_type, "📄")
                render_document_card(doc, "documents", f"{key_prefix}_{index}", icon=icon)


def render_documents():
    st.subheader("Dokumente filtern")

    st.session_state.setdefault("document_filter_version", 0)
    st.session_state.setdefault("document_filters", _empty_document_filters())
    st.session_state.setdefault(SELECTED_TAGS_KEY, [])
    st.session_state.setdefault("current_page", 1)
    filter_version = st.session_state.document_filter_version
    search_key = f"document_search_query_{filter_version}"
    type_key = f"document_type_filter_{filter_version}"

    if render_document_viewer("documents", full_page=True):
        return

    available_tags = _available_tags()
    st.session_state[SELECTED_TAGS_KEY] = [
        tag for tag in st.session_state[SELECTED_TAGS_KEY] if tag in available_tags
    ]

    with st.form("document_filter_form", enter_to_submit=False):
        search_query = st.text_input(
            "Suche",
            key=search_key,
            placeholder="Nach Titel, Dateiname oder Tags suchen...",
        )

        selected_type = st.selectbox(
            "Dateityp",
            [ALL_FILE_TYPES, *FILE_TYPE_FILTERS.keys()],
            key=type_key,
        )

        selected_tags = st.multiselect(
            "Tags",
            available_tags,
            key=SELECTED_TAGS_KEY,
            placeholder="Tags auswählen",
        )

        submitted = st.form_submit_button("Suchen")

    if submitted:
        st.session_state.document_filters = _document_filters(
            search_query,
            selected_type,
            ",".join(selected_tags),
        )
        st.session_state["current_page"] = 1

    if st.button("Zurücksetzen", on_click=_reset_document_filters):
        st.session_state["current_page"] = 1

    filters = {
        **st.session_state.document_filters,
        "tags": ",".join(selected_tags) or None,
    }
    docs = search_documents(
        query=filters["query"],
        file_type=filters["file_type"],
        tags=filters["tags"],
        limit=1000,
    )

    filtered_docs = [
        doc for doc in docs if is_supported_extension(str(doc.get("type", "")))
    ]

    DOCS_PER_PAGE = 12
    total_docs = len(filtered_docs)
    total_pages = (total_docs + DOCS_PER_PAGE - 1) // DOCS_PER_PAGE

    if st.session_state["current_page"] > total_pages and total_pages > 0:
        st.session_state["current_page"] = total_pages
    elif st.session_state["current_page"] < 1:
        st.session_state["current_page"] = 1

    start_idx = (st.session_state["current_page"] - 1) * DOCS_PER_PAGE
    end_idx = start_idx + DOCS_PER_PAGE
    paginated_docs = filtered_docs[start_idx:end_idx]

    st.caption(f"{len(filtered_docs)} Dokumente gefunden")

    icons = {
        "PDF": "📕",
        "DOC": "📘",
        "DOCX": "📘",
        "PNG": "🖼️",
        "JPG": "🖼️",
        "JPEG": "🖼️",
        "BNP": "🖼️",
        "TIF": "🖼️",
        "TIFF": "🖼️",
    }

    _render_document_grid(paginated_docs, icons, "all")

    if not filtered_docs:
        st.markdown(
            """
        <div style="text-align:center;padding:3rem;color:#5a6478;">
            Keine Dokumente gefunden
        </div>
        """,
            unsafe_allow_html=True,
        )
    elif total_pages > 1:

        st.divider()
        col1, col2, col3 = st.columns([1, 2, 1])
        
        with col1:
            if st.button("← Zurück", key="prev_page", use_container_width=True):
                if st.session_state["current_page"] > 1:
                    st.session_state["current_page"] -= 1
                    st.rerun()

        with col2:
            page_info = f"Seite {st.session_state['current_page']} von {total_pages}"
            st.markdown(f"<div style='text-align:center'>{page_info}</div>", unsafe_allow_html=True)

        with col3:
            if st.button("Weiter →", key="next_page", use_container_width=True):
                if st.session_state["current_page"] < total_pages:
                    st.session_state["current_page"] += 1
                    st.rerun()
