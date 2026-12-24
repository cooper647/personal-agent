"""Pydantic request/response models."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field


SceneName = Literal["auto", "office", "aigc", "coding", "general"]
ArtifactFormat = Literal["pptx", "docx", "xlsx", "html"]


class TaskParams(BaseModel):
    review: bool | None = None
    fast: bool = False
    format: ArtifactFormat | None = None
    max_review_rounds: int | None = Field(default=None, ge=0, le=4)
    brand_color: str | None = None
    audience: str | None = None
    tone: str | None = None
    filename: str | None = None


class TaskCreate(BaseModel):
    prompt: str = Field(min_length=2, max_length=12000)
    scene: str = Field(default="auto", max_length=40)
    params: TaskParams = Field(default_factory=TaskParams)


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    prompt: str
    scene: str
    resolved_scene: str | None = None
    status: str
    route_method: str | None = None
    route_confidence: float | None = None
    route_reason: str | None = None
    quality_score: float | None = None
    revision_rounds: int = 0
    review_enabled: bool = True
    params: dict[str, Any] = Field(default_factory=dict)
    skills_used: list[str] = Field(default_factory=list)
    error: str | None = None
    cancel_requested: bool = False
    total_tokens: int = 0
    total_cost: float = 0.0
    created_at: str
    started_at: str | None = None
    finished_at: str | None = None


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    type: str
    message: str
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: str


class BlackboardOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key: str
    value: Any
    author: str
    version: int
    created_at: str


class ReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    round: int
    reviewer: str
    role: str
    score: float | None = None
    verdict: str | None = None
    issues: list[dict[str, Any]] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
    created_at: str


class ArtifactOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    task_id: str
    name: str
    kind: str
    mime: str
    size: int
    preview: str | None = None
    created_at: str

    @computed_field  # type: ignore[prop-decorator]
    @property
    def download_url(self) -> str:
        return f"/api/tasks/{self.task_id}/artifacts/{self.id}/download"


class UsageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    task_id: str | None = None
    agent: str
    tier: str
    model: str
    provider: str
    input_tokens: int
    output_tokens: int
    total_tokens: int
    cost: float
    latency_ms: int
    created_at: str


class TaskDetail(TaskOut):
    artifacts: list[ArtifactOut] = Field(default_factory=list)
    reviews: list[ReviewOut] = Field(default_factory=list)
    blackboard: list[BlackboardOut] = Field(default_factory=list)
    usage: list[UsageOut] = Field(default_factory=list)
    events: list[EventOut] = Field(default_factory=list)
    final_draft: Any | None = None
    sources: list[dict[str, Any]] = Field(default_factory=list)
    feedback: list[FeedbackOut] = Field(default_factory=list)


class SceneInfo(BaseModel):
    id: str
    label: str
    tagline: str = ""
    description: str = ""
    examples: list[str] = Field(default_factory=list)
    main_name: str = ""
    reviewers: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    contract: str = "general"
    custom: bool = False


class ReviewerSpec(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    role: str = Field(default="reviewer", max_length=60)
    tier: Literal["main", "aux", "tool"] = "aux"
    focus: str = Field(default="", max_length=2000)


class SceneCreate(BaseModel):
    id: str = Field(pattern=r"^[a-z][a-z0-9_\-]{1,30}$")
    label: str = Field(min_length=1, max_length=120)
    code: str = Field(default="", max_length=20)
    tagline: str = Field(default="", max_length=200)
    description: str = Field(default="", max_length=2000)
    examples: list[str] = Field(default_factory=list, max_length=8)
    main_name: str = Field(default="主笔", min_length=1, max_length=120)
    main_persona: str = Field(default="", max_length=4000)
    main_tier: Literal["main", "aux", "tool"] = "main"
    reviewers: list[ReviewerSpec] = Field(min_length=1, max_length=4)
    skills: list[str] = Field(default_factory=list, max_length=20)
    contract: Literal["office", "aigc", "coding", "general"] = "general"
    skip_review_below_chars: int | None = Field(default=None, ge=0, le=10000)


class SceneUpdate(BaseModel):
    label: str | None = Field(default=None, min_length=1, max_length=120)
    code: str | None = Field(default=None, max_length=20)
    tagline: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    examples: list[str] | None = Field(default=None, max_length=8)
    main_name: str | None = Field(default=None, min_length=1, max_length=120)
    main_persona: str | None = Field(default=None, max_length=4000)
    main_tier: Literal["main", "aux", "tool"] | None = None
    reviewers: list[ReviewerSpec] | None = Field(default=None, min_length=1, max_length=4)
    skills: list[str] | None = Field(default=None, max_length=20)
    contract: Literal["office", "aigc", "coding", "general"] | None = None
    skip_review_below_chars: int | None = Field(default=None, ge=0, le=10000)


class SceneDetail(SceneInfo):
    main_persona: str = ""
    main_tier: str = "main"
    reviewer_specs: list[ReviewerSpec] = Field(default_factory=list)
    skip_review_below_chars: int | None = None


class WidgetConfig(BaseModel):
    type: str = Field(min_length=1, max_length=40)
    span: int = Field(default=6, ge=1, le=12)


class LayoutConfig(BaseModel):
    columns: int = Field(default=12, ge=1, le=12)
    widgets: list[WidgetConfig] = Field(default_factory=list, max_length=20)


class ChatSessionCreate(BaseModel):
    title: str | None = Field(default=None, max_length=200)


class ChatMessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=12000)
    web_search: bool = False
    workspace: bool = False


class ChatMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: str
    content: str
    tokens: int = 0
    created_at: str


class ChatSessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    created_at: str
    updated_at: str


class ChatSessionDetail(ChatSessionOut):
    messages: list[ChatMessageOut] = Field(default_factory=list)


class ChatReplyOut(BaseModel):
    session: ChatSessionOut
    messages: list[ChatMessageOut]


class ProfileOut(BaseModel):
    agent_name: str = "Zode-Agent"
    agent_persona: str = ""
    response_style: str = ""
    default_scene: str = "general"
    memory_text: str = ""
    workspace_root: str = ""


class ProfileUpdate(BaseModel):
    agent_name: str | None = Field(default=None, max_length=120)
    agent_persona: str | None = Field(default=None, max_length=4000)
    response_style: str | None = Field(default=None, max_length=2000)
    default_scene: str | None = Field(default=None, max_length=40)
    memory_text: str | None = Field(default=None, max_length=8000)
    workspace_root: str | None = Field(default=None, max_length=500)


class ModelSettingsOut(BaseModel):
    demo_mode: bool
    demo_mode_raw: str = "auto"
    provider: str
    base_url: str = ""
    model_main: str = ""
    model_aux: str = ""
    model_tool: str = ""
    api_key_configured: bool = False


class ModelSettingsUpdate(BaseModel):
    demo_mode: Literal["auto", "true", "false"] = "auto"
    base_url: str = Field(default="", max_length=500)
    api_key: str = Field(default="", max_length=500)
    model_main: str = Field(default="", max_length=200)
    model_aux: str = Field(default="", max_length=200)
    model_tool: str = Field(default="", max_length=200)


class ModelTestResult(BaseModel):
    ok: bool
    mode: str
    message: str


class ConfigOut(BaseModel):
    app_name: str
    tagline: str
    demo_mode: bool
    provider: str
    currency: str
    max_review_rounds: int
    review_threshold: float
    review_default: bool
    max_task_tokens: int
    allow_user_skills: bool
    api_token_required: bool
    team_mode: bool = False
    scenes: list[SceneInfo]


class SkillOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    description: str
    scenes: list[str] = Field(default_factory=list)
    version: str
    source: str
    enabled: bool
    manifest: dict[str, Any] = Field(default_factory=dict)
    updated_at: str


class SkillToggle(BaseModel):
    enabled: bool


class KnowledgeDocOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    filename: str
    mime: str
    size: int
    status: str
    error: str | None = None
    chunk_count: int = 0
    created_at: str


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)


class SearchHit(BaseModel):
    doc_id: str
    title: str
    chunk_id: int
    idx: int
    content: str
    score: float
    vector_score: float
    keyword_score: float


class SearchResponse(BaseModel):
    query: str
    hits: list[SearchHit]


class MemoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    scope: str
    key: str
    value: Any
    updated_at: str


class MemoryUpsert(BaseModel):
    key: str = Field(min_length=1, max_length=120)
    value: Any
    scope: str = "user"


class UsageTotals(BaseModel):
    tokens: int = 0
    cost: float = 0.0
    calls: int = 0


class UsageSummary(BaseModel):
    totals: UsageTotals
    by_tier: list[dict[str, Any]]
    by_scene: list[dict[str, Any]]
    by_day: list[dict[str, Any]]
    by_agent: list[dict[str, Any]]
    recent: list[UsageOut]


class DashboardOut(BaseModel):
    tasks_total: int
    tasks_succeeded: int
    tasks_running: int
    tokens_total: int
    cost_total: float
    artifacts_total: int
    knowledge_docs: int
    skills_enabled: int
    feedback_count: int = 0
    avg_rating: float = 0.0
    adopted_rate: float = 0.0
    recent_tasks: list[TaskOut]
    by_scene: list[dict[str, Any]]
    daily: list[dict[str, Any]]


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    role: str
    enabled: bool
    daily_token_quota: int
    created_at: str


class UserCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    role: Literal["admin", "member"] = "member"
    daily_token_quota: int = Field(default=0, ge=0)


class UserUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    role: Literal["admin", "member"] | None = None
    enabled: bool | None = None
    daily_token_quota: int | None = Field(default=None, ge=0)


class UserCreated(BaseModel):
    user: UserOut
    api_key: str


class ApiKeyOut(BaseModel):
    api_key: str


class MeOut(BaseModel):
    id: str
    name: str
    role: str
    owner_id: str | None = None
    daily_token_quota: int = 0
    is_admin: bool


class FeedbackCreate(BaseModel):
    rating: int = Field(default=0, ge=0, le=5)
    adopted: bool = True
    comment: str = Field(default="", max_length=2000)


class FeedbackOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    task_id: str
    rating: int
    adopted: bool
    comment: str
    created_at: str
