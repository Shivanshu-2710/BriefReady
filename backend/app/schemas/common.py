"""Shared enums and strict Pydantic base model."""

from enum import Enum

from pydantic import BaseModel, ConfigDict


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)


class RequirementCategory(str, Enum):
    DELIVERABLES = "deliverables"
    FEATURES = "features"
    DESIGN = "design"
    CONTENT = "content"
    DATES_DEADLINES = "dates_deadlines"
    RESPONSIBILITIES = "responsibilities"
    CONSTRAINTS = "constraints"
    ACCEPTANCE_CRITERIA = "acceptance_criteria"


class FindingStatus(str, Enum):
    CONFIRMED = "CONFIRMED"
    UNCLEAR = "UNCLEAR"
    MISSING = "MISSING"


class QuestionPriority(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    NORMAL = "NORMAL"


class SectionStatus(str, Enum):
    CONFIRMED = "CONFIRMED"
    TO_BE_CONFIRMED = "TO_BE_CONFIRMED"
    UNRESOLVED = "UNRESOLVED"
    NONE = "NONE"
