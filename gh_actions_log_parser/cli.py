"""Command-line interface for GitHub Actions log parsing."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

from gh_actions_log_parser.github_api import GitHubActionsClient, GitHubApiError
from gh_actions_log_parser.models import RunReference
from gh_actions_log_parser.parser import summarize_log

RUN_URL_RE = re.compile(
    r"^https?://github\.com/(?P<owner>[^/]+)/(?P<repo>[^/]+)/actions/runs/(?P<run_id>\d+)"
)


def parse_run_url(url: str) -> RunReference:
    """Parse a GitHub Actions run URL."""

    match = RUN_URL_RE.match(url.strip())
    if not match:
        raise ValueError(
            "Expected a GitHub Actions run URL like "
            "https://github.com/owner/repo/actions/runs/123456789"
        )
    return RunReference(
        owner=match.group("owner"),
        repo=match.group("repo"),
        run_id=match.group("run_id"),
    )


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser."""

    parser = argparse.ArgumentParser(
        prog="gha-log-parser",
        description="Parse a GitHub Actions run URL or log file into a JSON failure summary.",
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("run_url", nargs="?", help="GitHub Actions run URL to analyze")
    source.add_argument("--from-log-file", metavar="PATH", help="Read a local log or - for stdin.")
    parser.add_argument(
        "--token",
        default=os.getenv("GITHUB_TOKEN"),
        help="GitHub token. Defaults to GITHUB_TOKEN.",
    )
    parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON output.")
    parser.add_argument("--output", help="Write JSON to a file instead of stdout.")
    parser.add_argument(
        "--repository",
        help="Repository name for local log parsing, e.g. owner/repo.",
    )
    parser.add_argument("--run-id", help="Run id for local log parsing.")
    parser.add_argument("--job", help="Job name for local log parsing.")
    parser.add_argument("--step", help="Failing step name for local log parsing.")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the CLI."""

    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.from_log_file:
            summary = _summarize_local_file(args)
        else:
            reference = parse_run_url(args.run_url)
            summary = GitHubActionsClient(token=args.token).summarize_run(reference)
        payload = json.dumps(summary.to_dict(), indent=2 if args.pretty else None, sort_keys=True)
        if args.output:
            Path(args.output).write_text(payload + "\n", encoding="utf-8")
        else:
            print(payload)
    except (GitHubApiError, OSError, ValueError) as exc:
        print(f"gha-log-parser: {exc}", file=sys.stderr)
        return 2

    return 0


def _summarize_local_file(args: argparse.Namespace):
    if args.from_log_file == "-":
        log_text = sys.stdin.read()
    else:
        log_text = Path(args.from_log_file).read_text(encoding="utf-8-sig")
    return summarize_log(
        log_text,
        repository=args.repository,
        run_id=args.run_id,
        job_name=args.job,
        failing_step=args.step,
        source="log_file",
    )


if __name__ == "__main__":
    raise SystemExit(main())
