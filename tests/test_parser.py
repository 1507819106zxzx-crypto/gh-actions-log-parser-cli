"""Tests for log parsing heuristics."""

from gh_actions_log_parser.parser import detect_category, infer_failing_step, summarize_log


def test_summarize_pytest_failure() -> None:
    log = """
##[group]Run pytest
pytest -q
FAILED tests/test_math.py::test_add
tests/test_math.py:12: AssertionError: expected 2 == 3
"""
    summary = summarize_log(log, repository="octo/repo", run_id="123")

    assert summary.failing_step == "pytest"
    assert summary.suggested_fix_category == "test_failure"
    assert "AssertionError" in str(summary.error_message)
    assert "tests/test_math.py:12" in str(summary.stack_trace)


def test_detect_typescript_build_error() -> None:
    log = "src/index.ts(10,7): error TS2322: Type 'string' is not assignable to type 'number'."

    assert detect_category(log) == "build_error"
    assert "TS2322" in str(summarize_log(log).error_message)


def test_detect_lint_error() -> None:
    log = "ESLint: src/app.ts:4:1 error Unexpected console statement no-console"

    summary = summarize_log(log)

    assert summary.suggested_fix_category == "lint_error"
    assert "ESLint" in str(summary.error_message)


def test_infer_failing_step_from_api_steps() -> None:
    steps = [
        {"name": "Checkout", "conclusion": "success"},
        {"name": "Run tests", "conclusion": "failure"},
    ]

    assert infer_failing_step(steps) == "Run tests"
