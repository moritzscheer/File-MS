import streamlit as st


def load_css():
    st.markdown(
        """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;600&family=IBM+Plex+Sans:wght@300;400;500;600;700&display=swap');

    :root {
        --app-bg: #f6f8fc;
        --app-surface: #ffffff;
        --app-surface-raised: #eef4ff;
        --app-border: #d7dfec;
        --app-border-strong: #2563eb;
        --app-text: #172033;
        --app-muted: #5f6f85;
        --app-faint: #8a98aa;
        --app-accent: #2563eb;
        --app-accent-hover: #1d4ed8;
        --app-accent-soft: rgba(37, 99, 235, 0.1);
        --app-danger: #dc2626;
        --app-danger-soft: rgba(220, 38, 38, 0.09);
        --app-success: #16a34a;
        --app-radius: 12px;
        --chat-control-height: 58px;
    }

    html,
    body,
    [class*="css"],
    .stApp {
        font-family: 'IBM Plex Sans', sans-serif;
        color-scheme: light;
        color: var(--app-text);
    }

    .stApp {
        background: var(--app-bg) !important;
    }

    #MainMenu,
    footer,
    header {
        visibility: hidden;
    }

    .block-container {
        max-width: 1400px;
        padding-top: 1.25rem;
        padding-bottom: 2.5rem;
    }

    h1,
    h2,
    h3,
    h4,
    h5,
    h6,
    p,
    label,
    span,
    div {
        color: inherit;
    }

    .app-hero {
        display: flex;
        justify-content: space-between;
        gap: 20px;
        align-items: center;
        margin: 0 0 1rem;
        padding: 22px 24px;
        border: 1px solid var(--app-border);
        border-radius: 18px;
        background: var(--app-surface);
    }

    .app-hero h1 {
        margin: 0;
        color: var(--app-text);
        font-size: clamp(2rem, 4vw, 3rem);
        font-weight: 700;
        line-height: 1.05;
    }

    .app-hero p {
        max-width: 680px;
        margin: 10px 0 0;
        color: var(--app-muted);
        font-size: 1rem;
    }

    .stTabs [data-baseweb="tab-list"] {
        gap: 4px;
        padding: 5px;
        border: 1px solid var(--app-border);
        border-radius: 14px;
        background: #eef3fb;
    }

    .stTabs [data-baseweb="tab"] {
        border-radius: 10px;
        color: var(--app-muted);
        font-family: 'IBM Plex Mono', monospace;
        font-size: 0.82rem;
        font-weight: 700;
        letter-spacing: 0.08em;
        padding-inline: 18px;
    }

    .stTabs [data-baseweb="tab"]:hover {
        color: var(--app-text);
        background: rgba(37, 99, 235, 0.08);
    }

    .stTabs [aria-selected="true"] {
        background: var(--app-accent-soft) !important;
        color: var(--app-accent-hover) !important;
    }

    .stat-card,
    .upload-hint {
        color: var(--app-text);
    }

    .stat-card {
        border: 1px solid var(--app-border);
        border-radius: var(--app-radius);
        padding: 18px;
        background: var(--app-surface);
    }

    .stat-value {
        color: var(--app-accent-hover);
        font-family: 'IBM Plex Mono', monospace;
        font-size: 1.8rem;
        font-weight: 700;
    }

    .stat-label {
        color: var(--app-muted);
        font-size: 0.76rem;
        font-weight: 600;
    }

    [data-testid="stChatMessageAvatarUser"],
    [data-testid="stChatMessageAvatarAssistant"] {
        display: none !important;
    }

    [data-testid="stChatMessage"] {
        display: flex !important;
        margin: 0;
        color: var(--app-text) !important;
        background: transparent !important;
    }

    [data-testid="stChatMessageContent"] [data-testid="stVerticalBlock"] {
        height: auto !important;
        min-height: auto !important;
    }

    [data-testid="stChatMessageContent"] .stElementContainer {
        height: auto !important;
    }

    [aria-label="Chat message from user"] {
        display: inline-block !important;
        width: fit-content !important;
        max-width: max-content !important;
        margin: 0 0 0 auto !important;
        padding: 11px 15px !important;
        border: 1px solid rgba(37, 99, 235, 0.28) !important;
        border-radius: 14px 14px 4px 14px !important;
        color: var(--app-text) !important;
        background: rgba(37, 99, 235, 0.1) !important;
    }

    [aria-label="Chat message from assistant"] {
        width: 100%;
        margin-right: 20% !important;
        padding: 11px 15px !important;
        border: 1px solid var(--app-border) !important;
        border-radius: 14px 14px 14px 4px !important;
        background: var(--app-surface) !important;
    }

    .chat-source-card-marker,
    .document-card-marker,
    .delete-zone-marker,
    .chat-clear-button-marker {
        display: none;
    }

    div[data-testid="stElementContainer"]:has(.chat-clear-button-marker) {
        display: none !important;
        height: 0 !important;
        margin: 0 !important;
        padding: 0 !important;
    }

    div[data-testid="stColumn"] > div[data-testid="stVerticalBlock"]:has(.chat-source-card-marker) div[data-testid="stButton"] button {
        min-height: 58px;
        padding: 8px 10px;
        border: 1px solid var(--app-border);
        border-radius: var(--app-radius);
        color: var(--app-text);
        background: var(--app-surface);
        text-align: left;
        white-space: pre-line;
    }

    div[data-testid="stColumn"] > div[data-testid="stVerticalBlock"]:has(.chat-source-card-marker) div[data-testid="stButton"] button:hover {
        border-color: var(--app-border-strong);
        color: var(--app-text);
        background: var(--app-surface-raised);
    }

    div[data-testid="stColumn"] > div[data-testid="stVerticalBlock"]:has(.chat-source-card-marker) div[data-testid="stButton"] button p {
        font-size: 0.78rem;
        line-height: 1.3;
        overflow-wrap: anywhere;
    }

    div[data-testid="stColumn"] > div[data-testid="stVerticalBlock"]:has(.document-card-marker) div[data-testid="stButton"] button {
        display: flex !important;
        flex-direction: column !important;
        align-items: center !important;
        justify-content: flex-start !important;
        height: auto !important;
        min-height: 182px !important;
        width: 100% !important;
        padding: 14px 16px !important;
        border: 1px solid var(--app-border) !important;
        border-radius: var(--app-radius) !important;
        color: var(--app-text) !important;
        background: var(--app-surface) !important;
        text-align: center !important;
        white-space: pre-line !important;
        transition: background 0.15s ease, border-color 0.15s ease;
    }

    div[data-testid="stColumn"] > div[data-testid="stVerticalBlock"]:has(.document-card-marker) div[data-testid="stButton"] button:hover {
        border-color: var(--app-border-strong);
        color: var(--app-text);
        background: var(--app-surface-raised);
    }

    div[data-testid="stColumn"] > div[data-testid="stVerticalBlock"]:has(.document-card-marker) div[data-testid="stButton"] button p {
        width: 100%;
        margin: 0;
        color: var(--app-text);
        font-size: 0.94rem;
        font-weight: 560;
        line-height: 1.18;
        overflow-wrap: anywhere;
        text-align: center;
        white-space: pre-line;
    }

    div[data-testid="stColumn"] > div[data-testid="stVerticalBlock"]:has(.document-card-marker) div[data-testid="stButton"] [data-testid="stMarkdownContainer"] {
        width: 100%;
    }

    div[data-testid="stToast"] {
        border: 1px solid rgba(22, 163, 74, 0.28) !important;
        color: #14532d !important;
        background: #ecfdf3 !important;
    }

    div[data-testid="stToast"] * {
        color: #14532d !important;
    }

    div[data-testid="stVerticalBlock"]:has(.delete-zone-marker) div[data-testid="stExpander"] {
        border: 1px solid rgba(244, 63, 94, 0.55);
        border-left: 4px solid var(--app-danger);
        border-radius: var(--app-radius);
        background: var(--app-danger-soft);
    }

    div[data-testid="stVerticalBlock"]:has(.delete-zone-marker) div[data-testid="stExpander"] div[data-testid="stButton"] button {
        border-color: rgba(244, 63, 94, 0.55);
        color: #7f1d1d;
        background: #fff1f2;
    }

    div[data-testid="stVerticalBlock"]:has(.delete-zone-marker) div[data-testid="stExpander"] div[data-testid="stButton"] button:hover {
        color: #7f1d1d;
        background: #ffe4e6;
    }

    .upload-hint {
        padding: 2rem;
        border: 2px dashed var(--app-border);
        border-radius: var(--app-radius);
        color: var(--app-muted);
        background: var(--app-surface);
        text-align: center;
    }

    [data-testid="stFileUploaderDropzone"] {
        border-color: var(--app-border) !important;
        border-radius: var(--app-radius) !important;
        background: var(--app-surface) !important;
    }

    [data-testid="stFileUploaderFile"] {
        color: var(--app-text) !important;
    }

    [data-testid="stFileUploaderFile"] svg,
    [data-testid="stFileUploaderFile"] [data-testid="stIconMaterial"] {
        display: inline-flex !important;
        color: var(--app-accent) !important;
    }

    [data-testid="stFileUploaderFile"] button {
        display: inline-flex !important;
        align-items: center !important;
        justify-content: center !important;
        min-height: 32px !important;
        min-width: 32px !important;
        width: 32px !important;
        height: 32px !important;
        padding: 0 !important;
        border: 0 !important;
        border-radius: 999px !important;
        color: var(--app-muted) !important;
        background: transparent !important;
        box-shadow: none !important;
    }

    [data-testid="stFileUploaderFile"] button:hover {
        color: var(--app-text) !important;
        background: var(--app-surface-raised) !important;
    }

    [data-testid="stFileUploaderFile"] button::after {
        content: none !important;
        display: none !important;
    }

    [data-testid="stFileUploaderFile"] button [data-testid="stIconMaterial"],
    [data-testid="stFileUploaderFile"] button svg {
        color: currentColor !important;
    }

    [data-testid="stFileUploaderDropzone"] button:has([data-testid="stMarkdownContainer"]) {
        position: relative !important;
        display: inline-flex !important;
        align-items: center !important;
        justify-content: center !important;
        min-height: 42px !important;
        min-width: 118px !important;
        padding: 0.45rem 1.1rem !important;
        border: 1px solid var(--app-border) !important;
        border-radius: var(--app-radius) !important;
        color: var(--app-text) !important;
        background: var(--app-surface) !important;
        box-shadow: none !important;
        font-weight: 400 !important;
        text-align: center !important;
        transition: border-color 0.15s ease, background 0.15s ease;
    }

    [data-testid="stFileUploaderDropzone"] button:has([data-testid="stMarkdownContainer"]):hover {
        border-color: var(--app-border-strong) !important;
        color: var(--app-text) !important;
        background: var(--app-surface-raised) !important;
    }

    [data-testid="stFileUploaderDropzone"] button:has([data-testid="stMarkdownContainer"]) [data-testid="stIconMaterial"],
    [data-testid="stFileUploaderDropzone"] button:has([data-testid="stMarkdownContainer"]) [data-testid="stMarkdownContainer"],
    div[data-testid="stFileUploaderDropzoneInstructions"] {
        display: none !important;
    }

    [data-testid="stFileUploaderDropzone"] button:has([data-testid="stMarkdownContainer"])::after {
        content: "Hochladen";
        position: absolute;
        inset: 0;
        display: flex;
        align-items: center;
        justify-content: center;
        width: auto;
        font-family: 'IBM Plex Sans', sans-serif;
        font-weight: 400;
        text-align: center;
    }

    [data-testid="stFileUploaderDropzone"]::after {
        content: "Max. 200 MB pro Datei • PDF, DOC, DOCX, PNG, JPG, JPEG, BNP, TIF, TIFF, ZIP";
        display: block;
        margin-top: 0.75rem;
        color: var(--app-muted);
        font-size: 0.82rem;
        text-align: center;
    }

    .stTextInput > div,
    .stTextInput > div > div,
    .stTextArea > div,
    .stTextArea > div > div,
    .stSelectbox > div,
    .stSelectbox > div > div,
    .stMultiSelect > div,
    .stMultiSelect > div > div,
    div[data-baseweb="input"],
    div[data-baseweb="input"] > div,
    div[data-baseweb="base-input"],
    div[data-baseweb="textarea"],
    div[data-baseweb="textarea"] > div,
    div[data-baseweb="select"] {
        border: 0 !important;
        box-shadow: none !important;
        background: transparent !important;
    }

    .stTextInput input,
    .stTextArea textarea,
    div[data-baseweb="input"] input,
    div[data-baseweb="textarea"] textarea,
    div[data-baseweb="select"] > div {
        border: 1px solid var(--app-border) !important;
        border-radius: var(--app-radius) !important;
        color: var(--app-text) !important;
        background: var(--app-surface) !important;
        box-shadow: none !important;
    }

    .stTextInput input:focus,
    .stTextArea textarea:focus,
    div[data-baseweb="input"] input:focus,
    div[data-baseweb="textarea"] textarea:focus,
    div[data-baseweb="select"] > div:focus-within {
        border-color: var(--app-border-strong) !important;
        box-shadow: 0 0 0 2px var(--app-accent-soft) !important;
    }

    input::placeholder,
    textarea::placeholder {
        color: var(--app-faint) !important;
        opacity: 1 !important;
    }

    .stSelectbox [aria-live],
    .stMultiSelect [aria-live],
    [data-testid="InputInstructions"] [data-testid="stMarkdownContainer"]:first-child,
    [data-testid="InputInstructions"] > div:first-child,
    [data-testid="InputInstructions"] > span:first-child,
    [data-baseweb="select"] [aria-live],
    [data-baseweb="select"] [role="status"],
    [data-baseweb="select"] [aria-atomic="true"],
    [data-baseweb="select"] [id*="hint"],
    [data-baseweb="select"] [id*="a11y"] {
        display: none !important;
        visibility: hidden !important;
        width: 0 !important;
        height: 0 !important;
        overflow: hidden !important;
    }

    div[data-testid="stButton"] button,
    div[data-testid="stDownloadButton"] button,
    [data-testid="stPopover"] button {
        min-height: 42px;
        border: 1px solid var(--app-border) !important;
        border-radius: var(--app-radius) !important;
        color: var(--app-text) !important;
        background: var(--app-surface) !important;
        transition: border-color 0.15s ease, background 0.15s ease;
    }

    div[data-testid="stButton"] button:hover,
    div[data-testid="stDownloadButton"] button:hover,
    [data-testid="stPopover"] button:hover {
        border-color: var(--app-border-strong) !important;
        color: var(--app-text) !important;
        background: var(--app-surface-raised) !important;
    }

    button[kind="primary"],
    [data-testid="stBaseButton-primary"] {
        border-color: var(--app-border-strong) !important;
        color: #ffffff !important;
        background: var(--app-accent) !important;
        box-shadow: 0 8px 18px rgba(37, 99, 235, 0.18);
        font-weight: 700;
        min-height: 42px !important;
    }

    button[kind="primary"]:hover,
    [data-testid="stBaseButton-primary"]:hover {
        border-color: var(--app-accent-hover) !important;
        color: #ffffff !important;
        background: var(--app-accent-hover) !important;
    }

    button[kind="primary"] p,
    [data-testid="stBaseButton-primary"] p {
        color: #ffffff !important;
    }

    [data-testid="stChatInput"] {
        min-height: var(--chat-control-height) !important;
        height: var(--chat-control-height) !important;
        margin: 0 !important;
        border-radius: 16px;
    }

    [data-testid="stChatInput"] div {
        border: 0 !important;
        box-shadow: none !important;
        background: transparent !important;
    }

    [data-testid="stChatInput"] > div {
        display: flex !important;
        align-items: center !important;
        min-height: var(--chat-control-height) !important;
        height: var(--chat-control-height) !important;
        border: 1px solid var(--app-border) !important;
        border-radius: 16px !important;
        padding: 0 12px !important;
        box-shadow: none !important;
        background: var(--app-surface) !important;
    }

    [data-testid="stChatInput"] div[data-baseweb="textarea"],
    [data-testid="stChatInput"] div[data-baseweb="textarea"] > div {
        display: flex !important;
        align-items: center !important;
        min-height: calc(var(--chat-control-height) - 2px) !important;
        height: calc(var(--chat-control-height) - 2px) !important;
        border: 0 !important;
        box-shadow: none !important;
        background: transparent !important;
    }

    [data-testid="stChatInput"] div[data-baseweb="textarea"] textarea {
        min-height: 24px !important;
        height: 24px !important;
        padding: 0 46px 0 2px !important;
        border: 0 !important;
        box-shadow: none !important;
        line-height: 24px !important;
        text-align: left !important;
        color: var(--app-text) !important;
        background: transparent !important;
        resize: none !important;
    }

    [data-testid="stChatInput"] textarea::placeholder {
        text-align: left !important;
    }

    div[data-testid="stVerticalBlock"]:has(.chat-clear-button-marker) div[data-testid="stButton"] button {
        min-height: var(--chat-control-height) !important;
        height: var(--chat-control-height) !important;
        border-radius: 16px !important;
    }

    div[data-testid="stVerticalBlock"]:has(.chat-clear-button-marker) div[data-testid="stButton"] button p {
        line-height: 1.1;
    }

    div[data-testid="stExpander"] {
        border-color: var(--app-border) !important;
        border-radius: var(--app-radius) !important;
        background: var(--app-surface) !important;
    }

    ::-webkit-scrollbar {
        width: 8px;
        height: 8px;
    }

    ::-webkit-scrollbar-track {
        background: #e9eef7;
    }

    ::-webkit-scrollbar-thumb {
        border-radius: 999px;
        background: #c5cedc;
    }

    ::-webkit-scrollbar-thumb:hover {
        background: #aab6c8;
    }

    @media (max-width: 760px) {
        .app-hero {
            align-items: flex-start;
            flex-direction: column;
            padding: 20px;
        }

    }
    </style>
    """,
        unsafe_allow_html=True,
    )
