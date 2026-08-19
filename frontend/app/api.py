import base64
import os
import re
import unicodedata
from difflib import SequenceMatcher
from typing import Any, List

import requests
import streamlit as st

from common.base.types import get_content_type, get_file_extension
from common.get.list import FileListRequest
from common.post.chat import ChatRequest

os.environ["no_proxy"] = "backend,mongodb,localhost,127.0.0.1"
os.environ["NO_PROXY"] = "backend,mongodb,localhost,127.0.0.1"

OCR_BASE_URL = "http://ocr-service:8000"
API_BASE_URL = os.getenv("API_BASE_URL", "http://backend:8000")
STATS_ENDPOINT = "/api/files/stats"
CHAT_ENDPOINT = "/api/files/chat"
STATISTIC_WIDGET_SUGGEST_ENDPOINT = "/api/statistic/widgets/suggest"
STATISTIC_WIDGET_RENDER_ENDPOINT = "/api/statistic/widgets/render"


def _normalize_document(file_data: dict[str, Any]) -> dict[str, Any]:
    metadata = file_data.get("metadata") or {}
    custom_fields = file_data.get("custom_fields") or {}
    if not isinstance(metadata, dict):
        metadata = {}
    if not isinstance(custom_fields, dict):
        custom_fields = {}

    filename = (
            file_data.get("file_name")
            or file_data.get("filename")
            or metadata.get("filename")
            or "Unbenannt"
    )
    extension = get_file_extension(filename)
    tags = custom_fields.get("tags") or metadata.get("tags") or file_data.get("tags")

    if isinstance(tags, list):
        tag = ", ".join(str(tag) for tag in tags)
    else:
        tag = str(tags or "Nicht getaggt")

    return {
        "id": str(file_data.get("file_id") or file_data.get("_id") or ""),
        "filename": filename,
        "title": custom_fields.get("title") or metadata.get("title") or filename,
        "file_size": file_data.get("file_size"),
        "content_type": file_data.get("content_type", ""),
        "metadata": metadata,
        "type": (
            extension.upper()
            if extension
            else file_data.get("content_type", "").split("/")[-1].upper()
        ),
        "date": str(file_data.get("upload_time") or file_data.get("upload_date") or "")[
            :10
        ],
        "tag": tag,
        "_search_text": _search_text(file_data),
    }


def _search_text(value: Any) -> str:
    if isinstance(value, dict):
        return " ".join(_search_text(item) for item in value.values())
    if isinstance(value, list):
        return " ".join(_search_text(item) for item in value)
    if value is None:
        return ""
    return str(value)


