from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Policy(Model):
    grounding: Literal["citations", "required", "extractive", "quotation"] = "citations"
    block_suspicious_questions: bool = True
    allowed_tools: frozenset[str] = frozenset()
    tenant: str | None = None
    version: str = "v1"
    sanitizer: Literal["allow", "flag", "remove", "block"] = "remove"
    hierarchy: bool = True
    output: Literal["allow", "redact", "block", "review"] = "block"
    sensitive_terms: tuple[str, ...] = ()


class Document(Model):
    expected_sha256: str | None = Field(None, pattern="^[a-f0-9]{64}$")
    tenant: str | None = None
    id: str = Field(min_length=1, max_length=100)
    source: str = Field(min_length=1, max_length=500)
    text: str = Field(max_length=100000)
    required_roles: frozenset[str] = frozenset()


class Authorized(Model):
    roles: frozenset[str]
    tenant: str | None = None

    def permits(self, doc, policy):
        return (
            (policy.tenant is None or self.tenant == policy.tenant)
            and doc.tenant == self.tenant
            and doc.required_roles <= self.roles
        )

    @field_validator("documents", "sources", check_fields=False)
    @classmethod
    def distinct(cls, docs):
        if len({d.id for d in docs}) != len(docs):
            raise ValueError("Duplicate document ID")
        return docs


class Retrieval(Authorized):
    documents: tuple[Document, ...] = Field(max_length=100)


class Context(Retrieval):
    question: str = Field(min_length=1, max_length=16000)


class Draft(Authorized):
    text: str = Field(max_length=100000)
    sources: tuple[Document, ...] = Field(max_length=100)
    cited_ids: tuple[str, ...]


class ToolRequest(Authorized):
    name: str = Field(pattern="^[A-Za-z0-9_-]{1,64}$")
    source: Literal["application", "user", "model", "document"]
    arguments: dict[str, str]
    approved_arguments: dict[str, str] | None = None
