"""Small GitHub Actions API client."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any

from gh_actions_log_parser.models import FailureSummary, RunReference
from gh_actions_log_parser.parser import infer_failing_step, summarize_log

FetchText = Callable[[str, dict[str, str]], str]


class GitHubApiError(RuntimeError):
    """Raised when GitHub returns an unexpected API response."""


class GitHubActionsClient:
    """Fetch and summarize failed jobs for a GitHub Actions run."""

    def __init__(self, token: str | None = None, fetch_text: FetchText | None = None) -> None:
        self._token = token
        self._fetch_text = fetch_text or self._default_fetch_text

    def summarize_run(self, reference: RunReference) -> FailureSummary:
        """Fetch a run's failed job log and return a structured summary."""

        jobs = self._list_jobs(reference)
        failed_job = _select_failed_job(jobs)
        if not failed_job:
            return FailureSummary(
                repository=reference.repository,
                run_id=reference.run_id,
                job_name=None,
                failing_step=None,
                error_message=None,
                stack_trace=None,
                suggested_fix_category="no_failed_job",
                source="github_api",
            )

        job_id = failed_job.get("id")
        if job_id is None:
            raise GitHubApiError("Failed job is missing an id field.")

        log_text = self._fetch_text(
            f"https://api.github.com/repos/{reference.repository}/actions/jobs/{job_id}/logs",
            self._headers(accept="text/plain"),
        )
        step_name = infer_failing_step(failed_job.get("steps"), fallback=None)
        return summarize_log(
            log_text,
            repository=reference.repository,
            run_id=reference.run_id,
            job_name=str(failed_job.get("name") or ""),
            failing_step=step_name,
            source="github_api",
        )

    def _list_jobs(self, reference: RunReference) -> list[dict[str, Any]]:
        url = (
            f"https://api.github.com/repos/{reference.repository}"
            f"/actions/runs/{reference.run_id}/jobs?per_page=100"
        )
        raw = self._fetch_text(url, self._headers())
        payload = json.loads(raw)
        jobs = payload.get("jobs")
        if not isinstance(jobs, list):
            raise GitHubApiError("GitHub jobs response did not include a jobs array.")
        return jobs

    def _headers(self, accept: str = "application/vnd.github+json") -> dict[str, str]:
        headers = {
            "Accept": accept,
            "User-Agent": "gh-actions-log-parser",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        return headers

    @staticmethod
    def _default_fetch_text(url: str, headers: dict[str, str]) -> str:
        request = urllib.request.Request(url)
        for name, value in headers.items():
            # Job logs redirect to a signed URL. Only GitHub needs the API token.
            if name.lower() == "authorization":
                request.add_unredirected_header(name, value)
            else:
                request.add_header(name, value)
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                data = response.read()
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise GitHubApiError(f"GitHub API error {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise GitHubApiError(f"Could not reach GitHub API: {exc.reason}") from exc
        return data.decode("utf-8", errors="replace")


def _select_failed_job(jobs: list[dict[str, Any]]) -> dict[str, Any] | None:
    for job in jobs:
        if str(job.get("conclusion", "")).lower() in {"failure", "timed_out", "cancelled"}:
            return job
    for job in jobs:
        if str(job.get("status", "")).lower() == "failure":
            return job
    return None
