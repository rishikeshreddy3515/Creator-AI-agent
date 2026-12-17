from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field


GoalType = Literal["money", "fame", "growth", "other"]
AgentStatusType = Literal["running", "paused"]


class CreatorUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=120)
    niche: str | None = Field(default=None, max_length=200)
    audience: str | None = Field(default=None, max_length=300)
    tone: str | None = Field(default=None, max_length=200)
    goal: GoalType | None = None
    languages: list[str] | None = None
    platforms: list[str] | None = None
    topics_to_avoid: list[str] | None = None
    agent_status: AgentStatusType | None = None
    email_digest_timing: str | None = None
    email_alerts_enabled: bool | None = None


class CreatorOut(BaseModel):
    id: int
    user_id: int
    display_name: str
    niche: str
    audience: str
    tone: str
    goal: str
    languages: list[str]
    platforms: list[str]
    topics_to_avoid: list[str]
    persona_json: dict[str, Any]
    feedback_weights_json: dict[str, Any]
    agent_status: str
    email_digest_timing: str
    email_alerts_enabled: bool
    last_agent_run_at: datetime | None
    onboarded_at: datetime | None


class PersonaQuestion(BaseModel):
    key: str
    step: int
    total_steps: int
    prompt: str
    helper: str
    input_type: Literal["text", "multi_select", "single_select", "tags"]
    options: list[str] = Field(default_factory=list)
    current_answer: str = ""


class PersonaQuestionsResponse(BaseModel):
    questions: list[PersonaQuestion]
    next_question: PersonaQuestion | None
    completed_count: int
    total_count: int


class PersonaAnswerItem(BaseModel):
    question_key: str
    answer_text: str


class PersonaAnswersSubmit(BaseModel):
    answers: list[PersonaAnswerItem]
    confirm: bool = True
    persona_overrides: CreatorUpdate | None = None


class PersonaSubmitResponse(BaseModel):
    creator: CreatorOut
    generated_topics_count: int