def _normalize_text(value: Any) -> str:
    text = unicodedata.normalize("NFKD", str(value).lower())
    text = "".join(char for char in text if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def _similarity_score(query: str | None, document: dict[str, Any]) -> float:
    if not query:
        return 1.0

    normalized_query = _normalize_text(query)
    normalized_document = _normalize_text(
        " ".join(
            [
                str(document.get("title", "")),
                str(document.get("filename", "")),
                str(document.get("tag", "")),
            ]
        )
    )

    if not normalized_query or not normalized_document:
        return 0.0

    query_tokens = set(normalized_query.split())
    document_tokens = set(normalized_document.split())
    token_overlap = len(query_tokens & document_tokens) / max(len(query_tokens), 1)
    sequence_score = SequenceMatcher(
        None, normalized_query, normalized_document
    ).ratio()

    if normalized_query in normalized_document:
        return 1.0

    return max(token_overlap, sequence_score)


def _contains_query(query: str | None, value: Any) -> bool:
    normalized_query = _normalize_text(query)
    normalized_value = _normalize_text(value)
    return bool(normalized_query and normalized_query in normalized_value)


def _tag_filters(tags) -> list[str]:
    if not tags:
        return []

    values = tags if isinstance(tags, (list, tuple, set)) else str(tags).split(",")
    return [
        normalized_tag for tag in values if (normalized_tag := _normalize_text(tag))
    ]


def _matches_tag_filter(document: dict[str, Any], tags=None) -> bool:
    tag_filters = _tag_filters(tags)
    if not tag_filters:
        return False

    normalized_document_tags = _normalize_text(document.get("tag", ""))
    return any(tag_filter in normalized_document_tags for tag_filter in tag_filters)


def _filter_match_sources(document: dict[str, Any], tags=None) -> list[str]:
    sources = []

    if _matches_tag_filter(document, tags=tags):
        sources.append("Tags")

    return sources


def _local_match_sources(query: str | None, document: dict[str, Any]) -> list[str]:
    sources = []

    if not query:
        return sources

    if _contains_query(query, document.get("title", "")):
        sources.append("Titel")
    if _contains_query(query, document.get("filename", "")):
        sources.append("Titel")
    if _contains_query(query, document.get("tag", "")):
        sources.append("Tags")

    return list(dict.fromkeys(sources))


def _match_sources(document: dict[str, Any]) -> list[str]:
    sources = document.get("match_sources")
    if isinstance(sources, list):
        return [str(source) for source in sources]

    source = document.get("match_source")
    if source:
        return [str(source)]

    return []


def _with_match_sources(document: dict[str, Any], sources: list[str]):
    result = dict(document)
    merged_sources = list(dict.fromkeys([*_match_sources(result), *sources]))

    if merged_sources:
        result["match_sources"] = merged_sources
        result["match_source"] = merged_sources[0]

    return result


def _matches_filters(document: dict[str, Any], file_type=None, tags=None) -> bool:
    if file_type:
        allowed_types = {item.lower().lstrip(".") for item in file_type}
        if str(document.get("type", "")).lower() not in allowed_types:
            return False

    if tags:
        if not _matches_tag_filter(document, tags=tags):
            return False

    return True


def _content_type_filter(file_type) -> str | None:
    if not file_type:
        return None
    if isinstance(file_type, str):
        return get_content_type(f"file.{file_type.lstrip('.')}")
    if len(file_type) == 1:
        return get_content_type(f"file.{str(file_type[0]).lstrip('.')}")
    return None


def _response_files(data):
    if isinstance(data, dict):
        return data.get("files") or data.get("results") or []
    return data


def _document_pool(limit: int = 100):
    page_size = 100
    max_documents = max(limit, page_size)
    documents = []
    page = 1

    while len(documents) < max_documents:
        batch = get_documents(page=page, per_page=page_size)
        if not batch:
            break

        documents.extend(batch)
        if len(batch) < page_size:
            break

        page += 1

    return documents[:max_documents]


def _fallback_search_documents(query=None, file_type=None, tags=None, limit: int = 20):
    scored_documents = []

    for document in _document_pool(limit=limit):
        if not _matches_filters(document, file_type=file_type, tags=tags):
            continue

        score = _similarity_score(query, document)
        if not query or score >= 0.35:
            match_sources = [
                *_local_match_sources(query, document),
                *_filter_match_sources(document, tags=tags),
            ]
            if query and not match_sources:
                continue
            scored_documents.append(
                (score, _with_match_sources(document, match_sources))
            )

    scored_documents.sort(key=lambda item: item[0], reverse=True)
    return [document for _, document in scored_documents[:limit]]


def _document_key(document: dict[str, Any]) -> str:
    return str(
        document.get("id")
        or "|".join(
            [
                str(document.get("filename", "")),
                str(document.get("title", "")),
                str(document.get("date", "")),
            ]
        )
    )


def _merge_documents(*document_groups, limit: int = 20):
    merged_documents = []
    documents_by_key = {}

    for documents in document_groups:
        for document in documents:
            key = _document_key(document)
            if key in documents_by_key:
                existing = documents_by_key[key]
                updated = _with_match_sources(existing, _match_sources(document))
                existing.update(updated)
                continue

            if len(merged_documents) >= limit:
                continue

            result = _with_match_sources(document, _match_sources(document))
            documents_by_key[key] = result
            merged_documents.append(result)

    return merged_documents


@st.cache_data(ttl=30)
def _get_stats_payload() -> dict[str, Any]:
    try:
        r = requests.get(f"{API_BASE_URL}{STATS_ENDPOINT}", timeout=5)
        r.raise_for_status()
        data = r.json()
        return data if isinstance(data, dict) else {}
    except Exception as e:
        print(f"Fehler beim Abrufen der Statistiken: {e}")
        return {}


def _clear_stats_cache():
    try:
        _get_stats_payload.clear()
    except Exception:
        pass


def upload_document(file, title: str | None = None, tags: list[str] | None = None):
    try:
        data = {"tags": ",".join(tags or [])}
        if title and title.strip():
            data["title"] = title.strip()

        r = requests.post(
            f"{API_BASE_URL}/api/files/upload",
            files={"file": (file.name, file.getvalue(), file.type)},
            data=data,
            timeout=30,
        )
        get_documents.clear()
        _clear_stats_cache()
        r.raise_for_status()
        return True
    except Exception as e:
        print(f"Fehler: {e}")
        return False


@st.cache_data(ttl=60)
def get_documents(page: int = 1, per_page: int = 100):
    try:
        request = FileListRequest(page=page, per_page=per_page)
        r = requests.get(
            f"{API_BASE_URL}/api/files/list",
            params=request.params,
            timeout=10,
        )
        r.raise_for_status()
        files = _response_files(r.json())
        return [_normalize_document(file_data) for file_data in files]
    except requests.exceptions.Timeout:
        print(f"⚠️ API Timeout: {API_BASE_URL}/api/files ist nicht erreichbar")
        return []
    except requests.exceptions.ConnectionError:
        print(f"⚠️ Verbindungsfehler zu: {API_BASE_URL}/api/files")
        return []
    except Exception as e:
        print(f"⚠️ Fehler beim Abrufen der Dokumente: {e}")
        return []


@st.cache_data(ttl=3600)
def get_image(image_id: str):
    try:
        response = requests.get(
            f"{API_BASE_URL}/api/images/{image_id}/download",
            timeout=10,
        )
        if response.status_code == 200:
            return base64.b64encode(response.content).decode('utf-8')
        return None
    except Exception as e:
        print(f"Fehler: {e}")
        return None


def search_documents(query=None, file_type=None, tags=None, limit: int = 20):
    local_documents = _fallback_search_documents(
        query=query,
        file_type=file_type,
        tags=tags,
        limit=limit,
    )

    if query:
        return local_documents

    try:
        request = FileListRequest(
            per_page=min(100, max(limit, 100 if file_type else limit)),
            content_type=_content_type_filter(file_type),
            tags=tags,
            page=1,
        )
        r = requests.get(
            f"{API_BASE_URL}/api/files/list",
            params=request.params,
            timeout=10,
        )
        r.raise_for_status()
        files = _response_files(r.json())
        documents = [_normalize_document(file_data) for file_data in files]
        documents = [
            document
            for document in documents
            if _matches_filters(document, file_type=file_type, tags=tags)
        ]
        documents = [
            _with_match_sources(document, _filter_match_sources(document, tags=tags))
            for document in documents
        ]
        return _merge_documents(local_documents, documents, limit=limit)
    except Exception as e:
        print(f"Fehler: {e}")

    return local_documents


def _download_filename(headers, fallback: str = "download") -> str:
    disposition = headers.get("content-disposition", "")
    match = re.search(r'filename="?([^";]+)"?', disposition)
    if not match:
        return fallback

    filename = match.group(1)
    return fallback if filename == "download" else filename


def download_document(file_id: str, filename: str = "download"):
    if not file_id:
        return None

    try:
        r = requests.get(
            f"{API_BASE_URL}/api/{file_id}/download",
            timeout=30,
        )
        r.raise_for_status()
        return {
            "bytes": r.content,
            "content_type": r.headers.get("content-type", "application/octet-stream"),
            "filename": _download_filename(r.headers, filename),
        }
    except Exception as e:
        print(f"Fehler: {e}")
        return None


def delete_document(file_id: str) -> bool:
    if not file_id:
        return False

    try:
        response = requests.delete(
            f"{API_BASE_URL}/api/{file_id}",
            timeout=30,
        )
        response.raise_for_status()
        get_documents.clear()
        _clear_stats_cache()
        return True
    except Exception as error:
        print(f"Fehler beim Löschen des Dokuments: {error}")
        return False


def update_document_metadata(file_id: str, metadata: dict[str, Any]):
    if not file_id:
        return None

    try:
        r = requests.patch(
            f"{API_BASE_URL}/api/{file_id}",
            json={"metadata": metadata},
            timeout=30,
        )
        r.raise_for_status()
        get_documents.clear()
        _clear_stats_cache()

        document = _normalize_document(r.json())
        if not document.get("id"):
            document["id"] = file_id
        return document
    except Exception as e:
        print(f"Fehler: {e}")
        return None


def _hydrate_source_documents(sources):
    if not sources:
        return []

    documents = get_documents(per_page=100)
    hydrated_sources = []

    for source in sources:
        source_document = _normalize_document(source)
        if source_document.get("id"):
            hydrated_sources.append(source_document)
            continue

        source_filename = _normalize_text(source_document.get("filename", ""))
        source_title = _normalize_text(source_document.get("title", ""))
        source_date = str(source_document.get("date", ""))

        matching_document = next(
            (
                document
                for document in documents
                if (
                           _normalize_text(document.get("filename", "")) == source_filename
                           or _normalize_text(document.get("title", "")) == source_title
                   )
                   and (not source_date or document.get("date") == source_date)
            ),
            None,
        )
        hydrated_sources.append(matching_document or source_document)

    return _merge_documents(hydrated_sources, limit=len(hydrated_sources))


def _hydrate_image_documents(image_ids: List[str]):
    if image_ids:
        st.write("---")
        for image_id in image_ids:
            b64_data = get_image(image_id)
            if b64_data:
                st.markdown(
                    f'''
                    <img src="data:image/png;base64,{b64_data}" 
                         style="width:100%; height:200px; object-fit:cover; 
                                border-radius:8px; margin-bottom:15px;">
                    ''',
                    unsafe_allow_html=True
                )
            else:
                st.warning(f"Bild {image_id} konnte nicht geladen werden.")


def stream_chat_response(message: str, history, file_ids=None):
    try:
        payload = {
            "query": message,
            "chat_history": history,
            "file_ids": file_ids if file_ids else None,
        }

        r = requests.post(
            f"{API_BASE_URL}{CHAT_ENDPOINT}", json=payload, stream=True, timeout=(10, 60)
        )

        r.raise_for_status()
        return r.iter_content(chunk_size=None, decode_unicode=True)
    except Exception as e:
        print(f"Fehler bei der API-Anfrage: {e}")
        raise


def chat_response(message: str, history, file_ids=None):
    try:
        request = ChatRequest(query=message, chat_history=history, file_ids=file_ids)

        r = requests.post(
            f"{API_BASE_URL}{CHAT_ENDPOINT}",
            json=request.body,
            timeout=(30, 50),
        )
        r.raise_for_status()
        data = r.json()
        return {
            "answer": data.get("answer", ""),
            "sources": _hydrate_source_documents(data.get("sources") or []),
        }

    except requests.exceptions.RequestException as e:
        print(f"Fehler bei der API-Anfrage: {e}")
        return {
            "answer": "⚠️ Entschuldigung, ich konnte den Chat-Server aktuell nicht erreichen.",
            "sources": [],
        }


def chat(message: str, history):
    try:
        request = ChatRequest(query=message, chat_history=history)

        r = requests.post(
            f"{API_BASE_URL}/api/files/chat",
            json=request.body,
            timeout=60,
        )
        r.raise_for_status()
        return r.json().get("answer", "")

    except requests.exceptions.RequestException as e:
        print(f"Fehler bei der API-Anfrage: {e}")
        return "⚠️ Entschuldigung, ich konnte den Chat-Server aktuell nicht erreichen."


def get_stats():
    data = _get_stats_payload()
    return {
        "total": data.get("total", 0),
        "inbox": data.get("inbox", 0),
        "tagged": data.get("tagged", 0),
        "size_mb": data.get("size_mb", 0),
    }


def _stats_items(data, *keys: str) -> list[dict[str, Any]]:
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]

    if not isinstance(data, dict):
        return []

    for key in keys:
        items = data.get(key)
        if isinstance(items, list):
            return [item for item in items if isinstance(item, dict)]

    return []


