"""Pydantic shapes. The LLM must answer in these shapes (structured output),
so the rest of the code works with typed fields instead of free text."""
from typing import Literal

from pydantic import BaseModel, Field


class JobPosting(BaseModel):
    """What read_jd pulls out of a job description."""
    title: str = Field(description="Job title")
    company: str = Field(description="Company name, or 'Unknown'")
    min_years: int = Field(0, description="Minimum years of experience asked for, 0 if not stated")
    location: str = Field("", description="City/country of the job, or empty")
    work_mode: Literal["remote", "hybrid", "onsite", "unknown"] = "unknown"
    must_have: list[str] = Field(default_factory=list, description="Required skills or tools, short names")
    nice_to_have: list[str] = Field(default_factory=list, description="Optional skills or tools, short names")


class Bullet(BaseModel):
    text: str = Field(description="One resume bullet, past tense, one sentence")
    evidence_id: str = Field(description="Id of the work item this bullet is based on, e.g. W03")


class Draft(BaseModel):
    """What write_draft produces."""
    summary: str = Field(description="2-3 sentence resume summary for this job")
    bullets: list[Bullet] = Field(description="4 to 6 bullets, each citing one evidence id")


class Verdict(BaseModel):
    index: int = Field(description="Bullet index as given in the request")
    supported: bool = Field(description="True only if the evidence fully supports the sentence")
    reason: str = Field("", description="Short reason when not supported")


class JudgeResult(BaseModel):
    """What the LLM claim judge returns: one verdict per bullet it was shown."""
    verdicts: list[Verdict]


class Problem(BaseModel):
    """One reason a claim is not allowed. bullet = -1 means the summary."""
    bullet: int
    kind: Literal["missing_evidence", "number", "tool", "unsupported"]
    detail: str
