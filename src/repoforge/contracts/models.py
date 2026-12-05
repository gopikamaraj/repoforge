"""Feature contract schema (``repoforge-contract/1``).

A contract is a directory holding ``contract.toml`` plus the files it names: the
instruction, the reference patch, the feature tests and the wrong patches. Every
path is relative to the contract directory and must stay inside it.
The factory turns a contract into a Harbor package (``repoforge task build``).
Only the validator's evidence decides whether that package is accepted.
See docs/contract-format.md.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

SCHEMA_VERSION = "repoforge-contract/1"
_SLUG = r"^[a-z0-9][a-z0-9-]{0,62}[a-z0-9]$"
_SHA = re.compile(r"^[0-9a-f]{40}$")

TaskType = Literal["feature", "change", "bugfix"]
RuleKind = Literal[
    "source-precedence",
    "boundary",
    "ordering",
    "error-format",
    "output-format",
    "cross-parameter",
    "cross-command",
    "parsing",
    "state",
    "compatibility",
]
ApiSurface = Literal["new-parameter", "new-type", "new-function", "changed-behaviour"]
PriorAttemptKind = Literal["none", "rejected_ai_pr", "closed_pr"]
_URL = re.compile(r"^https://\S+$")


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class RepoRef(_Strict):
    url: str = Field(min_length=1)
    tag: str = Field(min_length=1)
    commit: str
    adapter: str = Field(min_length=1)

    @field_validator("commit")
    @classmethod
    def _full_sha(cls, value: str) -> str:
        if not _SHA.match(value):
            raise ValueError("commit must be a full 40-character lowercase hex SHA")
        return value


class Variation(_Strict):
    """Engineered variation tags. They are declared here and measured in docs/variation.md."""

    area: str = Field(min_length=1, description="Part of the code base, e.g. 'core-parsing', 'types', 'help-formatting'")
    rule_kinds: tuple[RuleKind, ...] = Field(min_length=1)
    api_surface: ApiSurface


class PublicPriorAttempt(_Strict):
    """Whether a public attempt at this task exists, so a model may have seen a solution (contamination)."""

    kind: PriorAttemptKind = Field(description="none | rejected_ai_pr | closed_pr")
    issue: str | None = Field(default=None, description="Upstream issue URL the task is based on, if any")
    urls: tuple[str, ...] = Field(default=(), description="URLs of the public pull requests")

    @model_validator(mode="after")
    def _consistent(self) -> PublicPriorAttempt:
        for url in (*self.urls, *([self.issue] if self.issue else [])):
            if not _URL.match(url):
                raise ValueError(f"not an https URL: {url!r}")
        if self.kind == "none" and self.urls:
            raise ValueError("kind 'none' cannot list pull request URLs")
        if self.kind != "none" and not self.urls:
            raise ValueError(f"kind {self.kind!r} needs at least one pull request URL")
        return self


class TaskSpec(_Strict):
    id: str = Field(pattern=_SLUG)
    title: str = Field(min_length=1)
    type: TaskType
    description: str = Field(min_length=1)
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    expert_time_estimate_min: float = Field(gt=0)
    junior_time_estimate_min: float = Field(gt=0)
    keywords: tuple[str, ...] = ()
    guard_note: str | None = Field(
        default=None,
        description="One sentence: what the guard tests (feature tests that already pass at the pin) protect. "
        "Required by the builder when guards exist.",
    )
    variation: Variation
    public_prior_attempt: PublicPriorAttempt


class WrongPatch(_Strict):
    id: str = Field(pattern=_SLUG)
    path: str
    breaks: str = Field(min_length=1, description="The one rule this patch gets wrong")
    expect_failing: tuple[str, ...] = Field(
        min_length=1, description="Feature test names (JUnit 'name') that must fail with this patch"
    )
    derived_from: str | None = Field(
        default=None, description="URL of the public rejected PR this patch was adapted from, if any"
    )

    @property
    def label(self) -> str:
        return f"derived from public rejected PR {self.derived_from}" if self.derived_from else "authored"


class Resources(_Strict):
    cpus: int = Field(default=2, ge=1, le=16)
    memory_mb: int = Field(default=4096, ge=512)
    agent_timeout_sec: float = Field(default=1800.0, gt=0)
    verifier_timeout_sec: float = Field(default=600.0, gt=0)
    build_timeout_sec: float = Field(default=900.0, gt=0)


class LocalFlowExtension(_Strict):
    """Data the local flow (STEP3B) keeps with a contract: the rules, the typed cases with their
    visibility, the idea, and the arbitration / gap-fill log. Versioned; tools that do not know it
    ignore it, and it never changes how a contract is built or validated."""

    format: Literal["repoforge-local-flow/1"]
    data: str = Field(min_length=1, description="JSON file with the local-flow data, relative to the contract")


class Extensions(BaseModel):
    """Optional, namespaced extra data. ``local_flow`` is typed and checked (its data file is a referenced path).
    Any other namespace (e.g. ``repoforge_ir``: the IR spec a research-track contract was compiled from) is kept
    as given and not interpreted by the factory. The whole table is hashed as part of contract.toml.
    (integrate/debugger: merges step3c's typed table with research/phase3's open table; see
    docs/debugger/MERGE_NOTES.md.)"""

    model_config = ConfigDict(extra="allow", frozen=True)

    local_flow: LocalFlowExtension | None = None


class FeatureContract(_Strict):
    schema_version: Literal["repoforge-contract/1"]
    repo: RepoRef
    task: TaskSpec
    instruction: str
    reference_patch: str
    feature_tests: str
    wrong_patches: tuple[WrongPatch, ...] = Field(min_length=2)
    reproduction: str | None = Field(
        default=None,
        description="Python script showing the bug at the pin (exit 1, prints 'REPRODUCED:') and its absence "
        "with the reference patch (exit 0, prints 'FIXED:'). Required for bugfix tasks.",
    )
    setup_patch: str | None = Field(
        default=None,
        description="A bugfix task's injected bug: applied to the pinned checkout when the agent image is built, and "
        "committed as the only commit, so the repository's history cannot reveal it. The reference patch applies to "
        "the resulting tree and restores the pin. Only valid for bugfix tasks.",
    )
    resources: Resources = Resources()
    extensions: Extensions | None = None

    @model_validator(mode="after")
    def _unique_ids_and_paths(self) -> FeatureContract:
        ids = [w.id for w in self.wrong_patches]
        if len(set(ids)) != len(ids):
            raise ValueError("wrong patch ids must be unique")
        paths = self.referenced_paths()
        if len(set(paths)) != len(paths):
            raise ValueError("every file referenced by the contract must be distinct")
        if self.task.type == "bugfix" and self.reproduction is None:
            raise ValueError("a bugfix task needs a reproduction script that fails at the pin")
        if self.setup_patch is not None and self.task.type != "bugfix":
            raise ValueError("setup_patch is only valid for a bugfix task")
        prior = self.task.public_prior_attempt
        for w in self.wrong_patches:
            if w.derived_from is not None:
                if prior.kind != "rejected_ai_pr" or w.derived_from not in prior.urls:
                    raise ValueError(f"wrong patch {w.id}: derived_from must be one of the task's rejected PR urls")
        return self

    def referenced_paths(self) -> list[str]:
        extra = [self.reproduction] if self.reproduction else []
        if self.setup_patch:
            extra.append(self.setup_patch)
        if self.extensions and self.extensions.local_flow:
            extra.append(self.extensions.local_flow.data)
        return [self.instruction, self.reference_patch, self.feature_tests, *(w.path for w in self.wrong_patches), *extra]
