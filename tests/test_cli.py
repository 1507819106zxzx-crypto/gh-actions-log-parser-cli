"""Tests for the command-line layer."""

import json
from pathlib import Path

from gh_actions_log_parser.cli import main, parse_run_url


def test_parse_run_url() -> None:
    reference = parse_run_url("https://github.com/octo/example/actions/runs/987654321")

    assert reference.owner == "octo"
    assert reference.repo == "example"
    assert reference.run_id == "987654321"


def test_cli_from_log_file_outputs_json(tmp_path: Path, capsys) -> None:
    log_file = tmp_path / "actions.log"
    log_file.write_text(
        "##[group]Run npm test\nFAIL src/app.test.ts\n"
        "at Object.<anonymous> (src/app.test.ts:7:10)\n",
        encoding="utf-8",
    )

    exit_code = main(["--from-log-file", str(log_file), "--repository", "octo/repo"])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    assert exit_code == 0
    assert payload["repository"] == "octo/repo"
    assert payload["suggested_fix_category"] == "test_failure"
