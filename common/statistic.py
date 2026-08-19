from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


StatisticWidgetType = Literal["metric", "bar", "pie", "list"]


class StatisticWidgetDefinition(BaseModel):
    title: str = Field(..., min_length=2, max_length=80)
    description: Optional[str] = Field(default=None, max_length=240)
    widget_type: StatisticWidgetType = "bar"
    metric: str = Field(default="custom_aggregation", max_length=80)
    limit: int = Field(default=6, ge=1, le=20)
    source_prompt: Optional[str] = Field(default=None, max_length=500)
    pipeline: list[dict[str, Any]] = Field(default_factory=list)
    label_field: str = Field(default="_id", max_length=80)
    value_field: str = Field(default="value", max_length=80)
    unit: Optional[str] = Field(default=None, max_length=24)

    model_config = ConfigDict(extra="ignore", validate_assignment=True)


class StatisticWidgetDataPoint(BaseModel):
    label: str
    value: float
    unit: Optional[str] = None
    extra: dict[str, Any] = Field(default_factory=dict)

    model_config = ConfigDict(extra="ignore", validate_assignment=True)


class StatisticWidget(StatisticWidgetDefinition):
    id: Optional[str] = None
    value: Optional[float] = None
    data: list[StatisticWidgetDataPoint] = Field(default_factory=list)
    note: Optional[str] = None


class StatisticWidgetGenerateRequest(BaseModel):
    prompt: str = Field(..., min_length=3, max_length=500)
    widget_type: Optional[StatisticWidgetType] = None


class StatisticWidgetSuggestion(BaseModel):
    widget: StatisticWidget
    used_ai: bool = False
    message: Optional[str] = None
