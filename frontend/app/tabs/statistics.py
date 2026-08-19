from html import escape
from typing import Any
from uuid import uuid4

import streamlit as st

from api import (
    get_average_file_size_statistics,
    get_file_type_statistics,
    get_storage_statistics,
    get_tag_statistics,
    get_tag_ratio_statistics,
    get_upload_statistics,
    render_statistic_widget,
    suggest_statistic_widget,
)


CHART_COLORS = [
    "var(--statistics-chart-1)",
    "var(--statistics-chart-2)",
    "var(--statistics-chart-3)",
    "var(--statistics-chart-4)",
    "var(--statistics-chart-5)",
    "var(--statistics-chart-6)",
    "var(--statistics-chart-7)",
]
BAR_CHART = "Balkendiagramm"
PIE_CHART = "Kuchendiagramm"
CHART_TYPE_LABELS = {
    BAR_CHART: "Balken",
    PIE_CHART: "Kuchen",
}
CONTENT_TYPE_LABELS = {
    "application/msword": "DOC",
    "application/pdf": "PDF",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "DOCX",
    "image/bmp": "BMP",
    "image/jpeg": "JPEG",
    "image/png": "PNG",
    "image/tiff": "TIFF",
}
STATISTIC_SECTIONS = {
    "file_types": "Dateitypen",
    "uploads": "Hochladungen",
    "storage": "Speicher",
    "average_file_size": "Durchschnittliche Dateigröße",
    "tags": "Tags",
    "tag_ratio": "Getaggt vs. nicht getaggt",
}
DEFAULT_STATISTICS = [
    "file_types",
    "uploads",
    "storage",
    "average_file_size",
    "tags",
    "tag_ratio",
]
TOP_CHART_ITEMS = 6
OTHER_CHART_LABEL = "Weitere"
STATISTICS_AI_WIDGETS_KEY = "statistics_ai_widgets"
AI_WIDGET_TYPE_OPTIONS = {
    "Automatisch": None,
    "Kennzahl": "metric",
    "Balkendiagramm": "bar",
    "Kuchendiagramm": "pie",
    "Liste": "list",
}


