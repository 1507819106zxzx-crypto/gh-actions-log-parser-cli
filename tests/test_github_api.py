"""Tests for GitHub API orchestration with mocked responses."""

import io
import json
import urllib.request

from gh_actions_log_parser.github_api import GitHubActionsClient
from gh_actions_log_parser.models import RunReference


def test_summarize_failed_github_run_with_mocked_api() -> None:
    responses = {
        "jobs": json.dumps(
            {
                "jobs": [
                    {
                        "id": 42,
                        "name": "ci",
                        "conclusion": "failure",
                        "steps": [
                            {"name": "Install", "conclusion": "success"},
                            {"name": "Run pytest", "conclusion": "failure"},
                        ],
                    }
                ]
            }
        ),
        "logs": "FAILED tests/test_api.py::test_status\ntests/test_api.py:8: AssertionError",
    }

    def fake_fetch(url: str, _headers: dict[str, str]) -> str:
        if url.endswith("/jobs?per_page=100"):
            return responses["jobs"]
        if url.endswith("/jobs/42/logs"):
            return responses["logs"]
        raise AssertionError(f"unexpected URL: {url}")

    client = GitHubActionsClient(fetch_text=fake_fetch)
    summary = client.summarize_run(RunReference("octo", "repo", "123"))

    assert summary.repository == "octo/repo"
    assert summary.job_name == "ci"
    assert summary.failing_step == "Run pytest"
    assert summary.suggested_fix_category == "test_failure"


def test_summarize_run_without_failed_jobs() -> None:
    def fake_fetch(_url: str, _headers: dict[str, str]) -> str:
        return json.dumps({"jobs": [{"id": 1, "name": "ci", "conclusion": "success"}]})

    summary = GitHubActionsClient(fetch_text=fake_fetch).summarize_run(
        RunReference("octo", "repo", "123")
    )

    assert summary.suggested_fix_category == "no_failed_job"
    assert summary.error_message is None


def test_token_is_only_sent_to_the_api(monkeypatch) -> None:
    def fake_open(request, timeout):
        assert timeout > 0
        assert request.get_header("Authorization") == "Bearer test-only"
        if "/runs/" in request.full_url:
            return io.BytesIO(b'{"jobs":[{"id":42,"conclusion":"failure"}]}')
        redirect = urllib.request.HTTPRedirectHandler().redirect_request(
            request, None, 302, "Found", {}, "https://logs.example.org/job"
        )
        assert not redirect.has_header("Authorization")
        return io.BytesIO(b"##[error]Example failure")

    monkeypatch.setattr(urllib.request, "urlopen", fake_open)
    client = GitHubActionsClient(token="test-only")
    result = client.summarize_run(RunReference("octo", "repo", "123"))
    assert result.error_message == "Example failure"