def _get_statistics_items(
        *response_keys: str,
        params: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    _ = params
    return _stats_items(_get_stats_payload(), *response_keys)


def get_file_type_statistics():
    return _get_statistics_items("file_types", "items", "data")


def get_upload_statistics(interval: str = "day"):
    return _get_statistics_items(
        "upload_history",
        "uploads",
        "items",
        "data",
        params={"interval": interval},
    )


def get_storage_statistics():
    return _get_statistics_items("file_types", "storage", "items", "data")


def get_tag_statistics(limit: int = 10):
    return _get_statistics_items("top_tags", "tags", "items", "data")[:limit]


def get_average_file_size_statistics():
    result = []
    for item in get_file_type_statistics():
        count = item.get("count") or 0
        total_size_mb = item.get("total_size_mb")

        if total_size_mb is None:
            total_size_bytes = item.get("total_size_bytes") or 0
            total_size_mb = total_size_bytes / (1024 * 1024)

        try:
            average_size_mb = float(total_size_mb) / int(count)
        except (TypeError, ValueError, ZeroDivisionError):
            average_size_mb = 0

        result.append({**item, "average_size_mb": round(average_size_mb, 2)})

    return result


def get_tag_ratio_statistics():
    stats = get_stats()
    return [
        {"status": "Getaggt", "count": stats.get("tagged", 0)},
        {"status": "Nicht getaggt", "count": stats.get("inbox", 0)},
    ]


def suggest_statistic_widget(
        prompt: str,
        widget_type: str | None = None,
) -> dict[str, Any] | None:
    try:
        payload = {"prompt": prompt}
        if widget_type:
            payload["widget_type"] = widget_type

        response = requests.post(
            f"{API_BASE_URL}{STATISTIC_WIDGET_SUGGEST_ENDPOINT}",
            json=payload,
            timeout=(10, 90),
        )
        response.raise_for_status()
        data = response.json()
        return data if isinstance(data, dict) else None
    except Exception as error:
        print(f"Fehler beim Erstellen der KI-Statistik: {error}")
        return None


def render_statistic_widget(widget: dict[str, Any]) -> dict[str, Any] | None:
    try:
        response = requests.post(
            f"{API_BASE_URL}{STATISTIC_WIDGET_RENDER_ENDPOINT}",
            json=widget,
            timeout=(10, 60),
        )
        response.raise_for_status()
        data = response.json()
        return data if isinstance(data, dict) else None
    except Exception as error:
        print(f"Fehler beim Aktualisieren der KI-Statistik: {error}")
        return None


def _mock():
    return [
        {
            "title": f"Dokument {i}",
            "type": "PDF",
            "date": "2024-01-01",
            "tag": "Nicht getaggt",
        }
        for i in range(8)
    ]


def ocr_file(file):
    """
    Schickt eine Datei an den OCR-Service und gibt den Text zurück.
    """
    try:
        r = requests.post(
            f"{OCR_BASE_URL}/ocr",
            files={"file": (file.name, file.getvalue(), file.type)},
        )
        return r.json().get("text", "")
    except:
        return ""
