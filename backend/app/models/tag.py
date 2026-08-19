from pydantic import BaseModel, ConfigDict
from pydantic import Field


class Tag(BaseModel):
    id: str = Field(
        alias="_id",
        description="Der Name des Tags",
    )

    count: int = Field(
        default=0,
        description="Wie oft dieses Tag verwendet wurde",
    )

    model_config = ConfigDict(
        populate_by_name=True,
        extra="ignore",
        validate_assignment=True,
    )


class UserTag(Tag):
    type: str = Field(
        default="user",
        description="Der Typ des Tags, hier fest auf 'user' gesetzt",
    )

    deletable: bool = Field(
        default=True,
        description="Gibt an, ob das Tag vom Benutzer gelöscht werden kann",
    )

    reference_count: int = Field(
        default=1,
        description="Wie oft dieses spezifische User-Tag referenziert wird",
    )


class SystemTag(Tag):
    type: str = Field(
        default="system",
        description="Der Typ des Tags, hier fest auf 'system' gesetzt",
    )

    deletable: bool = Field(
        default=False,
        description="System-Tags sind geschützt und können nicht gelöscht werden",
    )
