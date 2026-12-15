from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class UserRegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    password: str = Field(..., min_length=6, max_length=128)
    role: str = Field(default="tester")


class UserLoginRequest(BaseModel):
    username: str
    password: str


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
