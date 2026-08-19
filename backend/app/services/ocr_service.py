import logging
import time
from io import BytesIO
from typing import Optional, List

import cv2
import enchant
import fitz
import numpy as np
import pytesseract
from bson.objectid import ObjectId
from docx import Document as DocxDocument
from fastapi import Request
from motor.motor_asyncio import AsyncIOMotorGridFSBucket

from app.models.context import FileContent, Content
from app.models.file import DBFile
from common.base.types import is_docx, is_image, is_pdf


class OcrService:
    def __init__(
            self,
            logger: logging.Logger,
            gridfs: AsyncIOMotorGridFSBucket,
    ):
        """
        Initialisiert den OcrService analyse von Bild inhalten.
        """

        self.logger = logger
        self.gridfs = gridfs
        self.lang = enchant.Dict("en_US")

    async def extract_text(self, file: DBFile, file_content: bytes) -> FileContent:
        """
        Zentrale Verteilerfunktion: Erkennt automatisch die Endung aus dem Dateinamen
        und ruft die passende In-Memory Extraktionsfunktion auf.
        """

        start_time = time.perf_counter()

        self.logger.info(
            f"{file.file_name} - [OCR] Starte Textextraktion."
        )

        content = None

        if is_image(file.content_type):
            content = self.extract_text_from_image(file_content)

        elif is_pdf(file.content_type):
            content = await self.extract_text_from_pdf(file, file_content)

        elif is_docx(file.content_type):
            content = self.extract_text_from_docx(file_content)

        if not content:
            raise ValueError("Kein Text in der Datei gefunden.")

        duration = time.perf_counter() - start_time

        self.logger.info(
            f"{file.file_name} - [OCR] Textextraktion abgeschlossen. duration={duration:.2f}s"
        )

        return content

    def extract_text_from_image(self, file_content: bytes) -> Optional[FileContent]:
        """
        Extrahiert Text aus einem Bild mithilfe von OCR. Unterstützte Formate: PNG, JPG, JPEG, TIFF, BMP
        """

        try:
            np_arr = np.frombuffer(file_content, np.uint8)
            image = cv2.imdecode(np_arr, cv2.IMREAD_GRAYSCALE)

            if image is None:
                return None

            image = cv2.medianBlur(image, 3)
            _, image = cv2.threshold(image, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            custom_config = r"--psm 6 --oem 1"

            # DURCHLAUF 1: Normales Bild

            try:
                text_normal = pytesseract.image_to_string(
                    image, timeout=30, lang="deu+eng", config=custom_config
                )
            except RuntimeError:
                return None
            except Exception:
                return None

            # DURCHLAUF 2:
            # Wenn der erste Durchlauf genug Text gefunden hat, ist es kein "weiß auf schwarz" Werbeplakat.

            text_inverted = ""

            if len(text_normal.strip()) < 50:
                image_inverted = cv2.bitwise_not(image)
                text_inverted = pytesseract.image_to_string(
                    image_inverted, lang="deu+eng", config=custom_config
                )

            combined_text = f"{text_normal}\n{text_inverted}"

            # BEREINIGUNG

            clean_lines = []
            for line in combined_text.splitlines():
                line = line.strip()

                if not line:
                    continue

                # Filtere "Müll-Zeilen", die nur aus 3 Zeichen bestehen
                if len(line) <= 4 and not line.isdigit():
                    continue

                # Filtere Zeilen, die zu 80% aus Sonderzeichen bestehen (z.B. ——_—~)
                alnum_count = sum(c.isalnum() for c in line)
                if alnum_count / len(line) < 0.4:
                    continue

                words = line.split()
                valid_words = [w for w in words if self.lang.check(w)]
                if len(valid_words) / len(words) < 0.3:  # Weniger als 30% echte Wörter → Entwerfe Inhalt
                    continue

                clean_lines.append(line)

            text = "\n".join(clean_lines)

            if len(text.strip()) < 50:
                return None

            return FileContent(text=text)

        except Exception as e:
            self.logger.error(f"OCR Fehler: {e}")
            return None

    async def extract_text_from_pdf(self, file: DBFile, file_content: bytes) -> FileContent:
        """
        Extrahiert Text aus einer PDF
        """
        full_text = ""
        images: List[Content] = []

        with fitz.open(stream=file_content, filetype="pdf") as doc:
            for page in doc:
                text = page.get_text()

                if isinstance(text, str) and text.strip():
                    full_text += text
                else:
                    self.logger.info(
                        f"{file.file_name} - Seite ohne Textlayer erkannt, starte OCR-Fallback."
                    )
                    pix = page.get_pixmap(dpi=300)
                    page_bytes = pix.tobytes("png")

                    ocr_result = self.extract_text_from_image(page_bytes)
                    if ocr_result is not None:
                        full_text += ocr_result.text

                images_on_page = page.get_images(full=True)
                if images_on_page:
                    image_id = ObjectId()
                    image_bytes = page.get_pixmap(dpi=300).tobytes("png")

                    async with self.gridfs.open_upload_stream_with_id(
                            file_id=image_id,
                            filename=f"page_img_{image_id}.png",
                    ) as upload_stream:
                        await upload_stream.write(image_bytes)

                    image_result = self.extract_text_from_image(image_bytes)

                    if image_result is not None:
                        images.append(Content(image_id=image_id, content=image_result.text))
                        full_text += f"\n\n[IMG: {image_id}] [FILE: {file.file_id}]\n\n"


        return FileContent(text=full_text, images=images)

    def extract_text_from_docx(self, file_content: bytes) -> Optional[FileContent]:
        """
        Extrahiert Text aus einer DOCX-Datei.
        Liest sowohl normale Absätze als auch Inhalte aus Tabellen aus.
        """

        doc = DocxDocument(BytesIO(file_content))
        text_blocks = []

        # Jeden normalen Paragraphen auslesen

        for paragraph in doc.paragraphs:
            if paragraph.text.strip():
                text_blocks.append(paragraph.text)

        # Alle Tabellen auslesen

        for table in doc.tables:
            for row in table.rows:
                row_data = []

                for cell in row.cells:
                    if cell.text.strip():
                        row_data.append(cell.text.strip())

                if row_data:
                    # Tabellenzeilen mit einem Trennzeichen verbinden,
                    # damit der Kontext für das LLM lesbar bleibt
                    text_blocks.append(" | ".join(row_data))

        if not text_blocks:
            return None

        return FileContent(text="\n".join(text_blocks))


def get_ocr_service(request: Request) -> OcrService:
    return request.app.state.ocr_service
