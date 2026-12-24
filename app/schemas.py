from typing import Literal

from pydantic import BaseModel, Field, model_validator

Mode = Literal["fast", "balanced", "deep_thinking", "research", "coding", "agent"]
Language = Literal["auto", "english", "tamil", "hindi"]
ResponseLength = Literal["short", "medium", "long"]
MemoryKind = Literal["personal", "preference", "project", "task"]


class AppSettings(BaseModel):
    ai_name: str = Field(default="Sathish AI", min_length=1, max_length=40)
    owner_name: str = Field(default="Sathish Kannan", max_length=80)
    language: Language = "auto"
    default_model: str = Field(default="qwen2.5:0.5b", min_length=1, max_length=200)
    context_length: int = Field(default=2048, ge=1024, le=4096)
    mode: Mode = "balanced"
    response_length: ResponseLength = "medium"
    personality: str = Field(default="helpful, honest, and concise", max_length=500)
    system_instructions: str = Field(default="", max_length=2000)
    image_external_enabled: bool = False


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=8000)


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(default_factory=list, max_length=50)
    message: str | None = Field(default=None, max_length=8000)
    conversation_id: int | None = Field(default=None, gt=0)
    use_rag: bool | None = None
    model: str | None = Field(default=None, max_length=200)
    mode: Mode | None = None
    context_length: int | None = Field(default=None, ge=1024, le=4096)

    @model_validator(mode="after")
    def validate_input(self):
        if self.conversation_id is not None:
            if not self.message or not self.message.strip():
                raise ValueError("message is required with conversation_id")
            if self.messages:
                raise ValueError("Use either messages or conversation_id with message")
        elif not self.messages:
            raise ValueError("messages or conversation_id with message is required")
        return self


class ModelAction(BaseModel):
    model: str = Field(min_length=1, max_length=200)
    confirm: bool = False


class ConversationCreate(BaseModel):
    title: str = Field(default="New Chat", min_length=1, max_length=120)


class MemoryCreate(BaseModel):
    kind: MemoryKind = "personal"
    content: str = Field(min_length=1, max_length=8000)
    metadata: dict = Field(default_factory=dict)


class MemoryUpdate(BaseModel):
    content: str | None = Field(default=None, min_length=1, max_length=8000)
    metadata: dict | None = None


class KnowledgeCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1, max_length=20000)
    source: str = Field(default="", max_length=500)


class KnowledgeUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    content: str | None = Field(default=None, min_length=1, max_length=20000)
    source: str | None = Field(default=None, max_length=500)


class DocumentProcessRequest(BaseModel):
    path: str = Field(min_length=1, max_length=500)
    ocr: bool = False


class DocumentBatchRequest(BaseModel):
    directory: str = Field(default=".", max_length=500)
    extensions: list[str] | None = None
    ocr: bool = False


class DocumentSummarizeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=200000)
    max_sentences: int = Field(default=3, ge=1, le=10)


class DocumentQuestionsRequest(BaseModel):
    text: str = Field(min_length=1, max_length=200000)


class ExcelRequest(BaseModel):
    rows: list[list[str]] = Field(min_length=1)
    output_name: str = Field(min_length=1, max_length=200)
    question_format: bool = False


class DocumentImagesRequest(BaseModel):
    path: str = Field(min_length=1, max_length=500)


class WorkspaceReadRequest(BaseModel):
    path: str = Field(min_length=1, max_length=500)


class WorkspacePreviewRequest(BaseModel):
    path: str = Field(min_length=1, max_length=500)
    content: str = Field(max_length=200000)


class WorkspaceWriteRequest(BaseModel):
    path: str = Field(min_length=1, max_length=500)
    content: str = Field(max_length=200000)
    confirm: bool = False
    backup: bool = True


class WorkspaceDeleteRequest(BaseModel):
    path: str = Field(min_length=1, max_length=500)
    confirm: bool = False
    backup: bool = True


class WorkspaceCommandRequest(BaseModel):
    command: str = Field(min_length=1, max_length=500)
    confirm: bool = False


class TaskCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    steps: list[dict] = Field(min_length=1, max_length=50)


class TaskPlanRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    objective: str = Field(default="", max_length=1000)


class TaskRunRequest(BaseModel):
    confirm: bool = False


class ScheduleCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    command: str = Field(min_length=1, max_length=500)
    interval_seconds: int = Field(default=3600, ge=30, le=86400)
    auto_approved: bool = False
    confirm: bool = False


class ResearchQueryRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)


class ResearchUrlRequest(BaseModel):
    url: str = Field(min_length=1, max_length=2000)


class ResearchScheduleCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    query: str = Field(min_length=1, max_length=500)
    interval_seconds: int = Field(default=3600, ge=30, le=604800)
    confirm: bool = False


class MediaTextRequest(BaseModel):
    text: str = Field(min_length=1, max_length=10000)
    confirm: bool = False


class MediaPathRequest(BaseModel):
    path: str = Field(min_length=1, max_length=500)
    model_path: str | None = Field(default=None, max_length=500)


class MediaAnalyzeRequest(BaseModel):
    path: str = Field(min_length=1, max_length=500)
    prompt: str = Field(default="Describe this image.", max_length=2000)
    model: str = Field(min_length=1, max_length=200)
    confirm: bool = False


class VoiceCommandRequest(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    confirm: bool = False


class ImageGenerateRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=1000)
    style: str = Field(default="art", max_length=50)
    width: int = Field(default=512, ge=256, le=1024)
    height: int = Field(default=512, ge=256, le=1024)
    provider: Literal["local", "external"] = "local"
    confirm: bool = False


class GitCommitRequest(BaseModel):
    message: str = Field(min_length=1, max_length=500)
    paths: list[str] = Field(min_length=1, max_length=100)
    confirm: bool = False


class GitBranchRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    confirm: bool = False


class EvaluationRequest(BaseModel):
    model: str = Field(min_length=1, max_length=200)
    examples: list[dict] = Field(min_length=1, max_length=1000)
    responses: list[str] = Field(max_length=1000)


class FeedbackRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    corrected_response: str | None = Field(default=None, max_length=8000)
    rating: int | None = Field(default=None, ge=1, le=5)


class ProposalCreateRequest(BaseModel):
    kind: Literal["memory", "knowledge", "code", "model"]
    content: str = Field(min_length=1, max_length=20000)
    rationale: str = Field(min_length=1, max_length=2000)


class ProposalApproveRequest(BaseModel):
    confirm: bool = False


class ResearchLogRequest(BaseModel):
    topic: str = Field(min_length=1, max_length=200)
    findings: str = Field(min_length=1, max_length=20000)


class BackupRestoreRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=200)
    confirm: bool = False
