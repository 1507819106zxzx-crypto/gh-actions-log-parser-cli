"""Data models for parsed GitHub Actions failures."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class RunReference:
    """A parsed GitHub Actions run URL."""

    owner: str
    repo: str
    run_id: str

    @property
    def repository(self) -> str:
        """Return owner/repo."""

        return f"{self.owner}/{self.repo}"


@dataclass(frozen=True)
class FailureSummary:
    """Structured failure information extracted from a CI log."""

    repository: str | None
    run_id: str | None
    job_name: str | None
    failing_step: str | None
    error_message: str | None
    stack_trace: str | None
    suggested_fix_category: str
    source: str

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary."""

        return asdict(self)
