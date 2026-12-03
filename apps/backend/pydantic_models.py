from pydantic import BaseModel, Field



class RecommendationRequest(BaseModel):
    alarm_id: str
    include_related: bool = False
    include_asset_context: bool = False
    include_historical_pattern: bool = False

class TimeRange(BaseModel):
    start_time: str
    end_time: str


class AlarmSummaryRequest(BaseModel):
    asset_ids: list[str] = Field(default_factory=list)
    time_range: TimeRange
    severity: list[str] = Field(default_factory=list)
    group_by: list[str] = Field(default_factory=lambda: ["alarm_name"])
    kpis: list[str] = Field(default_factory=lambda: ["alarm_count"])

class CorrelationRequest(BaseModel):
    asset_ids: list[str]
    time_range: TimeRange
    correlation_method: str = "cooccurrence"
    lag_window_minutes: int = Field(default=15, ge=1)
    severity_threshold: str = "medium"
    min_support: int = Field(default=1, ge=1)
    
class PriorityScoreRequest(BaseModel):
    alarm_id: str

class AlarmTrendsRequest(BaseModel):
    asset_ids: list[str] = Field(default_factory=list)
    site: str | None = None
    time_range: TimeRange
    bucket: str = "daily"
    metrics: list[str] = Field(
        default_factory=lambda: ["alarm_count"]
    )

class FloodAnalysisRequest(BaseModel):
    unit: str
    time_range: TimeRange
    threshold_count: int = Field(ge=1)
    rolling_window_minutes: int = Field(ge=1)
    
    
class RationalizationRequest(BaseModel):
    asset_ids: list[str] = Field(default_factory=list)
    site: str | None = None
    unit: str | None = None
    time_range: TimeRange
    recurrence_threshold: int | None = Field(default=None, ge=1)
    stale_minutes_threshold: int | None = Field(default=None, ge=1)

class CalculationFilters(BaseModel):
    site: str | None = None
    unit: str | None = None
    start_time: str
    end_time: str


class GenerateCalculationRequest(BaseModel):
    calculation_type: str
    filters: CalculationFilters

CALCULATIONS = {}

class ExecuteCalculationRequest(BaseModel):
    calculation_id: str
    filters: CalculationFilters