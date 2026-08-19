from datetime import datetime
from io import BytesIO
import logging
import fitz
from typing import Optional, cast
from PyPDF2.types import OutlineType
import exifread
import pdfplumber
from docx import Document
from fastapi import Request
from PIL import Image
from PyPDF2 import PdfReader

from common.base.metadata import (
    MetadataType,
    DocxMetadata,
    ImageMetadata,
    PDFMetadata,
    TypeMetadata,
)
from common.base.types import is_docx, is_image, is_pdf


class MetadataService:

    def __init__(
        self,
        logger: logging.Logger,
    ):
        """
        Initialisiert den MetadataService für die analyse von Bild und Text Dateien.
        """

        self.logger = logger

    async def extract_metadata(
        self, file_content: bytes, content_type: str
    ) -> Optional[TypeMetadata]:
        """
        Extrahiere Metadaten aus einer Datei basierend auf ihrem Typ.
        """

        metadata = None

        if is_image(content_type):
            metadata = self.extract_image_metadata(file_content)

        elif is_pdf(content_type):
            metadata = self.extract_pdf_metadata(file_content)

        elif is_docx(content_type):
            metadata = self.extract_docx_metadata(file_content)

        if metadata is None:
            self.logger.info("Metadaten konnten nicht gelesen werden.")

        return metadata

    def extract_image_metadata(self, file_content: bytes) -> ImageMetadata:
        """
        Extrahiert grundlegende Bildinfos (Pillow) und Kamera-Daten (ExifRead).
        """

        metadata = ImageMetadata(metadata_type=MetadataType.IMAGE)

        try:
            # 2. Grundlegende Bildinfos mit Pillow

            img = Image.open(BytesIO(file_content))

            metadata.width = img.width
            metadata.height = img.height
            metadata.format = img.format

            dpi_info = img.info.get("dpi")

            if dpi_info and isinstance(dpi_info, tuple):
                metadata.dpi = int(dpi_info[0])

        except Exception as e:
            self.logger.warning(
                f"[Image Extract] Fehler beim Lesen der Basis-Bilddaten (Pillow): {e}",exc_info=True
            )

        if metadata.format and metadata.format.upper() != "PNG":
            try:
                tags = exifread.process_file(BytesIO(file_content), details=False)

                for tag_name, tag_value in tags.items():
                    if tag_name in ("JPEGThumbnail", "TIFFThumbnail", "EXIF MakerNote"):
                        continue

                    val_str = str(tag_value).strip()

                    if tag_name == "Image Make":
                        metadata.camera_make = val_str
                    elif tag_name == "Image Model":
                        metadata.camera_model = val_str
                    elif tag_name == "EXIF ExposureTime":
                        metadata.exposure_time = val_str
                    elif tag_name == "EXIF ISOSpeedRatings":
                        try:
                            metadata.iso = int(val_str)
                        except ValueError:
                            pass
                    elif tag_name == "EXIF FNumber":
                        metadata.f_number = val_str

            except Exception as e:
                self.logger.warning(
                    f"[Image Extract] Fehler beim Lesen der EXIF-Daten (exifread): {e}",
                    exc_info=True
                )

        return metadata

    def extract_pdf_metadata(self, file_content: bytes) -> PDFMetadata:
        """
        Extrahiert Metadaten aus PDF Dateien und speichert diese in ein geeignete Metadaten strukur.
        """

        metadata = PDFMetadata(metadata_type=MetadataType.PDF)

        try:
            pdf = PdfReader(BytesIO(file_content))
            doc_info = pdf.metadata

            if doc_info:
                metadata.title = doc_info.get("/Title", "")
                metadata.author = doc_info.get("/Author", "")
                metadata.creator = doc_info.get("/Creator", "")
                metadata.producer = doc_info.get("/Producer", "")
                metadata.page_count = len(pdf.pages)

                created = doc_info.get("/CreationDate")
                modified = doc_info.get("/ModDate")

                if created:
                    metadata.doc_created_at = self._parse_pdf_date(created)
                if modified:
                    metadata.doc_modified_at = self._parse_pdf_date(modified)

                metadata.page_count = len(pdf.pages)

                if hasattr(pdf, "pdf_header"):
                    metadata.pdf_version = pdf.pdf_header.replace("%PDF-", "")

        except Exception as e:
            self.logger.warning(
                f"[PDF Extract - PyPDF] Fehler beim Lesen der Basis-Metadaten: {e}", exc_info=True
            )

        # ── 2. Strukturelle Inhaltsdaten (pdfplumber) ─────────────────────────

        try:
            with pdfplumber.open(BytesIO(file_content)) as plumber_pdf:
                pages_text = []
                total_words = 0
                page_sizes = []

                for page in plumber_pdf.pages:
                    text = page.extract_text() or ""
                    total_words += len(text.split())
                    page_sizes.append(
                        {
                            "width": round(page.width, 2),
                            "height": round(page.height, 2),
                        }
                    )
                    pages_text.append(text)

                # full_text = "\n\n".join(t for t in pages_text if t)
                # metadata.text_content = full_text or None

                # Seitengröße aus erster Seite als lesbaren String
                if page_sizes:
                    s = page_sizes[0]
                    metadata.page_size = f"{s['width']}x{s['height']} pt"

                # Sprache aus Volltext schätzen
                # if full_text.strip():
                #     metadata.language = self._detect_language(full_text[:2000])

        except Exception as e:
            self.logger.warning(
                f"[PDF Extract - pdfplumber] Fehler bei der strukturellen Inhaltsanalyse: {e}", exc_info=True
            )

            # ── 3. Erweiterte Struktur (pymupdf) ──────────────────────────────────
        try:
            fitz_doc: fitz.Document = fitz.open(stream=file_content, filetype="pdf")

            # PDF-Version
            if not metadata.pdf_version:
                version = getattr(fitz_doc, "pdf_version", None)
                if version:
                    metadata.pdf_version = ".".join(map(str, version))

            fitz_meta = fitz_doc.metadata
            if fitz_meta:
                if not metadata.title:
                    metadata.title = fitz_meta.get("title") or None
                if not metadata.author:
                    metadata.author = fitz_meta.get("author") or None
                if not metadata.producer:
                    metadata.producer = fitz_meta.get("producer") or None
                if not metadata.creator:
                    metadata.creator = fitz_meta.get("creator") or None
                metadata.creator_version = fitz_meta.get("creator") or None

                if not metadata.doc_created_at:
                    created = fitz_meta.get("creationDate")
                    if created:
                        metadata.doc_created_at = self._parse_pdf_date(created)

                if not metadata.doc_modified_at:
                    modified = fitz_meta.get("modDate")
                    if modified:
                        metadata.doc_modified_at = self._parse_pdf_date(modified)
            fitz_doc.close()

        except Exception as e:
            self.logger.warning(
                f"[PDF Extract - PyMuPDF] Fehler beim Lesen der erweiterten Metadaten: {e}", exc_info=True
            )

        return metadata

    def extract_docx_metadata(self, file_content: bytes) -> DocxMetadata:
        """
        Extrahiert strukturelle und inhaltliche Metadaten aus einer Word-Datei (.docx).
        """

        metadata = DocxMetadata(metadata_type=MetadataType.DOCX)

        try:
            doc = Document(BytesIO(file_content))
            props = doc.core_properties

            metadata.title = props.title if props.title else None
            metadata.author = props.author if props.author else None
            metadata.category = props.category if props.category else None
            metadata.description = props.comments if props.comments else None
            metadata.doc_created_at = props.created
            metadata.doc_modified_at = props.modified
            metadata.paragraph_count = len(doc.paragraphs)
            metadata.table_count = len(doc.tables)

            image_count = 0
            has_comments = False
            has_macros = False

            for rel in doc.part.rels.values():
                rel_type = rel.reltype

                if "image" in rel_type:
                    image_count += 1
                elif "comments" in rel_type:
                    has_comments = True
                elif "vbaProject" in rel_type:
                    has_macros = True

            metadata.image_count = image_count
            metadata.has_comments = has_comments
            metadata.has_macros = has_macros

        except Exception as e:
            self.logger.warning(
                f"[DOCX Extract] Fehler beim Lesen der Word-Metadaten (python-docx): {e}", exc_info=True
            )

        return metadata

    def _get_outline_depth(self, outline: OutlineType, depth: int = 0) -> int:
        if not outline:
            return depth

        max_depth = depth

        for item in outline:
            if isinstance(item, (list, tuple)):
                safe_item = cast(OutlineType, item)
                max_depth = max(
                    max_depth, self._get_outline_depth(safe_item, depth + 1)
                )

        return max_depth

    def _parse_pdf_date(self, date_str: str) -> Optional[datetime]:
        """Parst PDF-Datumsformat: D:20220101120000+01'00'"""
        try:
            import re

            match = re.match(
                r"D:(\d{4})(\d{2})(\d{2})(\d{2})?(\d{2})?(\d{2})?", date_str
            )
            if match:
                parts = [int(p) for p in match.groups() if p is not None]
                # Auffüllen auf 6 Werte (Jahr, Monat, Tag, Stunde, Minute, Sekunde)
                parts += [1, 1, 0, 0, 0]

                return datetime(
                    year=parts[0],
                    month=parts[1],
                    day=parts[2],
                    hour=parts[3],
                    minute=parts[4],
                    second=parts[5],
                )
        except Exception:
            pass
        return None

    def _detect_language(self, text: str) -> Optional[str]:
        """Einfache Spracherkennung anhand häufiger Wörter."""
        text_lower = text.lower()
        de_words = [
            "der",
            "die",
            "das",
            "und",
            "ist",
            "mit",
            "für",
            "auf",
            "ein",
            "nicht",
        ]
        en_words = [
            "the",
            "and",
            "for",
            "with",
            "this",
            "that",
            "from",
            "are",
            "was",
            "have",
        ]

        de_count = sum(f" {w} " in text_lower for w in de_words)
        en_count = sum(f" {w} " in text_lower for w in en_words)

        if de_count == 0 and en_count == 0:
            return None
        return "de" if de_count >= en_count else "en"


def get_metadata_service(request: Request) -> MetadataService:
    return request.app.state.metadata_service
