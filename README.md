# GitHub Actions Log Parser

[![Tests](https://github.com/1507819106zxzx-crypto/gh-actions-log-parser-cli/actions/workflows/test.yml/badge.svg)](https://github.com/1507819106zxzx-crypto/gh-actions-log-parser-cli/actions/workflows/test.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB)](pyproject.toml)
[![MIT](https://img.shields.io/badge/license-MIT-26734D)](LICENSE)

Find the failing step, the error message and the relevant source line in a GitHub Actions log. `gha-log-parser` reads a run URL, a file or a pipe and writes one JSON object. It runs on the Python standard library.

## Try it offline

In a Python 3.10+ virtual environment, run these commands from a shell.

```sh
git clone https://github.com/1507819106zxzx-crypto/gh-actions-log-parser-cli.git
cd gh-actions-log-parser-cli
python -m pip install .
gha-log-parser --from-log-file examples/failed-job.log --pretty
```

The [sample job](examples/failed-job.log) ends with `Process completed with exit code 1.` The useful clue appears three lines earlier. The parser keeps the assertion and its location in the [result](examples/summary.json).

```json
{
  "error_message": "E   AssertionError: expected 42, got 41",
  "failing_step": "python -m pytest -q",
  "job_name": null,
  "repository": null,
  "run_id": null,
  "source": "log_file",
  "stack_trace": "tests/test_cart.py:18: AssertionError",
  "suggested_fix_category": "test_failure"
}
```

## Choose an input

| Input | Command |
| --- | --- |
| GitHub.com workflow run | `gha-log-parser "https://github.com/OWNER/REPO/actions/runs/RUN_ID" --pretty` |
| Saved job log | `gha-log-parser --from-log-file job.log --job linux --step "Run tests" --output summary.json` |
| Standard input | `gha-log-parser --from-log-file - < job.log` |

**Working offline.** File and pipe modes do not contact GitHub. Add `--repository OWNER/REPO`, `--run-id`, `--job` or `--step` to supply missing metadata. Without a step name the parser looks for the last runner group before the error.

**Using a run URL.** Replace the placeholders with an actual run. Set `GITHUB_TOKEN` in your environment if the run requires authentication. A fine-grained token only needs [Actions read access](https://docs.github.com/en/rest/actions/workflow-jobs#download-job-logs-for-a-workflow-run) on the relevant repository. The client reads up to 100 jobs and summarizes the first failure, timeout or cancellation it encounters. Logs must still be available.

**Handling sensitive output.** Messages and traces come from the log. Review summaries for credentials, personal data and private paths before sharing them.

## Use the result in a script

```python
from pathlib import Path
from gh_actions_log_parser.parser import summarize_log

result = summarize_log(Path("examples/failed-job.log").read_text(encoding="utf-8"))
print(result.suggested_fix_category, result.failing_step)
# test_failure python -m pytest -q
```

| Category | Meaning |
| --- | --- |
| `test_failure` | Test or assertion signals such as pytest or Jest |
| `build_error` | TypeScript diagnostics or missing modules |
| `lint_error` | Linter diagnostics such as ESLint or pylint |
| `unknown` | No recognized category |
| `no_failed_job` | No matching job in the API response |

Classification is heuristic. A stack trace may contain nearby log lines when there are no recognizable frames. Exit code `0` means the command produced JSON, even for a failed job. Usage, file and API errors return `2` and write diagnostics to stderr.

## Contribute

Found a misleading summary? A small, sanitized log and the expected JSON make it possible to reproduce the problem. See the [contribution guide](CONTRIBUTING.md) for test commands and the [issue tracker](https://github.com/1507819106zxzx-crypto/gh-actions-log-parser-cli/issues) for reports.

Licensed under the [MIT License](LICENSE).
