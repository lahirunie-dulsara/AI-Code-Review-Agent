"""Validated data models shared by deterministic and LLM review stages."""
from enum import StrEnum
from pydantic import BaseModel, ConfigDict, Field, model_validator

class Severity(StrEnum):
    CRITICAL = "Critical"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"
    INFORMATIONAL = "Informational"

class VerificationStatus(StrEnum):
    UNVERIFIED = "unverified"
    VERIFIED = "verified"
    MANUAL_REVIEW = "manual_review"
    REJECTED = "rejected"

class Finding(BaseModel):
    """A source-backed review issue with a stable location and proposed fix."""
    model_config = ConfigDict(extra="forbid")
    finding_id: str = Field(min_length=8, max_length=64)
    title: str = Field(min_length=3, max_length=240)
    category: str = Field(min_length=2, max_length=80)
    rule_id: str = Field(default="", max_length=64)
    severity: Severity
    file_path: str = Field(min_length=1)
    line_start: int = Field(ge=1)
    line_end: int = Field(ge=1)
    code_snippet: str = Field(max_length=4000)
    description: str
    why_it_is_a_problem: str
    suggested_fix: str
    confidence: float = Field(ge=0.0, le=1.0)
    verification_status: VerificationStatus = VerificationStatus.UNVERIFIED

    @model_validator(mode="after")
    def line_range_is_ordered(self) -> "Finding":
        """Reject inverted line ranges in analyzer and LLM output."""
        if self.line_end < self.line_start:
            raise ValueError("line_end must be greater than or equal to line_start")
        return self
