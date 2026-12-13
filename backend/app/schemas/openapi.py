
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class OpenAPIParameter(BaseModel):
    """A supported query parameter from an API operation."""

    model_config = ConfigDict(populate_by_name=True)

    name: str
    location: Literal["query"] = Field(alias="in")
    required: bool = False
    schema_type: str = "string"
    description: str | None = None
    default: Any | None = None
    example: Any | None = None
    enum: list[Any] = Field(default_factory=list)


class OpenAPIResponse(BaseModel):
    """A documented response for an API operation."""

    status_code: str
    description: str = ""
    content_schemas: dict[str, Any] = Field(default_factory=dict)


class OpenAPIOperation(BaseModel):
    """A supported GET or HEAD API operation."""

    path: str
    method: Literal["GET", "HEAD"]
    operation_id: str | None = None
    summary: str | None = None
    description: str | None = None
    parameters: list[OpenAPIParameter] = Field(default_factory=list)
    responses: list[OpenAPIResponse] = Field(default_factory=list)


class OpenAPIServer(BaseModel):
    """A server declared in the OpenAPI document."""

    url: str


class ParsedOpenAPISpec(BaseModel):
    """Normalized information extracted from an OpenAPI document."""

    title: str
    version: str
    description: str | None = None
    openapi_version: str
    base_url: str | None = None
    servers: list[OpenAPIServer] = Field(default_factory=list)
    operations: list[OpenAPIOperation] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
