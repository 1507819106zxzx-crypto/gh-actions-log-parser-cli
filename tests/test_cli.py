"""Tests for the command-line layer."""

import io
import json
import sys
from pathlib import Path

import pytest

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


def test_stdin_matches_documented_example(monkeypatch, capsys) -> None:
    examples = Path(__file__).resolve().parents[1] / "examples"
    log = (examples / "failed-job.log").read_text(encoding="utf-8")
    monkeypatch.setattr(sys, "stdin", io.StringIO(log))
    assert main(["--from-log-file", "-"]) == 0
    assert json.loads(capsys.readouterr().out) == json.loads(
        (examples / "summary.json").read_text(encoding="utf-8")
    )


def test_output_error_is_reported_on_stderr(tmp_path, capsys) -> None:
    log = tmp_path / "job.log"
    log.write_text("FAIL tests/cart.test.js", encoding="utf-8")
    assert main(["--from-log-file", str(log), "--output", str(tmp_path)]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("gha-log-parser: ")


def test_reject_ambiguous_input(capsys) -> None:
    with pytest.raises(SystemExit) as error:
        main(["https://github.com/octo/example/actions/runs/22", "--from-log-file", "-"])
    assert error.value.code == 2
    assert "run_url" in capsys.readouterr().err
