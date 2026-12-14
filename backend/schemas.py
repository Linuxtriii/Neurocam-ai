"""Pydantic request and response schemas for NEUROCRAM // AI."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field

DocCategory = Literal["syllabus", "pyq", "notes"]


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=4000)
    history: list[ChatMessage] = Field(default_factory=list)
    api_key: str | None = None


class SummarizeRequest(BaseModel):
    focus_topic: str | None = Field(default=None, max_length=500)
    api_key: str | None = None


class SuggestRequest(BaseModel):
    exam_mode: str = Field(default="MAKAUT / Semester", max_length=100)
    target_exam: str | None = Field(default=None, max_length=160)
    paper_pattern: str | None = Field(default=None, max_length=500)
    custom_focus: str | None = Field(default=None, max_length=500)
    pyq_predictor: bool = Field(default=True)
    api_key: str | None = None


class IndexRequest(BaseModel):
    api_key: str | None = None


class UpdateFileCategoryRequest(BaseModel):
    doc_category: DocCategory


# Structured Gemini output schemas
class CoreConceptItem(BaseModel):
    title: str
    explanation: str
    importance: str


class FormulaDefinitionItem(BaseModel):
    term: str
    expression_or_definition: str
    usage_note: str


class FlashNotesPayload(BaseModel):
    tldr: str
    core_concepts: list[CoreConceptItem]
    formulas_definitions: list[FormulaDefinitionItem]
    cheat_sheet_bullets: list[str]


class HighRoiTopic(BaseModel):
    topic: str
    weightage_estimate: str
    roi_score: int = Field(ge=1, le=100)
    rationale: str
    source_ref: str


class ProbableQuestion(BaseModel):
    question: str
    key_points: list[str]
    source_ref: str


class ProbableQuestionsGroup(BaseModel):
    two_mark: list[ProbableQuestion]
    five_mark: list[ProbableQuestion]
    ten_mark: list[ProbableQuestion]


class BossFightItem(BaseModel):
    id: str
    task: str
    priority: Literal["CRITICAL", "HIGH", "MEDIUM"]
    estimated_mins: int = Field(ge=5, le=240)
    category: str


# PYQ Pattern & Predictor schemas
class RepeatedTopicItem(BaseModel):
    topic: str
    frequency_badge: str
    probability_label: str
    probability_pct: int = Field(ge=1, le=100)
    module_name: str
    gap_analysis: str
    source_refs: str


class ModuleWeightageItem(BaseModel):
    module_name: str
    weight_pct: int = Field(ge=1, le=100)
    estimated_marks: str
    trend_note: str


class PaperQuestionItem(BaseModel):
    q_no: str
    question_text: str
    marks: int = Field(ge=1, le=30)
    module_ref: str
    probability_pct: int = Field(ge=1, le=100)
    or_alternative: str
    answer_outline: list[str]


class PaperSection(BaseModel):
    section_name: str
    instructions: str
    questions: list[PaperQuestionItem]


class PredictivePaper(BaseModel):
    paper_title: str
    total_marks: str
    duration: str
    sections: list[PaperSection]


class ExamHackerPayload(BaseModel):
    exam_mode: str
    strategy_brief: str
    high_roi_topics: list[HighRoiTopic]
    repeated_hot_topics: list[RepeatedTopicItem]
    module_distribution: list[ModuleWeightageItem]
    predictive_paper: PredictivePaper
    probable_questions: ProbableQuestionsGroup
    boss_fight_checklist: list[BossFightItem]
