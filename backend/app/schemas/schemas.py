from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class UserRegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    password: str = Field(..., min_length=6, max_length=128)
    role: str = Field(default="tester")


class UserLoginRequest(BaseModel):
    username: str
    password: str


class UserAdminUpdate(BaseModel):
    role: Optional[str] = None
    is_active: Optional[bool] = None


class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    description: str = ""


class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None


class EnvironmentCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=64)
    base_url: str = Field(..., min_length=1, max_length=512)
    headers: Dict[str, Any] = Field(default_factory=dict)
    variables: Dict[str, Any] = Field(default_factory=dict)


class EnvironmentUpdate(BaseModel):
    name: Optional[str] = None
    base_url: Optional[str] = None
    headers: Optional[Dict[str, Any]] = None
    variables: Optional[Dict[str, Any]] = None


class ApiCaseCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    method: str = Field(default="GET")
    path: str = Field(..., min_length=1, max_length=512)
    headers: Dict[str, Any] = Field(default_factory=dict)
    params: Dict[str, Any] = Field(default_factory=dict)
    body: Optional[Any] = None
    extractors: List[Dict[str, Any]] = Field(default_factory=list)
    assertions: List[Dict[str, Any]] = Field(default_factory=list)
    dataset: List[Dict[str, Any]] = Field(default_factory=list)
    description: str = ""


class ApiCaseUpdate(BaseModel):
    name: Optional[str] = None
    method: Optional[str] = None
    path: Optional[str] = None
    headers: Optional[Dict[str, Any]] = None
    params: Optional[Dict[str, Any]] = None
    body: Optional[Any] = None
    extractors: Optional[List[Dict[str, Any]]] = None
    assertions: Optional[List[Dict[str, Any]]] = None
    dataset: Optional[List[Dict[str, Any]]] = None
    description: Optional[str] = None


class ApiDebugRequest(BaseModel):
    env_id: Optional[int] = None
    base_url: str = ""
    method: str = "GET"
    path: str
    headers: Dict[str, Any] = Field(default_factory=dict)
    params: Dict[str, Any] = Field(default_factory=dict)
    body: Optional[Any] = None
    variables: Dict[str, Any] = Field(default_factory=dict)
    extractors: List[Dict[str, Any]] = Field(default_factory=list)
    assertions: List[Dict[str, Any]] = Field(default_factory=list)


class OpenApiImportRequest(BaseModel):
    url: Optional[str] = None
    spec: Optional[Dict[str, Any]] = None
    path_prefix: str = ""
    overwrite: bool = False


class TestSuiteCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    description: str = ""
    variables: Dict[str, Any] = Field(default_factory=dict)
    case_ids: List[int] = Field(default_factory=list)


class TestSuiteUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    variables: Optional[Dict[str, Any]] = None
    case_ids: Optional[List[int]] = None


class ExecutionRunRequest(BaseModel):
    project_id: int
    env_id: int
    suite_id: Optional[int] = None
    case_ids: List[int] = Field(default_factory=list)
    variables: Dict[str, Any] = Field(default_factory=dict)
    trigger_type: str = "manual"
    use_pytest: Optional[bool] = None
    retry_count: int = Field(default=0, ge=0, le=3)


class ScheduledTaskCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    suite_id: int
    env_id: int
    cron_expr: str = Field(..., min_length=5, max_length=64)
    is_enabled: bool = True
    retry_count: int = Field(default=0, ge=0, le=3)
    webhook_type: str = Field(default="none")
    webhook_url: str = Field(default="")
    notify_on: str = Field(default="on_failure")


class ScheduledTaskUpdate(BaseModel):
    name: Optional[str] = None
    suite_id: Optional[int] = None
    env_id: Optional[int] = None
    cron_expr: Optional[str] = None
    is_enabled: Optional[bool] = None
    retry_count: Optional[int] = Field(default=None, ge=0, le=3)
    webhook_type: Optional[str] = None
    webhook_url: Optional[str] = None
    notify_on: Optional[str] = None


class WebhookTestRequest(BaseModel):
    webhook_type: str = Field(default="custom")
    webhook_url: str = Field(..., min_length=1)


class UiCaseCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    start_url: str = Field(default="")
    steps: List[Dict[str, Any]] = Field(default_factory=list)
    headless: bool = True
    description: str = ""


class UiCaseUpdate(BaseModel):
    name: Optional[str] = None
    start_url: Optional[str] = None
    steps: Optional[List[Dict[str, Any]]] = None
    headless: Optional[bool] = None
    description: Optional[str] = None


class UiRunRequest(BaseModel):
    headless: Optional[bool] = None
    base_url: str = ""


class PerfTaskCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    method: str = Field(default="GET")
    target_url: str = Field(..., min_length=1, max_length=512)
    headers: Dict[str, Any] = Field(default_factory=dict)
    body: Optional[Any] = None
    users: int = Field(default=10, ge=1, le=200)
    duration_seconds: int = Field(default=5, ge=1, le=60)
    spawn_rate: float = Field(default=5.0, gt=0)


class CiGateRequest(BaseModel):
    project_id: int
    env_id: int
    suite_id: int
    min_pass_rate: float = Field(default=100.0, ge=0.0, le=100.0)
    retry_count: int = Field(default=0, ge=0, le=3)
