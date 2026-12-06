from typing import Literal
from pydantic import BaseModel, Field, field_validator
from datetime import datetime, timezone

class Alert(BaseModel):
    status: Literal['firing', 'resolved']
    labels: dict[str, str]
    annotations: dict[str, str] = Field(default_factory=dict)
    startsAt: str = Field(min_length=1, max_length=100)
    fingerprint: str = Field(default='', max_length=256)

    @field_validator('startsAt')
    @classmethod
    def valid_start(cls, value):
        # Preserve the original precision (Alertmanager may include nanoseconds).
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if parsed.tzinfo is None:
            raise ValueError('startsAt must include timezone')
        return value

class Webhook(BaseModel):
    alerts: list[Alert] = Field(min_length=1, max_length=1000)

class Verification(BaseModel):
    root_cause: str = Field(min_length=5, max_length=4000)
    resolution: str = Field(min_length=5, max_length=4000)

    @field_validator('root_cause', 'resolution')
    @classmethod
    def clean(cls, value):
        value = value.strip()
        if len(value) < 5:
            raise ValueError('Provide at least five non-whitespace characters')
        return value
