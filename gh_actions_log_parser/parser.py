"""Log parsing heuristics for common GitHub Actions failures."""

from __future__ import annotations

import re
from collections.abc import Iterable

from gh_actions_log_parser.models import FailureSummary

ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
TIMESTAMP_RE = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z ", re.MULTILINE)
ANNOTATION_RE = re.compile(r"^(?:##\[error\]|::error(?: [^:]*)?::)\s*(?P<msg>.+)")
EXIT_MESSAGE = "Process completed with exit code "
DIAGNOSTIC_RE = re.compile(
    r"AssertionError|TypeError|SyntaxError|ReferenceError|TS\d{4}:|"
    r"Module not found|Cannot find module|(?i:\b(?:eslint|pylint|flake8)\b.*\berror\b)"
)
GENERIC_RE = re.compile(r"\bFAIL(?:ED)?\b|^(?:Error:|error\b|E   )")


def strip_ansi(text: str) -> str:
    """Remove ANSI escape codes from log text."""

    return ANSI_RE.sub("", text)


def detect_category(log_text: str) -> str:
    """Classify the most likely failure category."""

    lowered = log_text.lower()
    if "pytest" in lowered or "assertionerror" in lowered or "failed tests" in lowered:
        return "test_failure"
    if "jest" in lowered or "expect(" in lowered or "test suite failed" in lowered:
        return "test_failure"
    if re.search(r"\b(fail|failed)\b", log_text, re.IGNORECASE) and ".test." in lowered:
        return "test_failure"
    if "tsc" in lowered or "typescript" in lowered or re.search(r"\bts\d{4}\b", lowered):
        return "build_error"
    if "eslint" in lowered or "pylint" in lowered or "flake8" in lowered or "lint" in lowered:
        return "lint_error"
    if "module not found" in lowered or "cannot find module" in lowered:
        return "build_error"
    return "unknown"


def extract_error_message(lines: list[str]) -> str | None:
    """Extract a concise primary error message from log lines."""

    # Prefer a specific diagnostic over a test summary or the runner's exit status.
    generic = None
    exit_message = None
    for line in lines:
        clean = line.strip()
        annotation = ANNOTATION_RE.match(clean)
        if annotation:
            message = annotation.group("msg")
            if message.startswith(EXIT_MESSAGE):
                exit_message = _trim_message(message)
                continue
            return _trim_message(message)
        if DIAGNOSTIC_RE.search(clean):
            return _trim_message(clean)
        if generic is None and GENERIC_RE.search(clean):
            generic = _trim_message(clean)
    return generic or exit_message


def extract_stack_trace(lines: list[str], error_message: str | None) -> str | None:
    """Extract nearby stack or traceback context for the primary error."""

    if not lines:
        return None

    start_index = _find_error_index(lines, error_message)
    window = lines[start_index : start_index + 18]
    trace_lines = [
        line.rstrip()
        for line in window
        if _looks_like_stack_line(line) or _is_python_traceback_marker(line)
    ]
    if trace_lines:
        return "\n".join(trace_lines[:12])

    fallback = [line.rstrip() for line in window if line.strip()]
    if not fallback:
        return None
    return "\n".join(fallback[:6])


def infer_failing_step(
    steps: Iterable[dict[str, object]] | None,
    fallback: str | None = None,
) -> str | None:
    """Find the failed GitHub Actions step from the jobs API step list."""

    if steps:
        for step in steps:
            conclusion = str(step.get("conclusion", "")).lower()
            status = str(step.get("status", "")).lower()
            if conclusion in {"failure", "cancelled", "timed_out"} or status == "failure":
                name = step.get("name")
                return str(name) if name else fallback
    return fallback


def summarize_log(
    log_text: str,
    *,
    repository: str | None = None,
    run_id: str | None = None,
    job_name: str | None = None,
    failing_step: str | None = None,
    source: str = "log_text",
) -> FailureSummary:
    """Build a structured summary from raw GitHub Actions log text."""

    clean_text = TIMESTAMP_RE.sub("", strip_ansi(log_text).lstrip("\ufeff"))
    lines = clean_text.splitlines()
    error_message = extract_error_message(lines)
    category = detect_category(error_message or "")
    return FailureSummary(
        repository=repository,
        run_id=run_id,
        job_name=job_name,
        failing_step=failing_step or parse_step_from_log(lines, error_message),
        error_message=error_message,
        stack_trace=extract_stack_trace(lines, error_message),
        suggested_fix_category=category if category != "unknown" else detect_category(clean_text),
        source=source,
    )


def parse_step_from_log(lines: list[str], message: str | None = None) -> str | None:
    """Infer a step name from grouped GitHub Actions log output."""

    last_group: str | None = None
    error = message or extract_error_message(lines)
    end = _find_error_index(lines, error) if error else len(lines)
    for index, line in enumerate(lines):
        if index > end:
            break
        group_match = re.search(r"##\[group\](?:Run )?(?P<name>.+)", line)
        if group_match:
            last_group = group_match.group("name").strip()
    return last_group


def _find_error_index(lines: list[str], error_message: str | None) -> int:
    if error_message:
        needle = error_message.removesuffix("...") if len(error_message) == 300 else error_message
        for index, line in enumerate(lines):
            if needle in line:
                return index
    for index, line in enumerate(lines):
        if any(marker in line for marker in ("::error", "AssertionError", "TS", "FAILED", "FAIL")):
            return index
    return 0


def _is_python_traceback_marker(line: str) -> bool:
    return line.startswith("Traceback ") or line.strip().startswith('File "')


def _looks_like_stack_line(line: str) -> bool:
    stripped = line.strip()
    return bool(
        re.search(r"\S+\.(py|js|ts|tsx):\d+", stripped)
        or re.search(r"at .+\(.+:\d+:\d+\)", stripped)
        or re.search(r"^\s+at .+:\d+:\d+", line)
    )


def _trim_message(message: str, max_length: int = 300) -> str:
    clean = message.strip()
    if len(clean) <= max_length:
        return clean
    return clean[: max_length - 3].rstrip() + "..."