def _render_statistics_styles():
    st.markdown(
        """
        <style>
        :root {
            --statistics-page-title: var(--app-text, #172033);
            --statistics-panel-background: var(--app-surface, #ffffff);
            --statistics-panel-border: var(--app-border, #d7dfec);
            --statistics-panel-title: var(--app-text, #172033);
            --statistics-muted-text: var(--app-muted, #5f6f85);
            --statistics-label-text: #334155;
            --statistics-value-text: var(--app-text, #172033);
            --statistics-bar-track: rgba(37, 99, 235, 0.1);
            --statistics-pie-hole: #ffffff;
            --statistics-pie-hole-border: var(--app-border, #d7dfec);
            --statistics-empty-border: rgba(37, 99, 235, 0.18);
            --statistics-shadow: rgba(15, 23, 42, 0.08);
            --statistics-chart-1: var(--app-accent, #2563eb);
            --statistics-chart-2: #14b8a6;
            --statistics-chart-3: #f59e0b;
            --statistics-chart-4: #8b5cf6;
            --statistics-chart-5: #0ea5e9;
            --statistics-chart-6: #64748b;
            --statistics-chart-7: #16a34a;
        }

        @media (prefers-color-scheme: dark) {
            :root {
                --statistics-page-title: var(--app-text, #172033);
                --statistics-panel-background: var(--app-surface, #ffffff);
                --statistics-panel-border: var(--app-border, #d7dfec);
                --statistics-panel-title: var(--app-text, #172033);
                --statistics-muted-text: var(--app-muted, #5f6f85);
                --statistics-label-text: #334155;
                --statistics-value-text: var(--app-text, #172033);
                --statistics-bar-track: rgba(37, 99, 235, 0.1);
                --statistics-pie-hole: #ffffff;
                --statistics-pie-hole-border: var(--app-border, #d7dfec);
                --statistics-empty-border: rgba(37, 99, 235, 0.18);
                --statistics-shadow: rgba(15, 23, 42, 0.08);
                --statistics-chart-1: var(--app-accent-hover, #1d4ed8);
                --statistics-chart-2: #14b8a6;
                --statistics-chart-3: #f59e0b;
                --statistics-chart-4: #8b5cf6;
                --statistics-chart-5: #0ea5e9;
                --statistics-chart-6: #64748b;
                --statistics-chart-7: #16a34a;
            }
        }

        .statistics-page-marker {
            display: none;
        }

        .statistics-ai-create-marker {
            display: none;
        }

        div[data-testid="stElementContainer"]:has(.statistics-ai-create-marker) {
            display: none !important;
            height: 0 !important;
            margin: 0 !important;
            padding: 0 !important;
        }

        .statistics-header {
            display: flex;
            align-items: flex-end;
            justify-content: space-between;
            gap: 16px;
            margin: 10px 0 16px;
        }

        .statistics-title {
            color: var(--statistics-page-title);
            font-size: 2rem;
            font-weight: 700;
            line-height: 1.1;
        }

        .statistics-panel {
            box-sizing: border-box;
            width: 100%;
            min-height: 280px;
            color-scheme: light;
            background: var(--statistics-panel-background);
            border: 1px solid var(--statistics-panel-border);
            border-radius: 18px;
            padding: 16px;
            margin: 8px 0 18px;
            box-shadow: 0 1px 2px var(--statistics-shadow);
            overflow: hidden;
        }

        @media (prefers-color-scheme: dark) {
            .statistics-panel {
                color-scheme: light;
            }
        }

        .statistics-panel-header {
            display: flex;
            align-items: flex-start;
            justify-content: space-between;
            gap: 12px;
            margin-bottom: 16px;
        }

        .statistics-panel-title {
            color: var(--statistics-panel-title);
            font-size: 1.05rem;
            font-weight: 700;
        }

        .statistics-panel-type {
            color: var(--statistics-muted-text);
            font-family: 'IBM Plex Mono', monospace;
            font-size: 0.72rem;
            text-transform: uppercase;
            white-space: nowrap;
        }

        .statistics-bar-row {
            display: grid;
            grid-template-columns: minmax(58px, 120px) minmax(0, 1fr) minmax(44px, auto);
            gap: 12px;
            align-items: center;
            margin: 13px 0;
        }

        .statistics-bar-label {
            color: var(--statistics-label-text);
            font-weight: 500;
            overflow-wrap: anywhere;
        }

        .statistics-bar-track {
            height: 10px;
            background: var(--statistics-bar-track);
            border-radius: 999px;
            overflow: hidden;
        }

        .statistics-bar-fill {
            height: 10px;
            border-radius: 999px;
        }

        .statistics-value {
            color: var(--statistics-value-text);
            text-align: right;
            font-family: 'IBM Plex Mono', monospace;
            font-size: 0.86rem;
        }

        div.st-key-statistics_ai_widget_prompt .stTextInput > div,
        div.st-key-statistics_ai_widget_prompt .stTextInput > div > div,
        div.st-key-statistics_ai_widget_prompt div[data-baseweb="input"],
        div.st-key-statistics_ai_widget_prompt div[data-baseweb="base-input"] {
            border: 0 !important;
            box-shadow: none !important;
            background: transparent !important;
        }

        div.st-key-statistics_ai_widget_prompt input {
            border: 1px solid var(--app-border, #d7dfec) !important;
            border-radius: var(--app-radius, 12px) !important;
            box-shadow: none !important;
            background: var(--app-surface, #ffffff) !important;
        }

        div.st-key-statistics_ai_widget_prompt input:focus {
            border-color: var(--app-border-strong, #2563eb) !important;
            box-shadow: 0 0 0 2px var(--app-accent-soft, rgba(37, 99, 235, 0.1)) !important;
        }

        .statistics-pie-layout {
            display: grid;
            grid-template-columns: 150px 1fr;
            gap: 18px;
            align-items: center;
        }

        .statistics-pie {
            position: relative;
            width: 140px;
            height: 140px;
            border-radius: 50%;
            border: 1px solid var(--statistics-panel-border);
        }

        .statistics-pie::after {
            content: "";
            position: absolute;
            inset: 36px;
            background: var(--statistics-pie-hole);
            border-radius: 50%;
            border: 1px solid var(--statistics-pie-hole-border);
        }

        .statistics-legend-row {
            display: grid;
            grid-template-columns: 12px minmax(70px, 1fr) auto;
            gap: 10px;
            align-items: center;
            margin: 8px 0;
        }

        .statistics-dot {
            width: 10px;
            height: 10px;
            border-radius: 50%;
        }

        .statistics-legend-label {
            color: var(--statistics-label-text);
            overflow-wrap: anywhere;
        }

        .statistics-legend-value {
            color: var(--statistics-value-text);
            font-family: 'IBM Plex Mono', monospace;
            font-size: 0.82rem;
            text-align: right;
            white-space: nowrap;
        }

        .statistics-empty {
            color: var(--statistics-muted-text);
            border: 1px dashed var(--statistics-empty-border);
            border-radius: 8px;
            padding: 32px 16px;
            text-align: center;
        }

        div[data-testid="stVerticalBlock"]:has(.statistics-page-marker) div[data-testid="stExpander"] {
            border: 1px solid var(--statistics-panel-border);
            border-radius: 8px;
            box-shadow: 0 1px 2px var(--statistics-shadow);
        }

        div[data-testid="stVerticalBlock"]:has(.statistics-page-marker) div[data-testid="stExpander"] summary {
            color: var(--statistics-page-title);
            font-weight: 600;
        }

        @media (max-width: 760px) {
            .statistics-panel {
                padding: 14px;
            }

            .statistics-pie-layout {
                grid-template-columns: 1fr;
            }

            .statistics-pie {
                margin: 0 auto;
            }

            .statistics-bar-row {
                grid-template-columns: 1fr;
                gap: 6px;
            }

            .statistics-value {
                text-align: left;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _format_number(value) -> str:
    try:
        return f"{int(value):,}".replace(",", ".")
    except (TypeError, ValueError):
        return "0"


def _chart_type_label(chart_type: str) -> str:
    return CHART_TYPE_LABELS.get(chart_type, chart_type)


def _format_mb(value) -> str:
    try:
        return f"{float(value):.2f}".replace(".", ",")
    except (TypeError, ValueError):
        return "0,00"


def _format_widget_value(value, unit: str | None = None) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "-"

    if number.is_integer():
        formatted = f"{int(number):,}".replace(",", ".")
    else:
        formatted = (
            f"{number:,.2f}"
            .replace(",", "X")
            .replace(".", ",")
            .replace("X", ".")
        )

    return f"{formatted} {unit}" if unit else formatted


def _saved_ai_widgets() -> list[dict]:
    widgets = st.session_state.setdefault(STATISTICS_AI_WIDGETS_KEY, [])
    if not isinstance(widgets, list):
        widgets = []
        st.session_state[STATISTICS_AI_WIDGETS_KEY] = widgets
    return widgets


def _add_ai_widget(widget: dict):
    saved_widget = dict(widget)
    saved_widget.setdefault("id", str(uuid4()))
    _saved_ai_widgets().append(saved_widget)


def _remove_ai_widget(widget_id: str):
    st.session_state[STATISTICS_AI_WIDGETS_KEY] = [
        widget
        for widget in _saved_ai_widgets()
        if str(widget.get("id")) != widget_id
    ]


def _refresh_ai_widget(widget: dict) -> dict:
    refreshed = render_statistic_widget(widget)
    if not refreshed:
        return widget

    refreshed["id"] = widget.get("id") or refreshed.get("id")
    return refreshed


def _visible_widget_description(widget: dict) -> str:
    description = str(widget.get("description") or "").strip()
    if description.startswith("Erstellt aus deiner Anfrage:"):
        return ""
    return description


def _render_ai_widget(widget: dict, key_prefix: str, allow_delete: bool = False):
    title = str(widget.get("title") or "Statistik")
    description = _visible_widget_description(widget)
    widget_type = str(widget.get("widget_type") or "bar")
    data = widget.get("data") if isinstance(widget.get("data"), list) else []
    value = widget.get("value")
    unit = widget.get("unit")
    note = str(widget.get("note") or "")

    if widget_type == "pie" and data:
        if description:
            st.caption(description)

        chart_data = [
            {
                "Label": str(item.get("label") or "-"),
                "Wert": _number(item.get("value")),
            }
            for item in data
        ]
        chart_unit = unit or str(data[0].get("unit") or "")
        _render_pie_chart(
            chart_data,
            title,
            "Label",
            "Wert",
            "",
            suffix=chart_unit,
        )

        if note:
            st.caption(note)

        if allow_delete and widget.get("id"):
            if st.button(
                "Statistik entfernen",
                key=f"{key_prefix}_delete_{widget['id']}",
                use_container_width=True,
            ):
                _remove_ai_widget(str(widget["id"]))
                st.rerun()
        return

    st.markdown(f"**{title}**")
    if description:
        st.caption(description)

    if widget_type == "metric":
        st.metric("Wert", _format_widget_value(value, unit))
    elif not data:
        st.caption("Keine Daten vorhanden")
    elif widget_type == "list":
        for item in data:
            label = str(item.get("label") or "-")
            visible_value = _format_widget_value(item.get("value"), item.get("unit"))
            st.write(f"{label}: {visible_value}")
    else:
        values = []
        for item in data:
            try:
                values.append(float(item.get("value") or 0))
            except (TypeError, ValueError):
                values.append(0)

        max_value = max(values or [0])
        for item, raw_value in zip(data, values):
            label = str(item.get("label") or "-")
            visible_value = _format_widget_value(raw_value, item.get("unit"))
            progress = 0 if max_value <= 0 else min(max(raw_value / max_value, 0), 1)
            st.caption(f"{label} · {visible_value}")
            st.progress(progress)

    if note:
        st.caption(note)

    if allow_delete and widget.get("id"):
        if st.button(
            "Statistik entfernen",
            key=f"{key_prefix}_delete_{widget['id']}",
            use_container_width=True,
        ):
            _remove_ai_widget(str(widget["id"]))
            st.rerun()


def _render_ai_statistics_widgets():
    st.markdown("### KI-Statistiken")

    widgets = _saved_ai_widgets()
    if widgets:
        for row_start in range(0, len(widgets), 2):
            cols = st.columns(2)
            for index, (col, widget) in enumerate(
                zip(cols, widgets[row_start : row_start + 2]),
                start=row_start,
            ):
                with col:
                    widget = _refresh_ai_widget(widget)
                    widgets[index] = widget
                    _render_ai_widget(
                        widget,
                        f"statistics_ai_widget_{index}",
                        allow_delete=True,
                    )
    else:
        st.caption("Noch keine KI-Statistiken hinzugefügt.")

    st.markdown(
        '<span class="statistics-ai-create-marker"></span>',
        unsafe_allow_html=True,
    )
    st.markdown("#### Neue KI-Statistik erstellen")
    prompt = st.text_input(
        "Welche Statistik möchtest du?",
        key="statistics_ai_widget_prompt",
        placeholder="z. B. Zeig mir die größten Dateien oder Uploads pro Tag",
    )
    widget_type_label = st.selectbox(
        "Darstellung",
        options=list(AI_WIDGET_TYPE_OPTIONS.keys()),
        key="statistics_ai_widget_type",
    )

    if st.button("Mit KI erstellen", key="statistics_ai_widget_generate"):
        if not prompt.strip():
            st.warning("Gib kurz ein, welche Statistik du möchtest.")
        else:
            with st.status("Statistik wird erstellt...", expanded=True) as status:
                suggestion = suggest_statistic_widget(
                    prompt.strip(),
                    widget_type=AI_WIDGET_TYPE_OPTIONS[widget_type_label],
                )
                if suggestion:
                    st.session_state["statistics_ai_widget_suggestion"] = suggestion
                    status.update(
                        label="Statistik wurde erstellt.",
                        state="complete",
                        expanded=False,
                    )
                else:
                    status.update(
                        label="Die Statistik konnte nicht erstellt werden.",
                        state="error",
                        expanded=True,
                    )
                    st.error("Die Statistik konnte nicht erstellt werden.")

    suggestion = st.session_state.get("statistics_ai_widget_suggestion")
    if suggestion:
        message = suggestion.get("message")
        if message:
            st.info(message)

        widget = suggestion.get("widget") or {}
        st.markdown("#### Vorschau")
        _render_ai_widget(widget, "statistics_preview_ai_widget")

        if st.button("Zu Statistiken hinzufügen", key="statistics_ai_widget_save"):
            _add_ai_widget(widget)
            st.session_state.pop("statistics_ai_widget_suggestion", None)
            st.rerun()


def _number(value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _value(item: dict[str, Any], *keys: str, default=None):
    for key in keys:
        if key in item and item[key] is not None:
            return item[key]
    return default


def _file_type_label(value: Any) -> str:
    text = str(value or "Unbekannt").strip()
    if not text:
        return "Unbekannt"

    if text in CONTENT_TYPE_LABELS:
        return CONTENT_TYPE_LABELS[text]

    if "/" in text:
        subtype = text.rsplit("/", 1)[-1]
        if "wordprocessingml.document" in subtype:
            return "DOCX"
        return subtype.upper()

    return text.lstrip(".").upper()


def _file_size_mb(item: dict[str, Any]) -> float:
    size_mb = _value(
        item,
        "total_size_mb",
        "size_mb",
        "storage_mb",
        "speicher_mb",
    )
    if size_mb is not None:
        return _number(size_mb)

    size_bytes = _value(
        item,
        "total_size_bytes",
        "size_bytes",
        "storage_bytes",
        default=0,
    )
    return round(_number(size_bytes) / (1024 * 1024), 2)


def _normalize_count_items(
    items: list[dict[str, Any]],
    label_name: str,
    *label_keys: str,
) -> list[dict[str, Any]]:
    result = []
    for item in items:
        label = _value(item, *label_keys)
        count = _value(item, "count", "total", "amount", "anzahl", default=0)
        if label is not None:
            result.append({label_name: str(label), "Anzahl": count})
    return result


def _top_items_with_other(
    data: list[dict[str, Any]],
    label_key: str,
    value_key: str,
    limit: int = TOP_CHART_ITEMS,
    weight_key: str | None = None,
) -> list[dict[str, Any]]:
    items = [
        {**item, value_key: _number(item.get(value_key))}
        for item in data
        if item.get(label_key) is not None
    ]
    if len(items) <= limit:
        return items

    sorted_items = sorted(
        items,
        key=lambda item: _number(item.get(value_key)),
        reverse=True,
    )
    top_items = sorted_items[:limit]
    other_items = sorted_items[limit:]

    if weight_key:
        other_weight = sum(_number(item.get(weight_key)) for item in other_items)
        other_value = (
            sum(
                _number(item.get(value_key)) * _number(item.get(weight_key))
                for item in other_items
            )
            / other_weight
            if other_weight > 0
            else 0
        )
    else:
        other_value = sum(_number(item.get(value_key)) for item in other_items)

    if other_value > 0:
        top_items.append({label_key: OTHER_CHART_LABEL, value_key: other_value})

    return top_items


def _render_empty(endpoint: str):
    return


def _selected_statistic_keys() -> list[str]:
    selected = st.session_state.setdefault(
        "selected_statistics",
        DEFAULT_STATISTICS,
    )
    return [key for key in selected if key in STATISTIC_SECTIONS]


def _render_visibility_controls() -> tuple[dict[str, bool], dict[str, str]]:
    selected_keys = set(_selected_statistic_keys())
    old_chart_type = st.session_state.get("statistics_chart_type", BAR_CHART)

    for key in STATISTIC_SECTIONS:
        st.session_state.setdefault(f"statistics_visible_{key}", key in selected_keys)
        st.session_state.setdefault(f"statistics_chart_{key}", old_chart_type)

    visible = {}
    chart_types = {}

    with st.expander("Ansicht anpassen", expanded=False):
        header_col, chart_col = st.columns([2, 1.2])
        with header_col:
            st.caption("Statistik")
        with chart_col:
            st.caption("Darstellung")

        for key, label in STATISTIC_SECTIONS.items():
            label_col, chart_select_col = st.columns([2, 1.2])
            with label_col:
                visible[key] = st.checkbox(label, key=f"statistics_visible_{key}")
            with chart_select_col:
                chart_types[key] = st.selectbox(
                    f"Darstellung {label}",
                    options=[BAR_CHART, PIE_CHART],
                    key=f"statistics_chart_{key}",
                    label_visibility="collapsed",
                    disabled=not visible[key],
                )

    st.session_state.selected_statistics = [
        key for key, is_visible in visible.items() if is_visible
    ]

    return visible, chart_types


def _render_empty_panel(title: str):
    st.markdown(
        f'<div class="statistics-panel">'
        f'<div class="statistics-panel-header">'
        f'<div class="statistics-panel-title">{escape(title)}</div>'
        f"</div>"
        f'<div class="statistics-empty">Keine Daten vorhanden</div>'
        f"</div>",
        unsafe_allow_html=True,
    )


def _render_bar_chart(
    data: list[dict[str, Any]],
    title: str,
    label_key: str,
    value_key: str,
    empty_endpoint: str,
    color: str,
    suffix: str = "",
):
    if not data:
        _render_empty_panel(title)
        return

    max_value = max((_number(item.get(value_key)) for item in data), default=0)
    if max_value <= 0:
        _render_empty_panel(title)
        return

    rows = []
    for item in data:
        label = escape(str(item.get(label_key, "-")))
        value = _number(item.get(value_key))
        width = max(4, round((value / max_value) * 100, 1))
        visible_value = f"{_format_mb(value)} {suffix}" if suffix else _format_number(value)

        rows.append(
            f'<div class="statistics-bar-row">'
            f'<div class="statistics-bar-label">{label}</div>'
            f'<div class="statistics-bar-track">'
            f'<div class="statistics-bar-fill" style="width:{width}%;background:{color};"></div>'
            f"</div>"
            f'<div class="statistics-value">{visible_value}</div>'
            f"</div>"
        )

    st.markdown(
        f'<div class="statistics-panel">'
        f'<div class="statistics-panel-header">'
        f'<div class="statistics-panel-title">{escape(title)}</div>'
        f'<div class="statistics-panel-type">{_chart_type_label(BAR_CHART)}</div>'
        f"</div>"
        f"{''.join(rows)}</div>",
        unsafe_allow_html=True,
    )


def _render_pie_chart(
    data: list[dict[str, Any]],
    title: str,
    label_key: str,
    value_key: str,
    empty_endpoint: str,
    suffix: str = "",
):
    if not data:
        _render_empty_panel(title)
        return

    total = sum(_number(item.get(value_key)) for item in data)
    if total <= 0:
        _render_empty_panel(title)
        return

    start_angle = 0.0
    gradient_parts = []
    legend_rows = []

    for index, item in enumerate(data):
        label = escape(str(item.get(label_key, "-")))
        value = _number(item.get(value_key))
        end_angle = start_angle + (value / total * 360)
        color = CHART_COLORS[index % len(CHART_COLORS)]
        visible_value = f"{_format_mb(value)} {suffix}" if suffix else _format_number(value)
        percent = round(value / total * 100, 1)

        gradient_parts.append(f"{color} {start_angle:.1f}deg {end_angle:.1f}deg")
        legend_rows.append(
            f'<div class="statistics-legend-row">'
            f'<span class="statistics-dot" style="background:{color};"></span>'
            f'<span class="statistics-legend-label">{label}</span>'
            f'<span class="statistics-legend-value">{visible_value} - {percent}%</span>'
            f"</div>"
        )
        start_angle = end_angle

    st.markdown(
        f'<div class="statistics-panel">'
        f'<div class="statistics-panel-header">'
        f'<div class="statistics-panel-title">{escape(title)}</div>'
        f'<div class="statistics-panel-type">{_chart_type_label(PIE_CHART)}</div>'
        f"</div>"
        f'<div class="statistics-pie-layout">'
        f'<div class="statistics-pie" style="background:conic-gradient({", ".join(gradient_parts)});"></div>'
        f'<div>{"".join(legend_rows)}</div>'
        f"</div>"
        f"</div>",
        unsafe_allow_html=True,
    )


def _render_chart(
    data: list[dict[str, Any]],
    title: str,
    label_key: str,
    value_key: str,
    empty_endpoint: str,
    color: str,
    chart_type: str,
    suffix: str = "",
    other_weight_key: str | None = None,
):
    chart_data = _top_items_with_other(
        data,
        label_key,
        value_key,
        weight_key=other_weight_key,
    )

    if chart_type == PIE_CHART:
        _render_pie_chart(
            chart_data,
            title,
            label_key,
            value_key,
            empty_endpoint,
            suffix=suffix,
        )
        return

    _render_bar_chart(
        chart_data,
        title,
        label_key,
        value_key,
        empty_endpoint,
        color,
        suffix=suffix,
    )


def _render_file_type_chart(items: list[dict[str, Any]], chart_type: str):
    data = []
    for item in items:
        file_type = _value(
            item,
            "file_type",
            "type",
            "extension",
            "dateityp",
            "content_type",
        )
        count = _value(item, "count", "total", "amount", "anzahl", default=0)
        if file_type is not None:
            data.append({"Dateityp": _file_type_label(file_type), "Anzahl": count})

    _render_chart(
        data,
        "Dateitypen",
        "Dateityp",
        "Anzahl",
        "/api/files/stats",
        CHART_COLORS[0],
        chart_type,
    )


def _render_upload_chart(items: list[dict[str, Any]], chart_type: str):
    data = _normalize_count_items(
        items,
        "Datum",
        "period",
        "date",
        "day",
        "month",
        "datum",
    )
    _render_chart(
        data,
        "Hochladungen",
        "Datum",
        "Anzahl",
        "/api/files/stats",
        CHART_COLORS[1],
        chart_type,
    )


def _render_storage_chart(items: list[dict[str, Any]], chart_type: str):
    data = []
    for item in items:
        file_type = _value(
            item,
            "file_type",
            "type",
            "extension",
            "dateityp",
            "content_type",
        )
        if file_type is not None:
            data.append(
                {
                    "Dateityp": _file_type_label(file_type),
                    "Speicher MB": _file_size_mb(item),
                }
            )

    _render_chart(
        data,
        "Speicher nach Dateityp",
        "Dateityp",
        "Speicher MB",
        "/api/files/stats",
        CHART_COLORS[2],
        chart_type,
        suffix="MB",
    )


def _render_average_file_size_chart(items: list[dict[str, Any]], chart_type: str):
    data = []
    for item in items:
        file_type = _value(
            item,
            "file_type",
            "type",
            "extension",
            "dateityp",
            "content_type",
        )
        average_size_mb = _value(item, "average_size_mb", default=0)
        count = _value(item, "count", "total", "amount", "anzahl", default=0)
        if file_type is not None:
            data.append(
                {
                    "Dateityp": _file_type_label(file_type),
                    "Durchschnitt MB": average_size_mb,
                    "Anzahl Dateien": count,
                }
            )

    _render_chart(
        data,
        "Durchschnittliche Dateigröße",
        "Dateityp",
        "Durchschnitt MB",
        "/api/files/stats",
        CHART_COLORS[4],
        chart_type,
        suffix="MB",
        other_weight_key="Anzahl Dateien",
    )


def _render_tag_chart(items: list[dict[str, Any]], chart_type: str):
    data = _normalize_count_items(items, "Tag", "tag", "name", "label")
    _render_chart(
        data,
        "Tags",
        "Tag",
        "Anzahl",
        "/api/files/stats",
        CHART_COLORS[3],
        chart_type,
    )


def _render_tag_ratio_chart(items: list[dict[str, Any]], chart_type: str):
    data = _normalize_count_items(items, "Status", "status", "name", "label")
    _render_chart(
        data,
        "Getaggt vs. nicht getaggt",
        "Status",
        "Anzahl",
        "/api/files/stats",
        CHART_COLORS[0],
        chart_type,
    )


def render_statistics():
    _render_statistics_styles()
    st.markdown('<span class="statistics-page-marker"></span>', unsafe_allow_html=True)
    st.markdown(
        '<div class="statistics-header">'
        '<div class="statistics-title">Statistiken</div>'
        "</div>",
        unsafe_allow_html=True,
    )

    _render_ai_statistics_widgets()
