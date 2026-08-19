from pathlib import Path

SUPPORTED_FILE_EXTENSIONS = (
    "pdf",
    "doc",
    "docx",
    "png",
    "jpg",
    "jpeg",
    "bnp",
    "tif",
    "tiff",
    "zip",
)

FILE_TYPE_FILTERS = {
    "PDF": ["pdf"],
    "DOC/DOCX": ["doc", "docx"],
    "PNG": ["png"],
    "JPEG": ["jpg", "jpeg"],
    "BNP": ["bnp"],
    "TIFF": ["tif", "tiff"],
}

SUPPORTED_MIME_TYPES = {
    "pdf": "application/pdf",
    "doc": "application/msword",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "zip": "application/zip",
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "bnp": "image/bmp",
    "tif": "image/tiff",
    "tiff": "image/tiff",
}

SUPPORTED_MIME_TYPES_ALIAS = {
    "application/x-zip-compressed": "application/zip",
    "application/x-compressed": "application/zip",
    "application/x-zip": "application/zip",
    "application/octet-stream": "application/zip",
}


def get_file_extension(filename: str | None) -> str:
    if not filename:
        return ""

    return Path(filename).suffix.lower().lstrip(".")


def is_supported_extension(extension: str | None) -> bool:
    if not extension:
        return False

    return extension.lower().lstrip(".") in SUPPORTED_FILE_EXTENSIONS


def get_content_type(filename: str | None) -> str | None:
    if not filename:
        return None

    ext = get_file_extension(filename).lower()

    if not is_supported_extension(ext):
        return None

    content_type = SUPPORTED_MIME_TYPES.get(ext)

    if content_type is None:
        return None

    return SUPPORTED_MIME_TYPES_ALIAS.get(content_type, content_type)


def is_image(content_type: str) -> bool:
    return content_type.startswith("image/")


def is_pdf(content_type: str) -> bool:
    return content_type == "application/pdf"


def is_docx(content_type: str) -> bool:
    return (
        content_type
        == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )


def is_zip(content_type: str) -> bool:
    return content_type == "application/zip"
