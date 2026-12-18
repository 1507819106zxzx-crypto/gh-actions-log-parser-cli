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


def test_runner_error_prefers_diagnostic_over_setup_and_exit_code() -> None:
    log = (
        "##[group]Run npm ci\nInstalled eslint and jest\n\n"
        "##[group]Run npm run build\n"
        "2026-05-03T01:02:03Z ##[error]src/app.ts(4,2): error TS2304: Cannot find name 'cart'.\n"
        "##[error]Process completed with exit code 2."
    )
    result = summarize_log(log)
    assert result.error_message == "src/app.ts(4,2): error TS2304: Cannot find name 'cart'."
    assert result.failing_step == "npm run build"
    assert result.suggested_fix_category == "build_error"
    assert "npm ci" not in str(result.stack_trace)


def test_annotated_error_with_blank_lines_and_cleanup() -> None:
    log = (
        "##[group]Run build\n\n" + "setup\n" * 20
        + "\x1b[31m::error file=src/api.ts,line=6::Cannot find module 'db'\x1b[0m\n"
        "    at load (src/api.ts:6:2)\n##[group]Post cleanup"
    )
    result = summarize_log(log)
    assert result.error_message == "Cannot find module 'db'"
    assert result.stack_trace == "    at load (src/api.ts:6:2)"
    assert result.failing_step == "build"


def test_runner_exit_code_provides_fallback_message() -> None:
    result = summarize_log("2026-05-01T00:00:00.000Z ##[error]Process completed with exit code 1.")
    assert result.error_message == "Process completed with exit code 1."
    assert result.suggested_fix_category == "unknown"
