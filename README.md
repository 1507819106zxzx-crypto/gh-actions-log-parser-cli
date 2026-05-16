# GitHub Actions Log Parser CLI

Turn a GitHub Actions run URL into a structured JSON failure summary.

## Install

```bash
python -m pip install -e .
```

## Use

```bash
gha-log-parser "https://github.com/owner/repo/actions/runs/123456789" --pretty
```

For private repositories or higher API limits:

```bash
gha-log-parser "https://github.com/owner/repo/actions/runs/123456789" --token "$GITHUB_TOKEN"
```

For offline/local parsing:

```bash
gha-log-parser --from-log-file ./failed-job.log --step "Run tests" --pretty
```

## Example Output

```json
{
  "repository": "owner/repo",
  "run_id": "123456789",
  "job_name": "test",
  "failing_step": "Run pytest",
  "error_message": "AssertionError: expected 2 == 3",
  "stack_trace": "tests/test_math.py:12: AssertionError",
  "suggested_fix_category": "test_failure",
  "source": "github_api"
}
```

## Test

```bash
python -m pip install -e ".[dev]"
python -m pytest
python -m pylint gh_actions_log_parser tests
```
