"""接口入参与出参模型（pydantic v2）。契约见 docs/CONTRACT.md §2。"""

from __future__ import annotations

from pydantic import BaseModel, Field


class RedactOptionsIn(BaseModel):
    enable_ner: bool = True


class RedactRequest(BaseModel):
    text: str = ""
    options: RedactOptionsIn = Field(default_factory=RedactOptionsIn)


class EntityOut(BaseModel):
    type: str
    original: str
    placeholder: str
    occurrences: int = 1


class SpanOut(BaseModel):
    start: int
    end: int
    type: str
    placeholder: str
    original: str


class StatsOut(BaseModel):
    total: int
    by_type: dict[str, int] = Field(default_factory=dict)
    elapsed_ms: float = 0.0
    text_length: int = 0
    unique_entities: int = 0


class RedactResponse(BaseModel):
    redacted_text: str
    entities: list[EntityOut] = Field(default_factory=list)
    spans: list[SpanOut] = Field(default_factory=list)
    stats: StatsOut


class AnalyzeRequest(BaseModel):
    redacted_text: str = ""
    instruction: str | None = None
    api_key: str | None = None


class ConfigView(BaseModel):
    base_url: str
    model: str
    has_api_key: bool
    key_hint: str = ""
    key_source: str = "none"
    encrypted: bool = False
    dpapi_available: bool = False
    config_dir: str = ""


class ConfigUpdate(BaseModel):
    base_url: str | None = None
    model: str | None = None
    api_key: str | None = None
    clear_api_key: bool = False


class ConfigTestRequest(BaseModel):
    base_url: str | None = None
    model: str | None = None
    api_key: str | None = None


class ConfigTestResponse(BaseModel):
    ok: bool
    message: str
    latency_ms: int = 0


class OcrRequest(BaseModel):
    image: str = ""


class OcrResponse(BaseModel):
    text: str = ""
    raw_text: str = ""
    lines: list[str] = Field(default_factory=list)
    lang: str = ""
    engine: str = ""
    elapsed_ms: float = 0.0


class ExtractRequest(BaseModel):
    filename: str = ""
    data: str = ""


class ExtractResponse(BaseModel):
    text: str = ""
    filename: str = ""
    format: str = ""
    pages: int = 0
    chars: int = 0
    ocr_pages: int = 0
    warning: str = ""
    elapsed_ms: float = 0.0
