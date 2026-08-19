from typing import List, Optional

from bson.objectid import ObjectId
from pydantic import BaseModel, Field, ConfigDict

from app.models.file import DBFile

config = ConfigDict(
    arbitrary_types_allowed=True,
    populate_by_name=True
)


class ContextBase(BaseModel):
    id: ObjectId = Field(
        alias="_id",
        description="The unique identifier of the chunk in the database."
    )
    content: str = Field(
        alias="content",
        description="The raw text content of the retrieved chunk."
    )
    score: float = Field(
        description="The RRF relevance score for this chunk."
    )
    file: DBFile = Field(
        description="The associated file object containing metadata."
    )
    image_id: Optional[ObjectId] = Field(
        default=None,
        description="The unique identifier for the associated image, if present."
    )

    model_config = config


class Context(BaseModel):
    items: List[ContextBase] = Field(
        description="List of relevant chunks retrieved via hybrid search."
    )
    total_files: int = Field(
        description="Total number of files matching the search filter."
    )
    relevant_files: int = Field(
        description="Number of unique files that contain relevant chunks."
    )
    relevant_chunks: int = Field(
        description="Total number of relevant chunks found."
    )

    model_config = config


class Content(BaseModel):
    image_id: Optional[ObjectId] = Field(
        default=None,
        description="The unique identifier for the image."
    )
    content: str = Field(
        default="",
        description="The textual content or description related to the image."
    )

    model_config = config


class FileContent(BaseModel):
    text: str = Field(
        default="",
        description="The aggregated text content of the file."
    )
    images: List[Content] = Field(
        default_factory=list,
        description="A list of content objects representing images in the file."
    )

    model_config = config
