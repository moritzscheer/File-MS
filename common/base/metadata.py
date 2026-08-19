from datetime import datetime
from enum import Enum
from typing import Annotated, List, Literal, Optional, Union

from pydantic import BaseModel
from pydantic import ConfigDict, Field


class MetadataType(str, Enum):
    PDF = "pdf"
    DOCX = "docx"
    IMAGE = "image"


class FileMetadataBase(BaseModel):
    """
    Basisklasse für alle Datei-Metadaten.

    Diese Klasse definiert die grundlegenden Eigenschaften, die jede Datei im System besitzt,
    unabhängig von ihrem spezifischen Format. Alle spezielleren Metadaten-Klassen erben hiervon.
    """

    tags: List[str] = Field(
        default_factory=list,
        description="A list of tag strings associated with this file for classification and rapid filtering.",
    )

    title: Optional[str] = Field(
        default=None,
        description="The human-readable title given to the file.",
    )

    # Konfiguration für Pydantic Model

    model_config = ConfigDict(extra="ignore", validate_assignment=True)


class DocumentMetadata(FileMetadataBase):
    """
    Erweiterte Basisklasse für textbasierte Dokumente.

    Erbt von FileMetadata und fügt Felder hinzu, die typischerweise in Office-Dokumenten
    oder PDFs zu finden sind.
    """

    description: Optional[str] = Field(
        default=None,
        description="A detailed summary or description of the file's content.",
    )

    author: Optional[str] = Field(
        default=None,
        description="The creator, author, or original publisher of the document.",
    )

    category: Optional[str] = Field(
        default=None,
        description="The logical category or department the file belongs to (e.g., 'Finance', 'HR').",
    )

    document_date: Optional[datetime] = Field(
        default=None,
        description="The original creation or publication date of the document itself.",
    )

    language: Optional[str] = Field(
        default=None, description="The Language of the document, e.g., 'en', 'de'."
    )

    page_count: Optional[int] = Field(
        default=None, description="The number of pages in the document."
    )

    page_size: Optional[str] = Field(
        default=None,
        description="The physical size of each page in the document detected by Tesseract.",
    )

    creator_version: Optional[str] = Field(
        default=None,
        description="The version of the software used to create the document. for example: 'Microsoft Word'.",
    )

    doc_created_at: Optional[datetime] = Field(
        default=None,
        description="The exact system timestamp when the document was created.",
    )

    doc_modified_at: Optional[datetime] = Field(
        default=None,
        description="The exact system timestamp when the document was last modified.",
    )


class PDFMetadata(DocumentMetadata):
    """
    Spezifische Metadaten für PDF-Dokumente.

    Erbt von DocumentMetadata und ergänzt Eigenschaften, die beim Parsen
    einer PDF-Datei extrahiert werden.
    """

    metadata_type: Literal[MetadataType.PDF] = MetadataType.PDF

    pdf_version: Optional[str] = Field(
        default=None, description="The version of the PDF format used (e.g., '1.7')."
    )

    producer: Optional[str] = Field(
        default=None,
        description="The software tool that performed the actual PDF conversion.",
    )

    creator: Optional[str] = Field(
        default=None, description="The creator of the image (e.g., the photographer)."
    )

    xmp_metadata: Optional[dict] = Field(
        default=None, description="The XMP metadata embedded in the PDF."
    )


class DocxMetadata(DocumentMetadata):
    """
    Spezifische Metadaten für Word-Dokumente (.docx).

    Erbt von DocumentMetadata und kapselt zeitliche Metadaten, die spezifisch
    aus dem Word-Format ausgelesen werden.
    """

    metadata_type: Literal[MetadataType.DOCX] = MetadataType.DOCX

    template: Optional[str] = Field(
        default=None, description="The name of the template used."
    )

    has_comments: Optional[bool] = Field(
        default=None, description="Whether the document has comments."
    )

    has_macros: Optional[bool] = Field(
        default=None, description="Whether the document has macros."
    )

    paragraph_count: Optional[int] = Field(
        default=None, description="The total number of paragraphs in the document."
    )

    image_count: Optional[int] = Field(
        default=None, description="The total number of images embedded in the document."
    )

    table_count: Optional[int] = Field(
        default=None, description="The total number of tables embedded in the document."
    )


class ImageMetadata(FileMetadataBase):
    """
    Spezifische Metadaten für Bilddateien (z.B. JPEG, PNG).

    Erbt von FileMetadata und kapselt die Dimensionen, Formatdetails sowie
    beliebige EXIF-Daten (z.B. von Digitalkameras oder Smartphones).
    """

    metadata_type: Literal[MetadataType.IMAGE] = MetadataType.IMAGE

    width: Optional[int] = Field(
        default=None, description="The width of the image in pixels."
    )

    height: Optional[int] = Field(
        default=None, description="The height of the image in pixels."
    )

    dpi: Optional[int] = Field(
        default=None, description="The DPI (dots per inch) of the image."
    )

    color_mode: Optional[str] = Field(
        default=None,
        description="The Color Mode of the image (e.g., 'RGB', 'CMYK', 'Grayscale').",
    )

    bit_depth: Optional[int] = Field(
        default=None, description="The bit depth of the image."
    )

    format: Optional[str] = Field(
        default=None, description="The file format of the image (e.g., 'JPEG', 'PNG')."
    )

    compression: Optional[str] = Field(
        default=None, description="The compression method used."
    )

    # EXIF (Kamera)

    camera_make: Optional[str] = Field(
        default=None, description="Infos of the camera used to capture the image."
    )

    camera_model: Optional[str] = Field(
        default=None, description="Infos of the camera used to capture the image."
    )

    exposure_time: Optional[str] = Field(
        default=None, description="The exposure time of the image in seconds."
    )

    f_number: Optional[str] = Field(
        default=None,
        description="The f-number of the camera used to capture the image.",
    )

    iso: Optional[int] = Field(
        default=None,
        description="The ISO speed of the camera used to capture the image.",
    )

    focal_length: Optional[float] = Field(
        default=None,
        description="The focal length of the camera used to capture the image.",
    )

    # GPS Daten

    gps_latitude: Optional[float] = Field(
        default=None, description="The latitude of the image in decimal degrees."
    )

    gps_longitude: Optional[float] = Field(
        default=None, description="The longitude of the image in decimal degrees."
    )

    gps_altitude: Optional[float] = Field(
        default=None, description="The altitude of the image in meters above sea level."
    )

    # Rechtliche Informationen

    copyright: Optional[str] = Field(
        default=None, description="The copyright information."
    )

    license: Optional[str] = Field(default=None, description="The license information.")

    author: Optional[str] = Field(
        default=None, description="The creator, author, or photographer of the image."
    )

    creator: Optional[str] = Field(
        default=None, description="Deprecated legacy field. Use author instead."
    )


TypeMetadata = Annotated[
    Union[PDFMetadata, DocxMetadata, ImageMetadata],
    Field(discriminator="metadata_type"),
]
